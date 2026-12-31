"""Checks for making 720p copies of clips. Needs no Pi: ffmpeg and ffprobe are small fakes."""
import json
import os
import stat
import sys
import tempfile
import time
import types
import unittest
from unittest import mock

import test_slots  # also fakes the libraries that only exist on a pi

from data_centre.clip_converter import ClipConverter

# a fake clip is a text file with its width, height, codec and length
FFPROBE = '''#!{}
import json, sys
width, height, codec, length = open(sys.argv[-1]).read().split()
print(json.dumps({{'streams': [{{'codec_type': 'video', 'codec_name': codec, 'pix_fmt': 'yuv420p', 'width': int(width), 'height': int(height),
                               'r_frame_rate': '30/1'}}], 'format': {{'duration': length}}}}))
'''.format(sys.executable)
FFMPEG = '''#!{}
import os, sys, time
source, target = sys.argv[sys.argv.index('-i') + 1], sys.argv[-1]
open(target, 'w').write('1280 720 h264 5.0')
print('out_time_ms=5000000', flush=True)
while os.path.exists(source + '.hold'):
    time.sleep(0.02)
sys.exit('broken' in source)
'''.format(sys.executable)


class ConverterTest(test_slots.SlotTest):
    def setUp(self):
        super().setUp()
        self.bin = tempfile.TemporaryDirectory()
        self.addCleanup(self.bin.cleanup)
        for name, text in (('ffmpeg', FFMPEG), ('ffprobe', FFPROBE)):
            path = os.path.join(self.bin.name, name)
            with open(path, 'w') as f:
                f.write(text)
            os.chmod(path, os.stat(path).st_mode | stat.S_IXUSR)
        patch = mock.patch.dict(os.environ, PATH=self.bin.name + os.pathsep + os.environ['PATH'])
        patch.start()
        self.addCleanup(patch.stop)

        self.usb = self.drive + '/usb'
        os.remove(self.usb + '/720p/one.mp4')
        self.make('one.mp4')
        self.make('two.mp4', '1280 720 h264 10.0')
        self.make('three.mp4', '3840 2160 hevc 10.0')
        self.converter = self.data.clip_converter = ClipConverter(self.data.PATHS_TO_BROWSER)
        self.addCleanup(self.converter.cancel_all)
        for player in (self.driver.last_player, self.driver.current_player, self.driver.next_player):
            player.status = 'PAUSED'
        self.actions.capture = types.SimpleNamespace(is_previewing=False, is_recording=False)
        self.actions.asked_conversion = self.actions.converted_all = None
        self.actions.is_checking_conversions = False
        self.checks = []
        self.actions.tk = types.SimpleNamespace(after=lambda delay, check: self.checks.append(check))
        self.actions.set_display_mode('BROWSER')
        self.pick('/usb')

    def make(self, name, details='1920 1080 h264 10.0'):
        with open(os.path.join(self.usb, name), 'w') as f:
            f.write(details)

    def hold(self, name):
        open(os.path.join(self.usb, name + '.hold'), 'w').close()

    def release(self, name):
        os.remove(os.path.join(self.usb, name + '.hold'))

    def convert(self, name):
        self.browser.generate_browser_list()
        paths = [line['path'] for line in self.browser.menu_list]
        self.browser.selected_list_index = paths.index(os.path.join(self.usb, name))
        self.press(test_slots.FUNCTION)
        self.press(test_slots.ENTER)
        self.data.function_on = False

    def wait_for(self, condition):
        end = time.time() + 10
        while not condition():
            self.assertLess(time.time(), end, 'took too long')
            for check in self.checks[:]:  # what tk does every half second
                self.checks.remove(check)
                check()
            time.sleep(0.01)

    def finish(self):
        self.wait_for(lambda: not self.actions.is_checking_conversions)

    def last_message(self):
        return self.data.message_handler.set_message.call_args[0][1]

    def files(self):
        return sorted(name for _, _, names in os.walk(self.usb + '/720p') for name in names)

    def test_copy_replaces_the_clip_in_its_slot_and_keeps_the_trim(self):
        self.make('one.mp4', '1920 1080 h264 5.0')
        self.data.bank_data[0][0].update(start=1.5, end=10, rate=0.5)
        self.convert('one.mp4')
        self.assertEqual(self.data.control_mode, 'CONFIRM')
        self.press(test_slots.ENTER)
        self.assertEqual(self.data.control_mode, 'NAV_BROWSER')
        self.finish()
        self.assertEqual(self.files(), ['one_720p.mp4'])
        self.assertEqual(self.data.bank_data[0][0], dict(name='one_720p.mp4', location=self.usb + '/720p/one_720p.mp4',
                                                         length=5.0, start=1.5, end=5.0, rate=0.5))
        self.assertEqual(self.data._read_json(self.data.BANK_DATA_JSON), self.data.bank_data)

    def test_answering_no_only_makes_the_copy_and_asking_again_can_still_use_it(self):
        self.make('one.mp4', '1920 1080 h264 5.0')
        self.convert('one.mp4')
        self.press(test_slots.UP)
        self.finish()
        self.assertEqual(self.names()[0], 'one.mp4')
        self.convert('one.mp4')
        self.finish()  # it is ready before the answer
        self.assertIn('720p copy in slot', self.last_message())
        self.press(test_slots.ENTER)
        self.assertEqual(self.last_message(), 'slot uses the 720p copy')
        self.assertEqual(self.names()[0], 'one_720p.mp4')

    def test_the_same_clip_stays_selected_when_the_720p_folder_appears(self):
        os.rmdir(self.usb + '/720p')
        self.make('new.mp4', '1920 1080 h264 5.0')
        self.convert('new.mp4')
        self.finish()
        self.assertIn(self.usb + '/720p', [line['path'] for line in self.browser.menu_list])
        self.assertEqual(self.browser.get_selected_clip(), ('new.mp4', self.usb + '/new.mp4'))

    def test_it_waits_while_a_clip_plays(self):
        self.make('new.mp4', '1080 1920 h264 5.0')
        self.driver.current_player.status = 'PLAYING'
        self.convert('new.mp4')
        end = time.time() + 0.5
        self.wait_for(lambda: time.time() > end)
        self.assertEqual(self.files(), [])
        self.assertIn('pause the clip', self.converter.get_status())
        self.driver.current_player.status = 'PAUSED'
        self.finish()
        self.assertEqual(self.files(), ['new_720p.mp4'])

    def test_same_keys_stop_it_and_leave_nothing_behind(self):
        self.make('new.mp4', '1920 1080 h264 5.0')
        self.hold('new.mp4')
        self.convert('new.mp4')
        self.wait_for(lambda: self.converter.current and self.converter.current.progress == 99)
        self.assertEqual(self.converter.get_status(), 'convert 99% new.mp4')
        self.driver.current_player.status = 'PLAYING'  # stopped by a signal, and must still be possible to end
        self.wait_for(lambda: self.converter.is_paused)
        self.convert('new.mp4')
        self.finish()
        self.assertEqual(self.files(), [])
        self.assertEqual(self.last_message(), 'stopped converting')

    def test_clips_it_can_not_or_need_not_convert(self):
        for name, message in (('two.mp4', 'already 720p or smaller'), ('three.mp4', 'needs a computer: not 1080p h264')):
            self.convert(name)
            self.press(test_slots.UP)
            self.finish()
            self.assertEqual(self.last_message(), message)
        self.assertEqual(self.files(), [])

    def test_failed_and_full_leave_nothing_behind(self):
        self.make('broken.mp4', '1920 1080 h264 5.0')
        self.convert('broken.mp4')
        self.finish()
        self.assertEqual(self.last_message(), 'convert failed')
        self.make('new.mp4', '1920 1080 h264 5.0')
        with mock.patch('data_centre.clip_converter.os.statvfs', return_value=types.SimpleNamespace(f_bavail=1, f_frsize=4096)):
            self.convert('new.mp4')
            self.finish()
        self.assertEqual(self.last_message(), 'not enough space on the drive')
        self.make('short.mp4', '1920 1080 h264 60.0')  # the fake copy is only 5 seconds
        self.convert('short.mp4')
        self.finish()
        self.assertEqual(self.last_message(), 'convert failed: copy is not right')
        self.assertEqual(self.files(), [])

    def test_convert_all(self):
        self.make('one.mp4', '1920 1080 h264 5.0')
        self.make('broken.mp4', '1920 1080 h264 5.0')
        self.actions.convert_all_clips()
        self.finish()
        self.assertEqual(self.files(), ['one_720p.mp4'])
        self.assertEqual(self.last_message(), 'converted 1 clips, 2 failed')
        self.actions.convert_all_clips()
        self.finish()
        self.assertEqual(self.last_message(), 'converted 0 clips, 2 failed')

    def test_pausing_or_cancelling_just_as_a_conversion_ends(self):
        # on python 3.5 a process can be gone while poll() still says it runs
        process = mock.MagicMock()
        process.poll.return_value = None
        process.send_signal.side_effect = process.kill.side_effect = ProcessLookupError
        conversion = types.SimpleNamespace(is_cancelled=False)
        self.converter.process, self.converter.current = process, conversion
        self.converter.set_paused(True)
        self.converter.set_paused(False)
        self.converter.cancel(conversion)
        self.assertTrue(conversion.is_cancelled)
        process.wait.assert_called_once_with()
        self.converter.process = self.converter.current = None

    def test_where_copies_go(self):
        converter = ClipConverter(['/media/pi', '/home/pi/Videos'])
        self.assertEqual(converter.get_copy_path('/media/pi/usb/a/b.mov'), '/media/pi/usb/720p/a/b_720p.mp4')
        self.assertEqual(converter.get_copy_path('/home/pi/Videos/recordings/b.mp4'), '/home/pi/Videos/720p/recordings/b_720p.mp4')

    def test_the_setting_exists_and_calls_an_action(self):
        with open(test_slots.ROOT + '/json_objects/settings_default.json') as f:
            action = json.load(f)['system']['CONVERT_ALL']['action']
        self.assertTrue(callable(getattr(self.actions, action)))


# only the setup is shared: don't run the slot tests a second time
for name in dir(test_slots.SlotTest):
    if name.startswith('test_'):
        setattr(ConverterTest, name, None)


if __name__ == '__main__':
    unittest.main()

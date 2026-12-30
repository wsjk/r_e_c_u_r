"""Checks what happens to files when the sd card is read only. Needs no Pi. Run with: python3 -m unittest discover tests"""
import os
import tempfile
import threading
import unittest
from unittest import mock

import test_slots  # stubs the modules that only exist on the Pi
from actions import Actions
from data_centre import card
from data_centre.clip_converter import CannotConvert, ClipConverter, Conversion
from data_centre.data import Data
from video_centre.of_capture import OfCapture


class CardTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = os.path.realpath(folder.name) + '/'
        self.mounted = {card.CARD}
        self.start(mock.patch('os.path.ismount', lambda path: path in self.mounted))
        self.command = self.start(mock.patch('data_centre.card.subprocess.call', return_value=0))
        self.start(mock.patch('data_centre.card.time.sleep'))
        self.data = Data.__new__(Data)
        self.data.PATH_TO_DATA_OBJECTS = self.folder
        self.data.PATH_TO_RECORDINGS = self.folder + 'Videos/'
        self.data.PATH_TO_EXTERNAL_DEVICES = self.folder + 'media'
        os.makedirs(self.folder + 'Videos')
        os.makedirs(self.folder + 'media/usb')
        self.data.message_handler = mock.MagicMock()

    def start(self, patch):
        self.addCleanup(patch.stop)
        return patch.start()

    def saved(self):
        self.assertTrue(card.wait_until_kept())
        return [path for call in self.command.call_args_list for path in call[0][0][len(card.SAVE_COMMAND):]]

    def test_saves_and_removals_reach_the_card(self):
        self.data._update_json('banks.json', {})
        self.assertEqual(self.saved(), [self.folder + 'banks.json'])
        self.data.try_remove_file(self.folder + 'banks.json')
        self.assertEqual(self.saved(), [self.folder + 'banks.json'] * 2)

    def test_nothing_extra_happens_with_a_writable_card(self):
        self.mounted.clear()
        self.data._update_json('banks.json', {})
        self.assertEqual(self.saved(), [])
        self.assertEqual(self.data.get_recording_folder(), self.folder + 'Videos/')

    def test_a_change_during_a_save_is_saved_after_it(self):
        started, go_on = threading.Event(), threading.Event()

        def slow(command):
            started.set()
            go_on.wait(5)
            return 0
        self.command.side_effect = slow
        card.keep('/one')
        started.wait(5)
        card.keep('/one')
        self.assertFalse(card.wait_until_kept(timeout=0.05))
        go_on.set()
        self.assertEqual(self.saved(), ['/one', '/one'])

    def test_a_failed_save_does_not_block_the_next(self):
        self.command.side_effect = OSError
        card.keep('/one')
        self.saved()
        self.command.side_effect = None
        card.keep('/two')
        self.assertEqual(self.saved(), ['/one', '/two'])

    def test_recordings_go_on_the_usb_drive(self):
        capture = OfCapture.__new__(OfCapture)
        capture.data = self.data
        self.assertFalse(capture.choose_recording_folder())
        self.assertIn('usb', self.data.message_handler.set_message.call_args[0][1])
        self.mounted.add(self.folder + 'media/usb')
        for _ in range(2):  # the links of the last recording are not in the way
            self.assertTrue(capture.choose_recording_folder())
        self.assertEqual(capture.video_dir, self.folder + 'media/usb/')
        with open(self.folder + 'Videos/raw.h264', 'w') as f:  # what c_o_n_j_u_r does
            f.write('video')
        self.assertTrue(os.path.isfile(self.folder + 'media/usb/raw.h264'))

    def test_copies_do_not_fill_the_ram(self):
        converter = ClipConverter([self.folder + 'media', self.folder + 'Videos'])
        converter._read = lambda path: (dict(width=1920, height=1080, codec_name='h264', pix_fmt='yuv420p'), 5, 'aac')
        with self.assertRaisesRegex(CannotConvert, 'read only'):
            converter._convert(Conversion(self.folder + 'Videos/one.mp4'))

    def test_update_waits_for_a_writable_card(self):
        actions = Actions.__new__(Actions)
        actions.data, actions.message_handler = self.data, self.data.message_handler
        with mock.patch('actions.git') as git:
            actions.try_pull_code_and_reset()
        self.assertFalse(git.Repo.called)

    def test_restart_waits_for_the_save(self):
        order = []
        with mock.patch('actions.card.wait_until_kept', lambda: order.append('saved')), \
                mock.patch('actions.subprocess.call', lambda command: order.append(command[1])):
            Actions.__new__(Actions).reboot_pi()
            Actions.__new__(Actions).shutdown_pi()
        self.assertEqual(order, ['saved', 'reboot', 'saved', 'shutdown'])

"""Runs the sound plugin on made-up sound against the real Shaders class. Needs no Pi, but it does need numpy."""
import json
import os
import sys
import unittest
from unittest import mock

import test_slots  # also fakes the libraries that only exist on a pi

sys.modules.setdefault('pyaudio', mock.MagicMock(paInt16=8, paContinue=0))
try:
    import numpy as np
except ImportError:
    raise unittest.SkipTest('numpy is not installed')

from plugins.SoundReactPlugin import SoundReactPlugin
from user_input import audio_input
from user_input.audio_input import AudioInput
from video_centre.shaders import Shaders

RATE = 48000


def tone(hz, volume):
    return volume * np.sin(2 * np.pi * hz * np.arange(AudioInput.WINDOW) / RATE)


class SoundReactTest(unittest.TestCase):
    def setUp(self):
        base = test_slots.SlotTest()
        base.setUp()
        self.addCleanup(base.doCleanups)
        self.data = base.data
        self.data.enabled_plugins = {'SoundReactPlugin': True}
        self.data.plugins = mock.MagicMock()
        self.data.plugins.get_plugins.return_value = []
        self.data.shader_layer = 1
        self.time = 1000.0
        clock = mock.patch('time.time', lambda: self.time)
        clock.start()
        self.addCleanup(clock.stop)

        self.shaders = Shaders.__new__(Shaders)
        self.shaders.data = self.data
        self.shaders.osc_client = mock.MagicMock()
        self.shaders.osc_client.send_message = lambda address, value: self.params.update({(address, value[0]): value[1]})
        self.shaders.root = mock.MagicMock()
        self.shaders.selected_modulation_slot = 0
        self.shaders.selected_param_list = [[0.0] * 4 for _ in range(3)]
        self.shaders.modulation_value = [0.0] * 4
        self.shaders.param_push = [[0.0] * 4 for _ in range(3)]
        self.params = {}

        self.collection = mock.MagicMock(data=self.data, shaders=self.shaders)
        self.plugin = self.make_plugin(None)

    def make_plugin(self, saved):
        self.collection.read_json.return_value = saved
        plugin = SoundReactPlugin(self.collection)
        plugin.audio = mock.MagicMock(rate=RATE)
        return plugin

    def hear(self, samples, seconds=0.033):
        self.plugin.audio.read.return_value = samples
        for _ in range(int(round(seconds / 0.033))):
            self.time += 0.033
            self.plugin.run_automation()
        return [self.params.get(('/shader/1/param', param), self.shaders.selected_param_list[1][param]) for param in range(3)]

    def test_each_band_moves_its_own_param(self):
        self.plugin.toggle_active()
        for band, hz in enumerate((80, 1000, 6000)):
            params = self.hear(tone(hz, 0.3), 1)
            self.assertEqual([round(value, 1) for value in params], [float(band == i) for i in range(3)], hz)

    def test_loudness_is_the_rms_level(self):
        loudness = self.plugin.get_loudness(tone(1000, 0.5), RATE)
        self.assertAlmostEqual(loudness['mid'], 0.5 / 2 ** 0.5, places=2)
        self.assertAlmostEqual(loudness['energy'], 0.5 / 2 ** 0.5, places=2)

    def test_quiet_sound_fills_the_range_but_room_noise_does_not(self):
        self.plugin.toggle_active()
        self.assertGreater(self.hear(tone(80, 0.06))[0], 0.95)
        self.assertEqual(self.hear(tone(80, 0.014), 60)[0], 0.0)

    def test_params_fall_smoothly_and_return_to_their_knobs(self):
        self.shaders.selected_param_list[1][0] = 0.25
        self.plugin.toggle_active()
        self.assertEqual(self.hear(tone(80, 0.3))[0], 1)
        self.assertGreater(self.hear(None, 0.1)[0], 0.6)
        self.assertEqual(self.hear(None, 0.5)[0], 0.25)

    def test_clock_set_back_or_forward(self):
        self.plugin.toggle_active()
        for jump in (-100000, 100000):
            self.hear(tone(80, 0.3))
            self.time += jump
            self.assertEqual(self.hear(tone(80, 0.3))[0], 1)
            self.assertEqual(self.hear(None, 0.5)[0], 0)

    def test_switching_off_or_disabling_puts_the_params_back(self):
        for stop in (self.plugin.toggle_active, self.plugin.stop_plugin):
            self.plugin.active = False
            self.plugin.toggle_active()
            self.assertGreater(self.hear(tone(80, 0.3))[0], 0.9)
            stop()
            self.assertEqual(self.params[('/shader/1/param', 0)], 0.0)

    def test_level_scales_the_movement(self):
        self.plugin.toggle_active()
        for _ in range(4):
            self.plugin.decrease_level()
        self.assertAlmostEqual(self.hear(tone(80, 0.3))[0], 0.5)
        for _ in range(4):
            self.plugin.decrease_level()
        self.assertEqual(self.hear(tone(80, 0.3))[0], 0.0)

    def test_targets_can_be_stepped_and_existing_ones_are_kept(self):
        self.plugin.select_next_target()
        self.plugin.toggle_active()
        self.assertEqual(self.plugin.targets, {'low': (0, 0), 'mid': None, 'high': None, 'energy': None})
        self.hear(tone(80, 0.3))
        self.assertEqual(self.params[('/shader/0/param', 0)], 1)
        self.plugin.select_next_target()
        self.hear(tone(80, 0.3))
        self.assertEqual([self.params[('/shader/0/param', param)] for param in (0, 1)], [0, 1])

    def test_sound_is_added_to_what_an_lfo_does(self):
        self.shaders.selected_param_list[1][0] = 0.5
        self.shaders.modulation_level[1][0][2] = 0.5
        self.plugin.set_level(0, 0.25)
        self.plugin.toggle_active()
        self.hear(tone(80, 0.3))
        for lfo, expected in ((0.0, 0.25), (0.5, 0.75), (1.0, 1)):
            self.shaders.modulate_param_to_amount(2, lfo)
            self.assertAlmostEqual(self.params[('/shader/1/param', 0)], expected)

    def test_settings_are_saved_and_loaded(self):
        self.plugin.set_level(1, 0.75)
        self.plugin.toggle_active()
        name, saved = self.collection.update_json.call_args[0]
        plugin = self.make_plugin(json.loads(json.dumps(saved)))
        self.assertEqual((plugin.targets, plugin.config, plugin.active), (self.plugin.targets, self.plugin.config, True))
        self.assertEqual(plugin.config['mid']['level'], 0.75)
        self.assertTrue(os.path.isdir(os.path.join(test_slots.ROOT, 'json_objects', 'plugins', os.path.dirname(name))))

    def test_old_settings_file_loads(self):
        plugin = self.make_plugin({'levels': {'energy': [0.0, 0.0, 1.0, 0.0]}, 'config': {'energy': {'gain': 0.7}}, 'active': True})
        self.assertEqual(plugin.config['energy'], {'level': 1.0, 'gain': 0.7, 'threshold': 0.3})

    def test_mapped_actions_exist_and_follow_the_selected_band(self):
        folder = os.path.join(os.path.dirname(__file__), '..', 'json_objects')
        for name in os.listdir(folder):
            if 'action_mapping' in name:
                with open(os.path.join(folder, name)) as f:
                    for modes in json.load(f).values():
                        for action in modes.get('NAV_SND', []):
                            self.assertTrue(self.plugin.is_handled(action), action)
        self.plugin.select_next_source()
        self.plugin.set_config('selected', 'gain', 0.9)
        self.assertEqual(self.plugin.config['mid']['gain'], 0.9)

    def test_page_fits(self):
        self.plugin.ensure_something_moves()
        display = mock.MagicMock(body_title='-' * 46)
        display.get_bar.return_value = '#'
        with mock.patch.dict(sys.modules, {'tkinter': mock.MagicMock(END='end')}):
            self.plugin.show_plugin(display, 'SOUNDMOD')
        lines = ''.join(call[0][1] for call in display.display_text.insert.call_args_list).splitlines()
        self.assertLessEqual(len(lines), 12)
        self.assertLessEqual(max(len(line) for line in lines), 47)


class AudioInputTest(unittest.TestCase):
    def setUp(self):
        self.pyaudio = mock.MagicMock(paInt16=8, paContinue=0)
        patch = mock.patch.object(audio_input, 'pyaudio', self.pyaudio)
        patch.start()
        self.addCleanup(patch.stop)
        self.device = self.pyaudio.PyAudio.return_value
        self.devices = [{'index': 0, 'name': 'HDMI', 'maxInputChannels': 0, 'defaultSampleRate': 44100.0},
                        {'index': 1, 'name': 'USB mic', 'maxInputChannels': 2, 'defaultSampleRate': 44100.0}]
        self.device.get_device_count.side_effect = lambda: len(self.devices)
        self.device.get_device_info_by_index.side_effect = lambda index: self.devices[index]
        self.audio = AudioInput()

    def apply(self, is_wanted):
        self.audio._change(is_wanted).join(5)

    def test_opens_the_input_and_keeps_the_newest_sound(self):
        self.apply(True)
        options = self.device.open.call_args[1]
        self.assertEqual((options['input_device_index'], options['rate'], options['channels']), (1, 44100, 1))
        self.assertIsNone(self.audio.read())
        for level in range(6):
            options['stream_callback'](np.full(512, level * 1000, np.int16).tobytes(), 512, None, 0)
        samples = self.audio.read()
        self.assertEqual(len(samples), 2048)
        self.assertAlmostEqual(samples[0], 2000 / 32768.0)
        self.assertAlmostEqual(samples[-1], 5000 / 32768.0)

    def test_stereo_only_input_is_mixed_to_mono(self):
        self.device.open.side_effect = [IOError('Invalid number of channels'), mock.MagicMock()]
        self.apply(True)
        for _ in range(4):
            self.audio._receive(np.array([1000, 3000] * 512, np.int16).tobytes(), 512, None, 0)
        self.assertEqual(len(self.audio.read()), 2048)
        self.assertAlmostEqual(self.audio.read()[0], 2000 / 32768.0)

    def test_missing_or_unplugged_input_can_be_opened_again(self):
        mic = self.devices.pop()
        self.apply(True)
        self.assertFalse(self.audio.is_listening)
        self.devices.append(mic)
        self.apply(True)
        self.assertTrue(self.audio.is_listening)
        self.audio._last_time -= 2
        self.assertIsNone(self.audio.read())
        self.apply(True)
        self.assertTrue(self.audio.is_listening)
        self.assertEqual(self.device.open.call_count, 2)
        self.audio.close()
        self.assertFalse(self.audio.is_listening)


if __name__ == '__main__':
    unittest.main()

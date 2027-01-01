"""Runs the LFO plugin against the real Shaders class and a simulated clock. Needs no Pi."""
import json
import os
import unittest
from unittest import mock

import test_slots  # also fakes the libraries that only exist on a pi

from plugins.LFOModulationPlugin import LFOModulationPlugin
from video_centre.alt_video_player import AltVideoPlayer
from video_centre.shaders import Shaders


class LFOTest(unittest.TestCase):
    def setUp(self):
        base = test_slots.SlotTest()
        base.setUp()
        self.addCleanup(base.doCleanups)
        self.data = base.data
        self.data.enabled_plugins = {'LFOModulationPlugin': True}
        self.data.plugins = mock.MagicMock()
        self.data.plugins.get_plugins.return_value = []
        self.time = 1000.0
        clock = mock.patch('time.time', lambda: self.time)
        clock.start()
        self.addCleanup(clock.stop)

        self.sent = []
        self.shaders = Shaders.__new__(Shaders)
        self.shaders.data = self.data
        self.shaders.osc_client = mock.MagicMock()
        self.shaders.osc_client.send_message = self.record
        self.shaders.root = mock.MagicMock()
        self.shaders.focused_param = 2
        self.shaders.selected_modulation_slot = 0
        self.shaders.selected_param_list = [[0.5] * 4 for _ in range(3)]
        self.shaders.modulation_value = [0.0] * 4
        self.shaders.param_push = [[0.0] * 4 for _ in range(3)]
        self.shaders.selected_speed_list = [0.75] * 3
        self.data.shader_layer = 1
        self.data.detour_mix = 0.5

        self.collection = mock.MagicMock(data=self.data, shaders=self.shaders)
        self.collection.actions.video_driver.current_player.alpha = 255
        self.collection.actions.send_detour_mix = lambda amount: self.sent.append(('detour', None, amount))
        self.collection.read_json.return_value = {'levels': [1.0] * 4, 'active': False, 'speed': 0.5}
        self.plugin = LFOModulationPlugin(self.collection)

    def record(self, address, value):
        self.sent.append((address,) + (tuple(value) if isinstance(value, list) else (None, value)))

    def run_for(self, seconds):
        self.sent.clear()
        for _ in range(int(seconds / 0.04)):
            self.time += 0.04
            self.plugin.run_automation()
        return self.sent

    def test_switching_on_moves_the_selected_param_over_its_whole_range(self):
        self.plugin.toggle_lfo_active()
        sent = self.run_for(4)
        self.assertEqual({(a, p) for a, p, _ in sent}, {('/shader/1/param', 2)})
        self.assertLess(min(v for _, _, v in sent), 0.02)
        self.assertGreater(max(v for _, _, v in sent), 0.98)

    def test_switching_off_or_disabling_puts_the_param_back(self):
        for stop in (self.plugin.toggle_lfo_active, self.plugin.stop_plugin):
            self.plugin.set_active(False)
            self.plugin.toggle_lfo_active()
            self.run_for(0.4)
            self.assertNotAlmostEqual(self.sent[-1][2], 0.5)
            stop()
            self.assertAlmostEqual(self.sent[-1][2], 0.5)

    def test_zero_level_puts_the_param_back(self):
        self.plugin.toggle_lfo_active()
        self.run_for(0.4)
        self.plugin.set_lfo_modulation_level(0, 0.0)
        self.assertAlmostEqual(self.sent[-1][2], 0.5)

    def test_target_can_be_stepped_and_is_saved(self):
        self.assertEqual(self.plugin.get_target_label(0), 'nothing')
        self.plugin.select_next_lfo_target()
        self.assertEqual(self.plugin.get_targets(0), [(0, 0)])
        for _ in range(7):  # past nothing, opacity, detour mix and the three speeds
            self.plugin.select_previous_lfo_target()
        self.assertEqual(self.plugin.get_targets(0), [(2, 3)])
        with open(os.path.join(self.data.PATH_TO_DATA_OBJECTS, self.data.SETTINGS_JSON)) as saved:
            self.assertEqual(json.load(saved)['shader']['modulation_level'][2][3], [0.5, 0.0, 0.0, 0.0])

    def test_existing_targets_are_kept_when_switching_on(self):
        self.plugin.set_target(3, (0, 1))
        self.plugin.toggle_lfo_active()
        self.assertEqual([self.plugin.get_targets(i) for i in range(4)], [[], [], [], [(0, 1)]])

    def test_all_waves_stay_centred_and_in_range(self):
        for lfo in range(4):
            for level in (0.25, 1.0):
                self.plugin.level[lfo] = level
                values = [self.plugin.getLFO(i / 200.0, lfo) for i in range(201)]
                self.assertAlmostEqual(min(values), 0.5 - level / 2, places=2)
                self.assertAlmostEqual(max(values), 0.5 + level / 2, places=2)

    def test_time_spent_disabled_is_not_counted(self):
        self.run_for(0.4)
        self.time += 500
        self.plugin.start_plugin()
        self.run_for(0.4)
        self.assertAlmostEqual(self.plugin.positions[0], 0.36, places=2)

    def test_two_lfos_on_one_param_are_averaged(self):
        self.assertAlmostEqual(self.shaders.get_modulation_value_list(0.5, [0.4, 0.2, 0, 0], [1.0, 1.0, 0, 0]), 0.8)
        self.assertEqual(self.shaders.get_modulation_value_list(0.3, [1.0] * 4, [0.0] * 4), 0.3)

    def test_keypad_actions_exist(self):
        with open(os.path.join(os.path.dirname(__file__), '..', 'json_objects', 'keypad_action_mapping.json')) as f:
            mapping = json.load(f)
        for key in 'abcef':
            for action in mapping[key]['NAV_LFO']:
                self.assertTrue(self.plugin.is_handled(action), action)

    def test_speed_and_detour_mix_swing_and_return(self):
        for target, address, base in (('speed_1', '/shader/1/speed', 0.75), ('detour_mix', 'detour', 0.5)):
            self.plugin.set_target(0, target)
            self.plugin.set_active(True)
            sent = [v for a, _, v in self.run_for(4) if a == address]
            self.assertLess(min(sent), base - 0.45)
            self.assertGreater(max(sent), 0.98)
            self.assertTrue(all(0.0 <= v <= 1.0 for v in sent))
            self.assertEqual({a for a, _, _ in self.sent}, {address})
            self.plugin.set_active(False)
            self.assertEqual(self.sent[-1], (address, None, base))
        self.assertEqual(self.shaders.selected_speed_list, [0.75] * 3)

    def test_opacity_dips_and_returns(self):
        player = AltVideoPlayer.__new__(AltVideoPlayer)
        player.client, player.name, player.alpha = self.shaders.osc_client, 'b.b', 255
        self.collection.actions.video_driver.current_player = player
        self.plugin.set_target(0, 'opacity')
        self.plugin.set_active(True)
        for level, lowest in ((1.0, 1), (0.5, 128)):
            self.plugin.set_lfo_modulation_level(0, level)
            sent = [v for _, _, v in self.run_for(4)]
            self.assertAlmostEqual(min(sent), lowest, delta=2)
            self.assertAlmostEqual(max(sent), 255, delta=2)
            self.assertTrue(all(type(v) is int and 0 < v <= 255 for v in sent))
        self.assertEqual(player.alpha, 255)  # the show/hide key still knows it is shown
        self.plugin.set_active(False)
        self.assertEqual(self.sent[-1], ('/player/b/alpha', None, 255))
        player.alpha = 0
        self.plugin.set_active(True)
        self.assertEqual(self.run_for(1), [])

    def test_shader_speed_is_not_sent_too_often(self):
        self.plugin.set_target(0, 'speed_0')
        self.plugin.set_active(True)
        self.assertLessEqual(len(self.run_for(4)), 41)

    def test_leaving_a_target_puts_it_back(self):
        self.plugin.set_target(0, 'speed_0')
        self.plugin.set_active(True)
        self.run_for(0.4)
        self.sent.clear()
        self.plugin.set_target(0, (0, 0))
        self.assertIn(('/shader/0/speed', None, 0.75), self.sent)
        self.assertEqual(self.plugin.get_targets(0), [(0, 0)])

    def test_each_lfo_has_its_own_speed(self):
        self.plugin.select_lfo(2)
        self.plugin.increase_lfo_speed()
        self.assertEqual(self.plugin.speeds, [0.5, 0.5, 0.75, 0.5])
        self.plugin.set_one_lfo_speed(1, 1.0)
        self.assertEqual(self.plugin.speeds, [0.5, 2.0, 0.75, 0.5])
        self.run_for(0.4)
        self.assertGreater(self.plugin.positions[2], self.plugin.positions[0])
        self.plugin.set_lfo_speed(0.25)  # the one knob sets them all
        self.assertEqual(self.plugin.speeds, [-1.0] * 4)

    def test_random_waves(self):
        self.plugin.set_target(0, (0, 0))
        self.plugin.set_active(True)
        for speed in (0.5, -0.5):
            self.plugin.set_all_lfo_speeds(speed)
            self.plugin.formula[0] = 'f_random_steps'
            values = [v for _, _, v in self.run_for(20)]
            self.assertTrue(all(0.0 <= v <= 1.0 for v in values))
            self.assertIn(len(set(values)), (10, 11))
            self.plugin.formula[0] = 'f_random_smooth'
            values = [v for _, _, v in self.run_for(20)]
            self.assertGreater(max(values) - min(values), 0.2)
            self.assertLess(max(abs(a - b) for a, b in zip(values, values[1:])), 0.05)

    def test_setup_is_remembered(self):
        self.plugin.select_next_lfo_wave()
        self.plugin.set_target(1, 'detour_mix')
        saved = json.loads(json.dumps(self.collection.update_json.call_args[0][1]))
        self.collection.read_json.return_value = saved
        again = LFOModulationPlugin(self.collection)
        self.assertEqual(again.formula, ['f_invert_sin', 'f_double_cos', 'f_invert_sin', 'f_linear'])
        self.assertEqual(again.get_targets(1), ['detour_mix'])
        self.assertEqual(LFOModulationPlugin.formula[0], 'f_sin')

    def test_page_draws(self):
        display = mock.MagicMock(body_title='title')
        display.get_bar.return_value = '_'
        display.get_speed_indicator.return_value = '>_'
        self.plugin.set_target(0, (1, 2))
        self.plugin.set_target(1, 'detour_mix')
        self.plugin.set_target(2, 'speed_2')
        self.plugin.formula[2] = 'f_random_smooth'
        self.plugin.toggle_lfo_active()
        self.run_for(0.4)
        with mock.patch.dict('sys.modules', tkinter=mock.MagicMock()):
            self.plugin.show_plugin(display, 'LFOMODU')
        text = ''.join(c[0][1] for c in display.display_text.insert.call_args_list)
        self.assertIn('*0 layer 1 x2', text)
        self.assertLessEqual(text.count('\n'), 12)
        self.assertLessEqual(max(len(line) for line in text.split('\n')), 47)


if __name__ == '__main__':
    unittest.main()

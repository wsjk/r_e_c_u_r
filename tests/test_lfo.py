"""Runs the LFO plugin against the real Shaders class and a simulated clock. Needs no Pi."""
import json
import os
import unittest
from unittest import mock

import test_slots  # also fakes the libraries that only exist on a pi

from plugins.LFOModulationPlugin import LFOModulationPlugin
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
        self.shaders.osc_client.send_message = lambda address, value: self.sent.append((address, value[0], value[1]))
        self.shaders.root = mock.MagicMock()
        self.shaders.focused_param = 2
        self.shaders.selected_modulation_slot = 0
        self.shaders.selected_param_list = [[0.5] * 4 for _ in range(3)]
        self.shaders.modulation_value = [0.0] * 4
        self.data.shader_layer = 1

        self.collection = mock.MagicMock(data=self.data, shaders=self.shaders)
        self.collection.read_json.return_value = {'levels': [1.0] * 4, 'active': False, 'speed': 0.5}
        self.plugin = LFOModulationPlugin(self.collection)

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
        self.plugin.select_previous_lfo_target()
        self.plugin.select_previous_lfo_target()
        self.assertEqual(self.plugin.get_targets(0), [(2, 3)])
        with open(os.path.join(self.data.PATH_TO_DATA_OBJECTS, self.data.SETTINGS_JSON)) as saved:
            self.assertEqual(json.load(saved)['shader']['modulation_level'][2][3], [1.0, 0.0, 0.0, 0.0])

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
        self.assertTrue(0.0 <= self.plugin.position <= 1.0)

    def test_two_lfos_on_one_param_are_averaged(self):
        self.assertAlmostEqual(self.shaders.get_modulation_value_list(0.5, [0.4, 0.2, 0, 0], [1.0, 1.0, 0, 0]), 0.8)
        self.assertEqual(self.shaders.get_modulation_value_list(0.3, [1.0] * 4, [0.0] * 4), 0.3)

    def test_keypad_actions_exist(self):
        with open(os.path.join(os.path.dirname(__file__), '..', 'json_objects', 'keypad_action_mapping.json')) as f:
            mapping = json.load(f)
        for key in 'abcef':
            for action in mapping[key]['NAV_LFO']:
                self.assertTrue(self.plugin.is_handled(action), action)

    def test_page_draws(self):
        display = mock.MagicMock()
        self.plugin.toggle_lfo_active()
        self.run_for(0.4)
        with mock.patch.dict('sys.modules', tkinter=mock.MagicMock()):
            self.plugin.show_plugin(display, 'LFOMODU')
        text = ''.join(c[0][1] for c in display.display_text.insert.call_args_list)
        self.assertIn('moves layer 1 x2', text)


if __name__ == '__main__':
    unittest.main()

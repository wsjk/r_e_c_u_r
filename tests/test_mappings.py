"""Checks for the default control maps and the reboot setting. Needs no Pi."""
import json
import os
import unittest
from unittest import mock

import test_slots  # also fakes the libraries that only exist on a pi

from actions import Actions
from data_centre.data import Data


def load(name):
    with open(os.path.join(test_slots.ROOT, 'json_objects', name)) as f:
        return json.load(f)


class MappingTest(unittest.TestCase):
    def test_layer_0_and_1_params_work_on_both_sets_of_midi_numbers(self):
        midi = load('midi_action_mapping.json')
        for i in range(8):
            action = 'set_the_shader_param_{}_layer_offset_{}_continuous'.format(i % 4, i // 4)
            self.assertEqual(midi['control_change {}'.format(i)]['DEFAULT'][0], action)
            self.assertEqual(midi['control_change {}'.format(i)], midi['control_change {}'.format(120 + i)])

    def test_every_shader_param_has_its_osc_address(self):
        osc = load('osc_action_mapping.json')
        for i in range(12):
            action = 'set_the_shader_param_{}_layer_offset_{}_continuous'.format(i % 4, i // 4)
            self.assertEqual(osc['/shaderparam{}'.format(i)]['DEFAULT'][0], action)

    def test_slot_editing_has_midi_and_osc_controls(self):
        midi, osc = load('midi_action_mapping.json'), load('osc_action_mapping.json')
        for control in (midi['control_change 47'], midi['note_on 55'], midi['note_on 91'], osc['/edit_slots']):
            self.assertEqual(control, {'DEFAULT': ['toggle_slot_editing']})
        self.assertTrue(callable(Actions.toggle_slot_editing))


class RebootTest(unittest.TestCase):
    def test_reboot_asks_first_also_with_old_saved_settings(self):
        data = mock.MagicMock()
        data.default_settings = load('settings_default.json')
        data.settings = {'system': {'REBOOT_PI': {'action': 'reboot_pi', 'options': [], 'value': None}}}
        Data._confirm_before_reboot(data)

        actions = Actions.__new__(Actions)
        actions.data, actions.message_handler, actions.display = data, mock.MagicMock(), mock.MagicMock()
        setting = data.settings['system']['REBOOT_PI']
        actions.display.settings_menu.enter_on_setting_selection.return_value = (True, setting)
        with mock.patch('actions.subprocess.call') as call:
            actions.enter_on_settings_selection()
            self.assertEqual(data.control_mode, 'CONFIRM')
            call.assert_not_called()
            actions.perform_confirm_action()
            call.assert_called_once_with(['sudo', 'reboot'])


if __name__ == '__main__':
    unittest.main()

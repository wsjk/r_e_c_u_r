"""Runs the shader sequencer against the real Shaders class and a simulated clock. Needs no Pi."""
import unittest
from unittest import mock

import test_slots  # also fakes the libraries that only exist on a pi

from plugins.ShaderSequencerPlugin import ShaderSequencerPlugin

MODE = ('SHDR_SEQ', ['NAV_SSEQ', 'PLAY_SHADER'])


class SequencerTest(unittest.TestCase):
    def setUp(self):
        self.base = base = test_slots.SlotTest()
        base.setUp()
        self.addCleanup(base.doCleanups)
        base.open_shader_bank()  # one, two and three.frag in slots 0 to 2
        self.data, self.shaders, self.driver, self.press = base.data, base.shaders, base.driver, base.press
        self.now = 100.0
        self.data.enabled_plugins = {'ShaderSequencerPlugin': True}
        self.random_mix = None
        self.collection = mock.MagicMock(data=self.data, shaders=self.shaders, actions=base.actions, message_handler=self.data.message_handler)
        self.shaders.root = self.collection.shaders.root = mock.MagicMock()
        self.collection.read_json.return_value = None
        self.collection.get_plugin_for_class_name = lambda name: self.random_mix
        base.actions.detect_types = lambda values: list(values)
        self.plugin = ShaderSequencerPlugin(self.collection)
        self.data.plugins = mock.MagicMock()
        self.data.plugins.get_plugins.return_value = [self.plugin]
        self.data.display_mode, self.data.control_mode = MODE

    def sent(self, message, layer=0):
        calls = [call[0] for call in self.shaders.osc_client.send_message.call_args_list]
        return [value for address, value in calls if address == '/shader/{}/{}'.format(layer, message)]

    def run_for(self, seconds):
        for i in range(int(round(seconds / 0.05))):
            self.now += 0.05
            self.plugin.tick(self.now)

    def next_clip(self):
        self.driver.current_player = mock.Mock(bankslot_number='0-0')
        self.run_for(0.05)

    def showing(self, layer=0):
        return self.shaders.selected_shader_list[layer]['name'].split('.')[0]

    def set_lengths(self, *lengths):
        for slot, length in enumerate(lengths):
            self.data.update_shader_slot(slot, length=length)

    def test_steps_follow_their_length_skip_and_repeat(self):
        self.set_lengths('2 s', 'skip', '5 s')
        self.press('c')
        self.run_for(1)
        self.assertEqual(self.showing(), 'one')
        self.assertEqual(self.sent('is_active'), [True])
        self.run_for(1.2)
        self.assertEqual(self.showing(), 'three')
        self.run_for(4.5)
        self.assertEqual(self.showing(), 'three')
        self.run_for(0.6)
        self.assertEqual(self.showing(), 'one')
        self.press('c')  # stopped: the shader stays
        self.run_for(30)
        self.assertEqual(self.showing(), 'one')
        self.assertEqual(self.sent('is_active'), [True])

    def test_steps_can_last_a_number_of_clips(self):
        self.set_lengths('1 clip', '2 clips', '2 s')
        self.press('c')
        self.run_for(60)
        self.assertEqual(self.showing(), 'one')
        shown = []
        for i in range(3):
            self.next_clip()
            shown.append(self.showing())
        self.assertEqual(shown, ['two', 'two', 'three'])

    def test_random_order_uses_every_step_and_never_repeats_one(self):
        self.set_lengths('2 s', '2 s', '2 s')
        self.press('i', 'c', 'c')
        self.collection.update_json.assert_called_with(ShaderSequencerPlugin.CONFIG_FILE, {'is_random': [True, False, False]})
        self.run_for(123)
        loaded = [value[0] for value in self.sent('load')]
        self.assertEqual(set(loaded), {'/shaders/one.frag', '/shaders/two.frag', '/shaders/three.frag'})
        self.assertGreater(len(loaded), 57)  # a step that came twice in a row would not load, and leave a gap

    def test_saved_knobs_come_back_and_lfos_swing_around_them(self):
        self.set_lengths('2 s', '2 s', 'skip')
        self.shaders.selected_param_list[0] = [0.2, 0.3, 0.4, 0.5]
        self.shaders.selected_speed_list[0] = 0.6
        self.press('b', 'i', 'f')  # save the knobs in step 1
        self.shaders.selected_param_list[0] = [0.9] * 4
        self.shaders.selected_speed_list[0] = 0.75
        self.press('c')
        self.run_for(1)
        self.assertEqual(self.shaders.selected_param_list[0], [0.9] * 4)  # step 0 has none
        self.shaders.modulation_level[0][0][0] = 1.0
        self.shaders.modulation_value[0] = 0.1
        self.shaders.osc_client.reset_mock()
        self.run_for(1.1)
        self.assertEqual(self.showing(), 'two')
        self.assertEqual(self.shaders.selected_param_list[0], [0.2, 0.3, 0.4, 0.5])
        self.assertEqual(self.sent('speed'), [0.6])
        params = dict(self.sent('param'))
        self.assertAlmostEqual(params[0], 0.3)
        self.assertAlmostEqual(params[1], 0.3)
        self.shaders.selected_param_list[0][0] = 0.7  # turning a knob does not change what was saved
        self.assertEqual(self.data.shader_bank_data[0][1]['knobs']['params'][0], 0.2)
        self.press('i', 'e')
        self.assertIsNone(self.data.shader_bank_data[0][1]['knobs'])

    def test_length_keys_stop_at_the_ends_and_are_saved(self):
        self.press('e')
        self.assertEqual(self.data.shader_bank_data[0][0]['length'], '5 s')
        self.press(*'f' * 9)
        self.assertEqual(self.data.shader_bank_data[0][0]['length'], '60 s')
        self.press(*'e' * 20)
        self.assertEqual(self.data.shader_bank_data[0][0]['length'], 'skip')
        self.assertEqual(self.data._read_json(self.data.SHADER_BANK_DATA_JSON), self.data.shader_bank_data)
        before = self.data._read_json(self.data.SHADER_BANK_DATA_JSON)
        self.press('a', 'f')  # slot 9 is empty
        self.assertEqual(self.data.shader_bank_data, before)

    def test_step_settings_move_with_their_shader(self):
        self.set_lengths('2 s', '60 s', '5 s')
        self.data.swap_shader_slots(0, 1)
        self.assertEqual([slot.get('length') for slot in self.data.shader_bank_data[0][:3]], ['60 s', '2 s', '5 s'])
        self.data.create_new_shader_mapping(0, 'new.frag', '/shaders/new.frag')
        self.assertIsNone(self.data.shader_bank_data[0][0].get('length'))

    def test_number_key_jumps_and_goes_on_from_there(self):
        self.set_lengths('5 s', '5 s', '5 s')
        self.press('c')
        self.run_for(4)
        self.press('l')
        self.run_for(4)
        self.assertEqual(self.showing(), 'three')
        self.run_for(1.2)
        self.assertEqual(self.showing(), 'one')

    def test_layers_run_on_their_own(self):
        self.set_lengths('2 s', '60 s', '60 s')
        self.press('c', 'i', 'b')  # start layer 0, go to layer 1
        self.assertEqual(self.data.shader_layer, 1)
        self.press('c')
        self.assertFalse(self.plugin.is_running[1])  # its bank is empty
        for name in ('four.frag', 'five.frag'):
            self.data.create_new_shader_mapping_in_first_open(name, '/shaders/' + name)
        self.set_lengths('5 s', '5 s')
        self.press('c')
        self.run_for(3)
        self.assertEqual((self.showing(0), self.showing(1)), ('two', 'four'))
        self.run_for(3)
        self.assertEqual((self.showing(0), self.showing(1)), ('two', 'five'))

    def test_layer_0_waits_while_random_mix_runs(self):
        self.set_lengths('2 s', '2 s', '2 s')
        self.random_mix = mock.Mock(is_running=True)
        self.press('c')
        self.run_for(10)
        self.assertFalse(self.shaders.osc_client.send_message.called)
        self.assertIn('waiting for RND_MIX', self.draw()[1])
        self.random_mix.is_running = False
        self.run_for(1)
        self.assertEqual(self.sent('is_active'), [True])
        self.run_for(1.2)
        self.assertEqual(self.showing(), 'two')

    def test_emptying_the_bank_while_it_runs(self):
        self.set_lengths('2 s', '2 s', '2 s')
        self.press('c')
        self.run_for(1)
        self.press('i', 'l')
        self.run_for(10)
        self.assertEqual(self.showing(), 'one')
        self.assertIn('nothing to play', self.draw()[1])
        self.data.create_new_shader_mapping_in_first_open('new.frag', '/shaders/new.frag')
        self.run_for(11)
        self.assertEqual(self.showing(), 'new')

    def test_disabling_the_plugin_stops_it(self):
        self.press('c')
        self.plugin.stop_plugin()
        self.assertEqual(self.plugin.is_running, [False] * 3)

    def draw(self):
        from display_centre.display import Display
        display = Display.__new__(Display)
        display.data, display.display_text, display.body_title = self.data, mock.MagicMock(), 'title'
        with mock.patch.dict('sys.modules', tkinter=mock.MagicMock(END='end')):
            self.plugin.show_plugin(display, 'SHDR_SEQ')
        return ''.join(call[0][1] for call in display.display_text.insert.call_args_list).split('\n')[:-1]

    def test_page_fits_the_screen(self):
        self.set_lengths('2 clips', 'skip')
        self.press('i', 'f', 'c')
        self.run_for(0.1)
        lines = self.draw()
        self.assertEqual(len(lines), 12)
        self.assertLessEqual(max(len(line) for line in lines), 48)
        self.assertTrue(lines[2].startswith('> 0  one'))
        self.assertIn('knobs saved', lines[2])
        self.assertIn('10 s', lines[4])


if __name__ == '__main__':
    unittest.main()

"""Checks for editing sampler slots. Needs no Pi. Run with: python3 -m unittest discover tests"""
import json
import os
import sys
import tempfile
import types
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
for name in ('git', 'omxplayer', 'omxplayer.player', 'pythonosc', 'pythonosc.osc_server', 'pythonosc.dispatcher', 'pythonosc.udp_client',
             'picamera', 'mido', 'psutil', 'serial', 'Adafruit_GPIO', 'Adafruit_MCP3008', 'pexpect'):
    sys.modules.setdefault(name, mock.MagicMock())

from actions import Actions
from data_centre.data import Data
from display_centre.display import Display
from display_centre.menu import BrowserMenu
from user_input.numpad_input import NumpadInput
from video_centre.video_driver import VideoDriver

UP, DOWN, ENTER, REPLACE, CLEAR, DISPLAY, FUNCTION = 'a', 'b', 'c', 'e', 'f', 'h', 'i'


class SlotTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.drive = os.path.join(folder.name, 'media')
        for clip in ('one.mp4', 'two.mp4', 'three.mp4', '720p/one.mp4'):
            path = os.path.join(self.drive, 'usb', clip)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            open(path, 'w').close()

        data = self.data = Data.__new__(Data)
        data.message_handler = mock.MagicMock()
        data.PATH_TO_DATA_OBJECTS = folder.name + '/'
        data.PATH_TO_EXTERNAL_DEVICES = self.drive
        data.PATHS_TO_BROWSER = [self.drive]
        data.PATHS_TO_SHADERS = []
        with open(ROOT + '/json_objects/settings_default.json') as f:
            data.settings = data.default_settings = json.load(f)
        with open(ROOT + '/json_objects/keypad_action_mapping.json') as f:
            data.key_mappings = json.load(f)
        data.clip_resolutions = mock.MagicMock()
        data.settings['sampler']['LOAD_NEXT']['value'] = 'consecutive'
        data.settings['sampler']['FUNC_GATED']['value'] = 'off'
        data.bank_number = data.selected_slot = 0
        data.is_slot_held = data.function_on = data.is_display_held = False
        data.slot_to_replace = None
        data.display_mode, data.control_mode = 'SAMPLER', 'PLAYER'
        data.bank_data = [data.create_empty_bank()]
        data.next_bankslot = data.current_bankslot = '0-0'
        data._get_length_for_file = lambda path: 10
        for clip in ('one.mp4', 'two.mp4', 'three.mp4'):
            self.assertTrue(data.create_new_slot_mapping_in_first_open(clip, self.drive + '/usb/' + clip))

        driver = VideoDriver.__new__(VideoDriver)
        driver.last_player, driver.current_player, driver.next_player = [
            types.SimpleNamespace(bankslot_number=n) for n in ('*-*', '0-0', '0-1')]
        actions = self.actions = Actions.__new__(Actions)
        actions.data, actions.video_driver, actions.message_handler = data, driver, data.message_handler
        actions.display = mock.MagicMock()
        self.browser = actions.display.browser_menu = BrowserMenu(data, data.message_handler, 10)
        self.driver = driver
        self.keys = NumpadInput.__new__(NumpadInput)
        self.keys.data, self.keys.actions, self.keys.display = data, actions, actions.display
        self.keys.key_mappings = data.key_mappings

    def press(self, *keys):
        for key in keys:
            self.keys.run_action_for_mapped_key(key)

    def open_slots_page(self):
        self.press(FUNCTION, DISPLAY)
        self.assertEqual(self.data.display_mode, 'SLOTS')

    def names(self):
        return [slot['name'] for slot in self.data.bank_data[0]][:5]

    def pick(self, path):
        paths = [line['path'] for line in self.browser.menu_list]
        self.browser.selected_list_index = paths.index(self.drive + path)
        self.press(ENTER)

    def test_moving_a_clip_keeps_its_trim_and_is_saved(self):
        self.data.update_slot_start_to_this_time(0, 2.5)
        self.open_slots_page()
        self.press(ENTER, DOWN, DOWN, ENTER)
        self.assertEqual(self.names(), ['two.mp4', 'three.mp4', 'one.mp4', '', ''])
        self.assertEqual(self.data.bank_data[0][2]['start'], 2.5)
        self.assertEqual(self.data._read_json(self.data.BANK_DATA_JSON), self.data.bank_data)
        self.press(UP)  # dropped, so this only moves the cursor
        self.assertEqual(self.names()[2], 'one.mp4')
        self.assertEqual(self.data.selected_slot, 1)

    def test_players_follow_their_clips(self):
        self.open_slots_page()
        self.press(ENTER, DOWN)
        self.assertEqual(self.driver.current_player.bankslot_number, '0-1')
        self.assertEqual(self.driver.next_player.bankslot_number, '0-0')
        self.assertEqual(self.data.next_bankslot, '0-1')

    def test_held_clip_stops_at_the_ends_but_the_cursor_wraps(self):
        self.open_slots_page()
        self.press(ENTER, UP)
        self.assertEqual(self.names()[0], 'one.mp4')
        self.press(ENTER, UP)
        self.assertEqual(self.data.selected_slot, 9)

    def test_replacing_one_slot(self):
        self.open_slots_page()
        self.press(DOWN, REPLACE)
        self.assertEqual(self.data.display_mode, 'BROWSER')
        self.pick('/usb')
        self.pick('/usb/720p')
        self.assertEqual(self.names()[1], 'two.mp4')  # opening folders maps nothing
        self.pick('/usb/720p/one.mp4')
        self.assertEqual(self.names(), ['one.mp4', 'one.mp4', 'three.mp4', '', ''])
        self.assertEqual(self.data.bank_data[0][1]['location'], self.drive + '/usb/720p/one.mp4')
        self.assertEqual(self.data.display_mode, 'SLOTS')
        self.assertEqual(self.driver.next_player.bankslot_number, '*-*')
        self.assertIsNone(self.data.slot_to_replace)

    def test_leaving_the_browser_cancels_a_replacement(self):
        self.open_slots_page()
        self.press(REPLACE, DISPLAY)
        self.actions.set_display_mode('BROWSER')
        self.pick('/usb')
        self.pick('/usb/two.mp4')
        self.assertEqual(self.names(), ['one.mp4', 'two.mp4', 'three.mp4', 'two.mp4', ''])

    def test_clearing_one_slot(self):
        self.open_slots_page()
        self.press(CLEAR)
        self.assertEqual(self.names(), ['', 'two.mp4', 'three.mp4', '', ''])
        self.assertEqual(self.data.next_bankslot, '0-1')
        self.assertEqual(self.driver.current_player.bankslot_number, '*-*')
        self.actions.set_display_mode('SAMPLER')
        self.driver.current_player.get_position = lambda: 3
        self.press('e')  # trimming a clip that lost its slot must not touch another clip
        self.assertEqual([slot['start'] for slot in self.data.bank_data[0]], [-1] * 10)

    def test_consecutive_loading_with_gaps(self):
        following = self.data.get_next_loaded_slot
        self.assertEqual([following(0, [0, 2]), following(2, [0, 2]), following(5, [5, 6]), following(6, [5, 6])], [2, 0, 6, 5])

    def test_same_named_clips_are_told_apart(self):
        self.actions.set_display_mode('BROWSER')
        self.pick('/usb')
        self.pick('/usb/720p')
        slots = {line['path']: line['slot'] for line in self.browser.menu_list}
        self.assertEqual(slots[self.drive + '/usb/one.mp4'], '0-0')
        self.assertEqual(slots[self.drive + '/usb/720p/one.mp4'], '-')

    def test_other_pages_keep_their_numbers(self):
        modes = self.data.get_display_modes_list()
        self.assertEqual(modes[:3], ['SAMPLER', 'BROWSER', 'SETTINGS'])
        self.assertEqual(modes[-1], 'SLOTS')

    def draw_page(self):
        """Returns the page's lines, and what is highlighted as its name"""
        self.data.clip_resolutions.get_label.return_value = '720'
        self.data.player_mode = 'now'
        display = Display.__new__(Display)
        display.data, display.video_driver, display.display_text = self.data, self.driver, mock.MagicMock()
        display._load_display_body()
        inserted = [call[0] for call in display.display_text.insert.call_args_list]
        lines = ''.join(text for index, text in inserted if index == 'end').split('\n')
        start, end = [call[0][1:] for call in display.display_text.tag_add.call_args_list if call[0][0] == 'DISPLAY_MODE'][0]
        return lines, lines[0][int(start.split('.')[1]):int(end.split('.')[1])]

    def test_slots_page_is_told_apart_from_the_sampler(self):
        sampler, name = self.draw_page()
        self.assertEqual(name, '[SAMPLER_]')
        self.assertEqual(sampler[1], '0-slot name              length start end   res')
        self.open_slots_page()
        slots, name = self.draw_page()
        self.assertEqual(name, '[SLOTS___]')
        self.assertIn('move / replace / clear', slots[1])
        self.assertEqual(slots[1].index('start'), sampler[1].index('start'))
        self.assertEqual(slots[2:], sampler[2:])

    def test_page_name_is_highlighted_however_many_pages_come_before(self):
        self.open_slots_page()
        for count in range(12):
            self.data.get_display_modes_list = lambda: ['PAGE'] * count + ['SLOTS']
            self.assertEqual(self.draw_page()[1], '[SLOTS___]')

    def test_trigger_keys_still_play_slots_while_editing(self):
        self.actions.load_slot_2_into_next_player = mock.MagicMock()
        self.open_slots_page()
        self.press('l')
        self.actions.load_slot_2_into_next_player.assert_called_once_with()


if __name__ == '__main__':
    unittest.main()

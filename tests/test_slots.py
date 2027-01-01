"""Checks for editing sampler slots. Needs no Pi. Run with: python3 -m unittest discover tests"""
import json
import os
import shutil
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
from display_centre.menu import BrowserMenu, SettingsMenu, ShadersMenu
from user_input.numpad_input import NumpadInput
from video_centre.shaders import Shaders
from video_centre.video_driver import VideoDriver

UP, DOWN, ENTER, REPLACE, CLEAR, DISPLAY, FUNCTION = 'a', 'b', 'c', 'e', 'f', 'h', 'i'

EDITING, SAMPLER = ('SAMPLER', 'NAV_SLOTS'), ('SAMPLER', 'PLAYER')


class FakeRoot(object):
    """Runs what tk would run later, when the test lets time pass"""
    def __init__(self):
        self.now, self.timers = 0, {}

    def after(self, delay, callback):
        timer = object()
        self.timers[timer] = (self.now + delay, callback)
        return timer

    def after_cancel(self, timer):
        self.timers.pop(timer, None)

    def wait(self, time):
        self.now += time
        for timer, (due, callback) in sorted(self.timers.items(), key=lambda item: item[1][0]):
            if due <= self.now and self.timers.pop(timer, None):
                callback()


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
        data.slot_to_replace = data.shader_slot_to_replace = None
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
        self.root = FakeRoot()
        self.keys = NumpadInput(self.root, data.message_handler, actions.display, actions, data)

    def press(self, *keys):
        for key in keys:
            self.keys.run_action_for_mapped_key(key)

    def key_down(self, key):
        self.keys.on_key_press(types.SimpleNamespace(char=key))

    def key_up(self, key):
        self.keys.on_key_release(types.SimpleNamespace(char=key))

    def tap(self, key, time=50):
        self.key_down(key)
        self.root.wait(time)
        self.key_up(key)
        self.root.wait(200)

    def mode(self):
        return self.data.display_mode, self.data.control_mode

    def start_editing(self):
        self.tap(DISPLAY, 600)
        self.assertEqual(self.mode(), EDITING)

    def names(self):
        return [slot['name'] for slot in self.data.bank_data[0]][:5]

    def pick(self, path):
        paths = [line['path'] for line in self.browser.menu_list]
        self.browser.selected_list_index = paths.index(self.drive + path)
        self.press(ENTER)

    def test_moving_a_clip_keeps_its_trim_and_is_saved(self):
        self.data.update_slot_start_to_this_time(0, 0, 2.5)
        self.start_editing()
        self.press(ENTER, DOWN, DOWN, ENTER)
        self.assertEqual(self.names(), ['two.mp4', 'three.mp4', 'one.mp4', '', ''])
        self.assertEqual(self.data.bank_data[0][2]['start'], 2.5)
        self.assertEqual(self.data._read_json(self.data.BANK_DATA_JSON), self.data.bank_data)
        self.press(UP)  # dropped, so this only moves the cursor
        self.assertEqual(self.names()[2], 'one.mp4')
        self.assertEqual(self.data.selected_slot, 1)

    def test_players_follow_their_clips(self):
        self.start_editing()
        self.press(ENTER, DOWN)
        self.assertEqual(self.driver.current_player.bankslot_number, '0-1')
        self.assertEqual(self.driver.next_player.bankslot_number, '0-0')
        self.assertEqual(self.data.next_bankslot, '0-1')

    def test_held_clip_stops_at_the_ends_but_the_cursor_wraps(self):
        self.start_editing()
        self.press(ENTER, UP)
        self.assertEqual(self.names()[0], 'one.mp4')
        self.press(ENTER, UP)
        self.assertEqual(self.data.selected_slot, 9)

    def test_replacing_one_slot(self):
        self.start_editing()
        self.press(DOWN, REPLACE)
        self.assertEqual(self.data.display_mode, 'BROWSER')
        self.pick('/usb')
        self.pick('/usb/720p')
        self.assertEqual(self.names()[1], 'two.mp4')  # opening folders maps nothing
        self.pick('/usb/720p/one.mp4')
        self.assertEqual(self.names(), ['one.mp4', 'one.mp4', 'three.mp4', '', ''])
        self.assertEqual(self.data.bank_data[0][1]['location'], self.drive + '/usb/720p/one.mp4')
        self.assertEqual(self.mode(), EDITING)
        self.assertEqual(self.driver.next_player.bankslot_number, '*-*')
        self.assertIsNone(self.data.slot_to_replace)

    def test_leaving_the_browser_cancels_a_replacement(self):
        self.start_editing()
        self.press(REPLACE, DISPLAY)
        self.actions.set_display_mode('BROWSER')
        self.pick('/usb')
        self.pick('/usb/two.mp4')
        self.assertEqual(self.names(), ['one.mp4', 'two.mp4', 'three.mp4', 'two.mp4', ''])

    def test_clearing_one_slot(self):
        self.start_editing()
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

    def load_order(self, number):
        return [self.data.get_next_context()['bankslot_number'] for i in range(number)]

    def fill_three_banks(self):
        # bank 1 is empty, and has to be skipped
        self.data.bank_data += [self.data.create_empty_bank(), self.data.create_empty_bank()]
        for slot in (3, 5):
            self.data.bank_data[2][slot] = dict(self.data.bank_data[0][0])

    def test_next_clip_comes_from_the_bank_on_the_screen(self):
        self.fill_three_banks()
        self.assertEqual(self.load_order(4), ['0-0', '0-1', '0-2', '0-0'])
        self.data.bank_number = 2
        self.assertEqual(self.load_order(4), ['0-1', '2-3', '2-5', '2-3'])

    def test_next_clip_can_come_from_all_banks(self):
        self.fill_three_banks()
        self.data.settings['sampler']['LOAD_NEXT_FROM']['value'] = 'all banks'
        everything = ['0-0', '0-1', '0-2', '2-3', '2-5']
        self.assertEqual(self.load_order(6), everything + ['0-0'])
        self.data.bank_number = 1  # only looking at another bank, also an empty one, changes nothing
        self.assertEqual(self.load_order(5), everything[1:] + ['0-0'])
        self.assertEqual(self.data.bank_number, 1)
        self.data.settings['sampler']['LOAD_NEXT']['value'] = 'random'
        self.assertEqual(set(self.load_order(300)), set(everything))

    def test_trim_and_speed_keys_change_the_playing_clip_also_from_another_bank(self):
        self.fill_three_banks()
        self.driver.current_player = types.SimpleNamespace(bankslot_number='2-3', get_position=lambda: 4, change_rate=lambda amount: 1.25)
        self.driver.reload_next_player = mock.MagicMock()
        self.actions.set_playing_sample_start_to_current_duration()
        self.assertEqual(self.data.next_bankslot, '2-3')  # the trimmed clip is lined up again
        self.actions.set_playing_sample_end_to_current_duration()
        self.actions.increase_speed()
        clip = self.data.bank_data[2][3]
        self.assertEqual((clip['start'], clip['end'], clip['rate']), (4, 4, 1.25))
        self.assertEqual([(slot['start'], slot['rate']) for slot in self.data.bank_data[0]], [(-1, 1)] * 10)

    def test_clearing_the_last_slot_of_a_bank_goes_on_in_the_next_bank(self):
        self.fill_three_banks()
        self.data.settings['sampler']['LOAD_NEXT_FROM']['value'] = 'all banks'
        self.data.next_bankslot = '0-2'
        self.data.clear_slot(2)
        self.assertEqual(self.data.next_bankslot, '2-3')

    def test_same_named_clips_are_told_apart(self):
        self.actions.set_display_mode('BROWSER')
        self.pick('/usb')
        self.pick('/usb/720p')
        slots = {line['path']: line['slot'] for line in self.browser.menu_list}
        self.assertEqual(slots[self.drive + '/usb/one.mp4'], '0-0')
        self.assertEqual(slots[self.drive + '/usb/720p/one.mp4'], '-')

    def test_holding_display_turns_editing_on_and_off(self):
        self.start_editing()
        self.press(ENTER)
        self.assertTrue(self.data.is_slot_held)
        self.tap(DISPLAY, 600)
        self.assertEqual(self.mode(), SAMPLER)
        self.assertFalse(self.data.is_slot_held)

    def test_short_press_changes_page_on_release(self):
        self.key_down(DISPLAY)
        self.assertEqual(self.mode(), SAMPLER)
        self.key_up(DISPLAY)
        self.assertEqual(self.data.display_mode, 'BROWSER')
        self.root.wait(1000)
        self.assertEqual(self.data.display_mode, 'BROWSER')
        self.tap(DISPLAY, 600)  # other pages have nothing to edit
        self.assertEqual(self.data.display_mode, 'SETTINGS')

    def test_short_press_leaves_editing_and_stays_on_the_sampler(self):
        self.start_editing()
        self.press(ENTER)
        self.tap(DISPLAY)
        self.assertEqual(self.mode(), SAMPLER)
        self.assertFalse(self.data.is_slot_held)
        self.tap(DISPLAY)
        self.assertEqual(self.mode(), ('BROWSER', 'NAV_BROWSER'))

    def test_function_and_display_goes_back_also_when_held(self):
        for gated in ('off', 'on'):
            self.data.settings['sampler']['FUNC_GATED']['value'] = gated
            self.actions.set_display_mode('SAMPLER')
            self.key_down(FUNCTION)
            self.tap(DISPLAY, 600)
            self.key_up(FUNCTION)
            self.assertEqual(self.data.display_mode, self.data.get_display_modes_list()[-1])
            self.assertFalse(self.data.function_on)

    def test_display_and_number_opens_that_page(self):
        self.actions.shaders = mock.MagicMock()
        for time in (50, 600):
            self.actions.set_display_mode('SAMPLER')
            self.key_down(DISPLAY)
            self.root.wait(time)
            self.tap('l')
            self.key_up(DISPLAY)
            self.root.wait(1000)
            self.assertEqual(self.mode(), ('SETTINGS', 'NAV_SETTINGS'))

    def test_next_key_before_display_is_released_uses_the_new_page(self):
        self.actions.move_browser_selection_down = mock.MagicMock()
        self.key_down(DISPLAY)
        self.key_down(DOWN)
        self.key_up(DISPLAY)
        self.assertEqual(self.data.display_mode, 'BROWSER')
        self.actions.move_browser_selection_down.assert_called_once_with()

    def open_shader_bank(self):
        """Opens the shader bank page with shaders in slots 0 to 2, and the one in slot 0 loaded"""
        data = self.data
        for name in (Shaders.SCALES_JSON, ShadersMenu.CATEGORIES_JSON):
            shutil.copy(os.path.join(ROOT, 'json_objects', name), data.PATH_TO_DATA_OBJECTS)
        data.PATHS_TO_SHADERS = [ROOT + '/Shaders']
        data.settings['shader']['USE_SHADER_BANK']['value'] = 'enabled'
        data.shader_layer = data.selected_shader_slot = 0
        data.shader_bank_data = [data.create_empty_shader_bank() for i in range(3)]
        self.shaders = self.actions.shaders = Shaders(None, mock.MagicMock(), data.message_handler, data)
        for name in ('one.frag', 'two.frag', 'three.frag'):
            data.create_new_shader_mapping_in_first_open(name, '/shaders/' + name)
        self.actions.set_display_mode('SHDR_BNK')
        self.press('j')
        self.shaders.osc_client.reset_mock()

    def edit_shader_bank(self):
        self.open_shader_bank()
        self.tap(DISPLAY, 600)
        self.assertEqual(self.mode(), ('SHDR_BNK', self.data.EDIT_SHADERS))

    def shader_names(self, layer=0):
        return [slot['name'] for slot in self.data.shader_bank_data[layer]][:4]

    def test_short_press_leaves_shader_editing_and_stays_on_the_page(self):
        self.edit_shader_bank()
        self.press(ENTER)
        self.tap(DISPLAY)
        self.assertEqual(self.mode(), ('SHDR_BNK', 'PLAY_SHADER'))
        self.assertFalse(self.data.is_slot_held)
        self.tap(DISPLAY)
        self.assertNotEqual(self.data.display_mode, 'SHDR_BNK')

    def test_moving_a_shader_is_saved_and_leaves_clips_and_the_loaded_shader_alone(self):
        self.edit_shader_bank()
        clips = self.names()
        self.press(ENTER, DOWN, DOWN, ENTER)
        self.assertEqual(self.shader_names(), ['two.frag', 'three.frag', 'one.frag', ''])
        self.assertEqual(self.data._read_json(self.data.SHADER_BANK_DATA_JSON), self.data.shader_bank_data)
        self.assertEqual(self.names(), clips)
        self.assertEqual(self.shaders.selected_shader_list[0]['slot'], 2)
        self.assertFalse(self.shaders.osc_client.send_message.called)
        self.press('j')  # slot 0 holds another shader now, so it has to load
        self.assertEqual(self.shaders.selected_shader_list[0]['name'], 'two.frag')
        self.assertEqual(self.shaders.osc_client.send_message.call_args[0][1][0], '/shaders/two.frag')

    def test_held_shader_stops_at_the_ends_and_is_dropped_when_the_layer_changes(self):
        self.edit_shader_bank()
        self.press(ENTER, UP)
        self.assertEqual(self.shader_names()[0], 'one.frag')
        self.press(FUNCTION, 'k', DOWN)
        self.assertEqual(self.data.shader_layer, 1)
        self.assertEqual(self.shader_names(1), [''] * 4)
        self.assertEqual(self.shader_names(0), ['one.frag', 'two.frag', 'three.frag', ''])

    def test_clearing_one_shader_slot(self):
        self.edit_shader_bank()
        self.press(CLEAR)
        self.assertEqual(self.shader_names(), ['', 'two.frag', 'three.frag', ''])
        self.assertIsNone(self.shaders.selected_shader_list[0]['slot'])
        self.press(ENTER)
        self.assertFalse(self.data.is_slot_held)
        self.data.create_new_shader_mapping_in_first_open('new.frag', '/shaders/new.frag')
        self.press('j')
        self.assertEqual(self.shaders.selected_shader_list[0]['name'], 'new.frag')

    def test_function_and_2_clears_shaders_and_not_clips_while_editing(self):
        self.edit_shader_bank()
        clips = self.names()
        self.press(FUNCTION, 'l')
        self.assertEqual(self.shader_names(), [''] * 4)
        self.assertEqual(self.names(), clips)
        self.assertIsNone(self.shaders.selected_shader_list[0]['slot'])

    def test_replacing_one_shader_slot(self):
        self.edit_shader_bank()
        self.press(DOWN, REPLACE)
        self.assertEqual(self.mode(), ('SHADERS', 'NAV_SHADERS'))
        self.assertIn('pick a shader for slot 0-1', self.draw_page()[0][1])
        menu, lines = self.shaders.shaders_menu, self.shaders.shaders_menu_list
        is_file = [menu.extract_file_type_and_name_from_menu_format(line['name'])[0] for line in lines]
        menu.selected_list_index = is_file.index(False)
        self.press(ENTER)  # a folder only opens
        self.assertEqual(self.data.shader_slot_to_replace, (0, 1))
        lines = self.shaders.shaders_menu_list
        is_file = [menu.extract_file_type_and_name_from_menu_format(line['name'])[0] for line in lines]
        menu.selected_list_index = is_file.index(True)
        picked = lines[is_file.index(True)]
        self.press(FUNCTION, 'k', ENTER)  # goes in the slot that was asked for, also from another layer
        self.assertEqual(self.data.shader_bank_data[0][1]['path'], picked['path'])
        self.assertEqual(self.data.shader_layer, 0)
        self.assertEqual(self.mode(), ('SHDR_BNK', self.data.EDIT_SHADERS))
        self.assertIsNone(self.data.shader_slot_to_replace)
        self.assertFalse(self.shaders.osc_client.send_message.called)

    def test_leaving_the_shader_page_cancels_a_replacement(self):
        self.edit_shader_bank()
        self.press(REPLACE)
        self.tap(DISPLAY)
        self.assertIsNone(self.data.shader_slot_to_replace)
        self.assertEqual(self.shader_names(), ['one.frag', 'two.frag', 'three.frag', ''])

    def test_shader_editing_is_told_apart_from_playing(self):
        self.open_shader_bank()
        bank, name = self.draw_page()
        self.assertEqual(name, '[SHDR_BNK]')
        self.assertIn('x0:', bank[1])
        self.tap(DISPLAY, 600)
        editing, name = self.draw_page()
        self.assertEqual(name, '[EDITING_]')
        self.assertIn('move / replace / clear', editing[1])
        self.assertEqual(editing[2:], bank[2:])

    def draw_page(self):
        """Returns the page's lines, and what is highlighted as its name"""
        self.data.clip_resolutions.get_label.return_value = '720'
        self.data.player_mode = 'now'
        display = Display.__new__(Display)
        display.data, display.video_driver, display.display_text = self.data, self.driver, mock.MagicMock()
        display.shaders = self.actions.__dict__.get('shaders')
        display._load_display_body()
        inserted = [call[0] for call in display.display_text.insert.call_args_list]
        lines = ''.join(text for index, text in inserted if index == 'end').split('\n')
        start, end = [call[0][1:] for call in display.display_text.tag_add.call_args_list if call[0][0] == 'DISPLAY_MODE'][0]
        return lines, lines[0][int(start.split('.')[1]):int(end.split('.')[1])]

    def test_editing_is_told_apart_from_playing(self):
        sampler, name = self.draw_page()
        self.assertEqual(name, '[SAMPLER_]')
        self.assertEqual(sampler[1], '0-slot name              length start end   res')
        self.start_editing()
        slots, name = self.draw_page()
        self.assertEqual(name, '[EDITING_]')
        self.assertIn('move / replace / clear', slots[1])
        self.assertEqual(slots[1].index('start'), sampler[1].index('start'))
        self.assertEqual(slots[2:], sampler[2:])

    def test_page_name_is_highlighted_however_many_pages_come_before(self):
        for count in range(12):
            self.data.get_display_modes_list = lambda: ['PAGE'] * count + ['SAMPLER']
            self.assertEqual(self.draw_page()[1], '[SAMPLER_]')

    def test_theme_setting_changes_the_colours_at_once(self):
        display = Display.__new__(Display)
        display.data, display.display_text, self.actions.display = self.data, mock.MagicMock(), display
        display.settings_menu = SettingsMenu(self.data, self.data.message_handler, 10)
        self.data.save_settings = mock.MagicMock()
        for item in ('display', 'THEME'):
            names = [line['name'].strip(' /|') for line in display.settings_menu.menu_list]
            display.settings_menu.selected_list_index = names.index(item)
            self.actions.enter_on_settings_selection()
        self.assertEqual(self.data.settings['display']['THEME']['value'], 'dark')
        self.data.save_settings.assert_called_once_with()
        display.display_text.configure.assert_called_once_with(background='black', foreground='#b8b8b8')
        display.display_text.tag_configure.assert_any_call('SELECT', background='yellow', foreground='black',
                                                                 font=('Liberation Mono', 13, 'bold'))

    def test_themes_have_the_same_tags_in_the_same_order(self):
        normal, dark = [[tag[0] for tag in Display.THEMES[name]['TAGS']] for name in ('normal', 'dark')]
        self.assertEqual(normal, dark)
        self.assertEqual(set(Display.THEMES), set(self.data.settings['display']['THEME']['options']))

    def test_trigger_keys_still_play_slots_while_editing(self):
        self.actions.load_slot_2_into_next_player = mock.MagicMock()
        self.start_editing()
        self.press('l')
        self.actions.load_slot_2_into_next_player.assert_called_once_with()


if __name__ == '__main__':
    unittest.main()

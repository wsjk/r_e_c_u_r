"""Checks for the shader page. Needs no Pi. Run with: python3 -m unittest discover tests"""
import json
import os
import re
import shutil
import sys
import tempfile
import unittest
from unittest import mock

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)
for name in ('omxplayer', 'omxplayer.player'):
    sys.modules.setdefault(name, mock.MagicMock())

from data_centre.data import Data
from display_centre.display import Display
from display_centre.menu import ShadersMenu
from video_centre.shaders import Shaders


def read_json(name):
    with open(os.path.join(REPO, 'json_objects', name)) as json_file:
        return json.load(json_file)


CATEGORIES = read_json(ShadersMenu.CATEGORIES_JSON)
SCALES = read_json(Shaders.SCALES_JSON)


def every_category(categories):
    for category in categories:
        yield category
        for inner in every_category(category.get('folders', [])):
            yield inner


class TestShaderMenu(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.folder)
        self.repo_shaders = os.path.join(REPO, 'Shaders')
        self.data = mock.Mock(PATHS_TO_SHADERS=[self.folder, self.repo_shaders, '/not/there'], shader_layer=0)
        self.data._read_json.side_effect = read_json
        self.data.create_new_shader_mapping_in_first_open.return_value = True
        self.shaders = Shaders(None, mock.Mock(), mock.Mock(), self.data)

    def add_file(self, name):
        path = os.path.join(self.folder, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w') as shader:
            shader.write('//1-input')
        return path

    def use_x3_as_speed(self, value):
        self.data.settings = read_json('settings_default.json')
        self.data.settings['shader']['X3_AS_SPEED']['value'] = value

    def rows(self):
        return [line['name'] for line in self.shaders.shaders_menu_list]

    def enter(self, name, number=0):
        self.shaders.shaders_menu_list = self.shaders.generate_shaders_list()
        rows = [i for i, row in enumerate(self.rows()) if row.strip() == name]
        self.shaders.shaders_menu.selected_list_index = rows[number]
        return self.shaders.enter_on_shaders_selection()

    def test_starts_with_the_inputs_and_the_effects_open(self):
        rows = self.rows()
        self.assertEqual(rows[:3], ['No video (patterns)|', 'One video (effects)/', '  Color|'])
        self.assertEqual(rows[-2:], ['Two videos (mix + key)|', 'All by folder|'])

    def test_folders_inside_folders(self):
        self.add_file('squareTunnel.frag')
        self.add_file('tunnel.frag')
        self.enter('Tunnel + spiral|')
        self.enter('Square tunnels|')
        rows = self.rows()
        start = rows.index('  Tunnel + spiral/')
        self.assertEqual(rows[start + 1], '    Square tunnels/')
        self.assertIn('      squareTunnel.frag', rows)
        self.assertIn('    Round + spiral|', rows)
        self.enter('Tunnel + spiral/')
        self.assertNotIn('    Square tunnels/', self.rows())

    def test_every_shader_of_the_repo_has_a_category(self):
        self.assertNotIn('Not sorted|', self.rows())

    def test_a_category_with_no_shader_on_this_pi_is_hidden(self):
        self.assertNotIn('  No effect|', self.rows())
        self.add_file('fx/noEffect01.frag')
        self.shaders.shaders_menu_list = self.shaders.generate_shaders_list()
        self.assertIn('  No effect|', self.rows())

    def test_shaders_in_any_folder_are_sorted_by_what_they_do(self):
        path = self.add_file('deep/fx/thermal.frag')
        self.enter('Color|')
        line = [l for l in self.shaders.shaders_menu_list if l['name'] == '    thermal.frag'][0]
        self.assertEqual((line['path'], line['note'], line['shad_type']), (path, 'heat camera', '1in'))

    def test_an_unknown_shader_is_listed_as_not_sorted(self):
        self.add_file('mine.frag')
        self.add_file('notes.txt')
        self.enter('Not sorted|')
        rows = self.rows()
        self.assertEqual(rows[rows.index('Not sorted/') + 1:], ['  mine.frag', 'All by folder|'])

    def test_the_real_folders_are_still_there(self):
        self.enter('All by folder|')
        self.enter('1-input|')
        self.assertIn('    mirror.frag', self.rows())

    def test_shaders_with_the_same_name_load_and_map_their_own_file(self):
        self.enter('Light + blur|')
        wanted = [os.path.join(self.repo_shaders, d, 'spotlight.frag') for d in ('0-input', '1-input')]
        for number, path in enumerate(wanted):
            self.assertFalse(self.enter('spotlight.frag', number)[1])
            self.assertEqual(self.shaders.selected_shader_list[0]['path'], path)
            self.shaders.map_on_shaders_selection()
            self.data.create_new_shader_mapping_in_first_open.assert_called_with('spotlight.frag', path)
        self.assertTrue(self.enter('spotlight.frag', 1)[1])

    def test_heavy_shaders_are_sent_with_a_smaller_scale(self):
        self.shaders.selected_shader_list[0] = dict(name='zoom_clouds.frag', path='/x/zoom_clouds.frag', shad_type='0in', param_number=4)
        self.shaders.load_selected_shader()
        self.shaders.osc_client.send_message.assert_called_with('/shader/0/load', ['/x/zoom_clouds.frag', False, 4, 0.75])
        self.shaders.selected_shader_list[0] = dict(name='mirror.frag', path='/x/mirror.frag', shad_type='1in', param_number=4)
        self.shaders.load_selected_shader()
        self.shaders.osc_client.send_message.assert_called_with('/shader/0/load', ['/x/mirror.frag', False, 4, 1.0])

    def test_scales_are_for_known_shaders(self):
        known = set(os.path.basename(e) for c in every_category(CATEGORIES) for e in c.get('shaders', {}))
        self.assertEqual(set(SCALES) - known, set())
        self.assertTrue(all(0.25 <= scale <= 1 for scale in SCALES.values()))

    def test_bundled_shaders_have_no_mistakes_that_stop_them_loading(self):
        for path in self.shaders.shaders_menu._find_shaders():
            with open(path, errors='ignore') as shader:
                code = re.sub(r'//.*', '', shader.read())
            self.assertIsNone(re.search(r'\b(input|output)\b', code), path)  # reserved words in GLSL
            self.assertIsNone(re.search(r'^\s*uniform[^;]*$', code, re.M), path)

    def test_keys_step_the_speed_when_the_fourth_param_is_the_speed(self):
        self.use_x3_as_speed('enabled')
        self.shaders.focused_param = 3
        self.assertEqual(self.shaders.get_knob_value(0, 3), 0.75)
        speeds = []
        for step in (self.shaders.increase_this_param, self.shaders.increase_this_param, self.shaders.decrease_this_param):
            step(0.1)
            speeds.append(round(self.shaders.get_knob_value(0, 3), 2))
        self.assertEqual(speeds, [0.85, 0.95, 0.85])
        self.assertEqual(round(self.shaders.selected_speed_list[0], 2), 0.85)
        self.assertEqual(self.shaders.selected_param_list[0], [0.0] * 4)

    def test_keys_step_the_fourth_param_when_it_is_not_the_speed(self):
        self.use_x3_as_speed('disabled')
        self.shaders.focused_param = 3
        self.shaders.increase_this_param(0.1)
        self.shaders.increase_this_param(0.1)
        self.assertEqual(round(self.shaders.get_knob_value(0, 3), 2), 0.2)
        self.assertEqual(self.shaders.selected_speed_list[0], 0.75)

    def test_mapping_keeps_the_path_it_is_given(self):
        data = Data.__new__(Data)
        data.shader_layer = 0
        data.shader_bank_data = [Data.create_empty_shader_bank()]
        data._update_json = mock.Mock()
        self.assertTrue(data.create_new_shader_mapping_in_first_open('a.frag', '/x/a.frag'))
        self.assertEqual(data.shader_bank_data[0][0]['path'], '/x/a.frag')

    def test_categories_fit_the_screen_and_list_a_shader_once(self):
        categories = list(every_category(CATEGORIES))
        names = [c['name'] for c in categories]
        self.assertEqual(len(names), len(set(names)))  # a folder is open or closed by its name
        entries = [entry for c in categories for entry in c.get('shaders', {})]
        self.assertEqual(len(entries), len(set(entries)))
        menu = self.shaders.shaders_menu
        for path in entries:
            if not menu._find_path(menu._find_shaders(), path):
                self.add_file(path)
        menu.open_folders = names
        lines = [line for line in self.shaders.generate_shaders_list() if line['is_shader']]
        self.assertEqual(len(lines), len(entries))
        for line in lines:
            text = Display.format_shader_line(line)
            self.assertTrue(text.startswith(os.path.splitext(line['name'])[0] + ' '), text)
            self.assertTrue(line['note'] and ' {} '.format(line['note']) in text, text)
            self.assertEqual(len(text), 48)

    def test_a_line_without_a_note_shows_the_file_name(self):
        line = Display.format_shader_line(dict(name='    mine.frag', note='', shad_type='1in'))
        self.assertEqual(line, '{:<40} {:<5} \n'.format('    mine.frag', '1in'))


if __name__ == '__main__':
    unittest.main()

"""Checks for the shader page. Needs no Pi. Run with: python3 -m unittest discover tests"""
import json
import os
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

with open(os.path.join(REPO, 'json_objects', ShadersMenu.CATEGORIES_JSON)) as categories_file:
    CATEGORIES = json.load(categories_file)


class TestShaderMenu(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.folder)
        self.repo_shaders = os.path.join(REPO, 'Shaders')
        self.data = mock.Mock(PATHS_TO_SHADERS=[self.folder, self.repo_shaders, '/not/there'], shader_layer=0)
        self.data._read_json.return_value = CATEGORIES
        self.data.create_new_shader_mapping_in_first_open.return_value = True
        self.shaders = Shaders(None, mock.Mock(), mock.Mock(), self.data)

    def add_file(self, name):
        path = os.path.join(self.folder, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w') as shader:
            shader.write('//1-input')
        return path

    def rows(self):
        return [line['name'] for line in self.shaders.shaders_menu_list]

    def enter(self, name, number=0):
        self.shaders.shaders_menu_list = self.shaders.generate_shaders_list()
        rows = [i for i, row in enumerate(self.rows()) if row.strip() == name]
        self.shaders.shaders_menu.selected_list_index = rows[number]
        return self.shaders.enter_on_shaders_selection()

    def test_starts_with_closed_folders_in_the_order_of_the_file(self):
        rows = self.rows()
        self.assertEqual(rows[0], 'Color|')
        self.assertEqual(rows[-1], 'All by folder|')
        names = [c['name'] + '|' for c in CATEGORIES]
        self.assertEqual(rows[:-1], [name for name in names if name in rows])

    def test_every_shader_of_the_repo_has_a_category(self):
        self.assertNotIn('Not sorted|', self.rows())

    def test_a_category_with_no_shader_on_this_pi_is_hidden(self):
        self.assertNotIn('No effect|', self.rows())
        self.add_file('fx/noEffect01.frag')
        self.shaders.shaders_menu_list = self.shaders.generate_shaders_list()
        self.assertIn('No effect|', self.rows())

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
        self.assertEqual(rows[rows.index('Not sorted/') + 1:], ['    mine.frag', 'All by folder|'])

    def test_the_real_folders_are_still_there(self):
        self.enter('All by folder|')
        self.enter('1-input|')
        self.assertIn('        mirror.frag', self.rows())

    def test_shaders_with_the_same_name_load_and_map_their_own_file(self):
        self.enter('Light + blur|')
        wanted = [os.path.join(self.repo_shaders, d, 'spotlight.frag') for d in ('0-input', '1-input')]
        for number, path in enumerate(wanted):
            self.assertFalse(self.enter('spotlight.frag', number)[1])
            self.assertEqual(self.shaders.selected_shader_list[0]['path'], path)
            self.shaders.map_on_shaders_selection()
            self.data.create_new_shader_mapping_in_first_open.assert_called_with('spotlight.frag', path)
        self.assertTrue(self.enter('spotlight.frag', 1)[1])

    def test_mapping_keeps_the_path_it_is_given(self):
        data = Data.__new__(Data)
        data.shader_layer = 0
        data.shader_bank_data = [Data.create_empty_shader_bank()]
        data._update_json = mock.Mock()
        self.assertTrue(data.create_new_shader_mapping_in_first_open('a.frag', '/x/a.frag'))
        self.assertEqual(data.shader_bank_data[0][0]['path'], '/x/a.frag')

    def test_categories_fit_the_screen_and_list_a_shader_once(self):
        entries = [entry for c in CATEGORIES for entry in c['shaders']]
        self.assertEqual(len(entries), len(set(entries)))
        for category in CATEGORIES:
            self.assertLessEqual(len(category['name']), 29)
            for entry, note in category['shaders'].items():
                name = os.path.splitext(os.path.basename(entry))[0]
                self.assertTrue(len(name) <= 16 and 0 < len(note) <= 19, (name, note))
                line = Display.format_shader_line(dict(name='    ' + name + '.frag', note=note, shad_type='2in'))
                self.assertEqual(line, '    {:<16} {:<20}{:<5} \n'.format(name, note, '2in'))

    def test_a_line_without_a_note_shows_the_file_name(self):
        line = Display.format_shader_line(dict(name='    mine.frag', note='', shad_type='1in'))
        self.assertEqual(line, '{:<40} {:<5} \n'.format('    mine.frag', '1in'))


if __name__ == '__main__':
    unittest.main()

import os


class Menu(object):
    def __init__(self, data, message_handler, menu_height):
        self.data = data
        self.message_handler = message_handler
        self.open_folders = []
        self.menu_list = []
        self.menu_height = menu_height
        self.top_menu_index = 0

        self.selected_list_index = 0

    def navigate_menu_up(self):
        if self.selected_list_index != 0:
            if self.selected_list_index == self.top_menu_index:
                self.top_menu_index -= 1
            self.selected_list_index -= 1
        else:
            last_list_index = len(self.menu_list) - 1
            self.selected_list_index = last_list_index
            self.top_menu_index = last_list_index - (self.menu_height - 1)
            if self.top_menu_index < 0:
                self.top_menu_index = 0

    def navigate_menu_page_up(self):
        if self.top_menu_index < self.menu_height:
            self.top_menu_index = 0
            self.selected_list_index = 0
        else:
            self.top_menu_index -= self.menu_height
            self.selected_list_index -= self.menu_height
        print('self.top_menu_index ', self.top_menu_index)

    def navigate_menu_down(self):
        last_list_index = len(self.menu_list) - 1
        if self.selected_list_index != last_list_index:
            bot_menu_index = self.top_menu_index + self.menu_height - 1
            if self.selected_list_index == bot_menu_index:
                self.top_menu_index += 1
            self.selected_list_index += 1
        else:
            self.top_menu_index = 0
            self.selected_list_index = self.top_menu_index

    def navigate_menu_page_down(self):
        if self.top_menu_index >= len(self.menu_list) - self.menu_height:
            self.selected_list_index = (len(self.menu_list) - 1)
        else:
            self.top_menu_index += self.menu_height
            self.selected_list_index = min(self.menu_height + self.selected_list_index, len(self.menu_list) - 1)

    def update_open_folders(self, folder_name):
        if folder_name not in self.open_folders:
            self.open_folders.append(folder_name)
        else:
            self.open_folders.remove(folder_name)

    def _check_folder_state(self, folder_name):
        ######## used for displaying folders as open or closed ########
        if folder_name in self.open_folders:
            return True, '/'
        else:
            return False, '|'

    @staticmethod
    def extract_file_type_and_name_from_menu_format(dir_name):
        # removes whitespace and folder state from display item ########
        if dir_name.endswith('|') or dir_name.endswith('/'):
            return False, dir_name.lstrip()[:-1]
        else:
            return True, dir_name.lstrip()


class BrowserMenu(Menu):
    def __init__(self, data, message_handler, menu_height):
        Menu.__init__(self, data, message_handler, menu_height)
        self.generate_browser_list()

    def generate_browser_list(self):
        ######## starts the recursive process of listing all folders and video files to display ########
        self.menu_list = []
        for path in self.data.PATHS_TO_BROWSER:
            self._add_folder_to_browser_list(path, 0)

        for browser_line in self.menu_list:
            is_file, name = self.extract_file_type_and_name_from_menu_format(browser_line['name'])
            if is_file:
                is_slotted, bankslot_number = self._is_file_in_bank_data(browser_line['path'])
                if is_slotted:
                    browser_line['slot'] = bankslot_number

    def refresh_browser_list(self):
        ######## lists the files again, and keeps the same line selected if new files moved it ########
        selected = self.menu_list[self.selected_list_index]['path'] if self.menu_list else None
        self.generate_browser_list()
        paths = [line['path'] for line in self.menu_list]
        if selected in paths:
            moved = paths.index(selected) - self.selected_list_index
            self.selected_list_index += moved
            self.top_menu_index = max(0, self.top_menu_index + moved)

    def _add_folder_to_browser_list(self, current_path, current_level):
        ######## adds the folders and mp4 files at the current level to the results list. recursively recalls at deeper level if folder is open ########
        root, dirs, files = next(os.walk(current_path))

        indent = ' ' * 4 * (current_level)
        for folder in sorted(dirs):
            if folder[0]=='.':
                continue
            next_path = '{}/{}'.format(root, folder)
            is_open, char = self._check_folder_state(next_path)
            self.menu_list.append(dict(name='{}{}{}'.format(indent, folder, char), slot='x', path=next_path))
            if (is_open):
                next_level = current_level + 1
                self._add_folder_to_browser_list(next_path, next_level)

        files.sort()
        for f in files:
            if f[0]=='.':
                continue
            split_name = os.path.splitext(f)
            if (split_name[1].lower() in ['.mp4', '.mkv', '.avi', '.mov']):
                self.menu_list.append(dict(name='{}{}'.format(indent, f), slot='-', path='{}/{}'.format(root, f)))

    def _is_file_in_bank_data(self, path):
        ######## used for displaying the mappings in browser view ########
        for bank_index, bank in enumerate(self.data.bank_data):
            for slot_index, slot in enumerate(bank):
                if path == slot['location']:
                    return True, '{}-{}'.format(bank_index, slot_index)
        return False, ''

    def get_selected_clip(self):
        ######## name and path, or nothing if a folder is selected ########
        if self.menu_list:
            selected = self.menu_list[self.selected_list_index]
            is_file, name = self.extract_file_type_and_name_from_menu_format(selected['name'])
            if is_file:
                return name, selected['path']
        return None, None

    def enter_on_browser_selection(self):
        ######## opens or closes a folder, or maps a clip. returns True if it replaced the clip in a slot ########
        selected = self.menu_list[self.selected_list_index]
        is_file, name = self.extract_file_type_and_name_from_menu_format(selected['name'])
        has_replaced = False
        if not is_file:
            self.update_open_folders(selected['path'])
        elif self.data.slot_to_replace:
            self.data.bank_number, slot_number = self.data.slot_to_replace
            has_replaced = self.data.create_new_slot_mapping(slot_number, name, selected['path'])
        else:
            is_successful = self.data.create_new_slot_mapping_in_first_open(name, selected['path'])
            if not is_successful:
                self.message_handler.set_message('INFO', 'current bank is full')
        self.generate_browser_list()
        return has_replaced


class SettingsMenu(Menu):
    FOLDER_ORDER = ['video', 'sampler', 'user_input', 'capture', 'shader', 'detour', 'display', 'system']
    SAMPLER_ORDER = ['LOOP_TYPE', 'LOAD_NEXT', 'LOAD_NEXT_FROM', 'RAND_START_MODE', 'RESET_PLAYERS', 'FIXED_LENGTH_MODE', 'FIXED_LENGTH', 'FIXED_LENGTH_MULTIPLY']
    VIDEO_ORDER = ['VIDEOPLAYER_BACKEND']
    USER_INPUT_ORDER = ['MIDI_INPUT', 'MIDI_STATUS', 'CYCLE_MIDI_PORT', 'OSC_INPUT', 'ACCESS_POINT', 'REMOTE_SERVER', 'SHOW_IP']
    CAPTURE_ORDER = ['DEVICE', 'TYPE']
    SHADER_ORDER = ['USER_SHADER']
    DETOUR_ORDER = ['TRY_DEMO']
    DISPLAY_ORDER = ['THEME']
    SYSTEM_ORDER = []

    SETTINGS_TO_HIDE = ['OUTPUT']

    def __init__(self, data, message_handler, menu_height):

        Menu.__init__(self, data, message_handler, menu_height)
        self.generate_settings_list()

    def generate_settings_list(self):
        self.check_for_settings_to_hide()

        self.menu_list = []
        ordered_folders = self.order_keys_from_list(self.data.settings, self.FOLDER_ORDER)
        for (setting_folder_key, setting_folder_item) in ordered_folders:
            if setting_folder_key in self.open_folders:
                self.menu_list.append(dict(name='{}/'.format(setting_folder_key), value=''))
                order_list_name = '{}_ORDER'.format(setting_folder_key.upper())
                ordered_value = self.order_keys_from_list(setting_folder_item, getattr(self, order_list_name))
                for (setting_details_key, setting_details_item) in ordered_value:
                    if not setting_details_key in self.SETTINGS_TO_HIDE:
                        self.menu_list.append(dict(name='   {}'.format(setting_details_key), value=self.data.make_empty_if_none(setting_details_item['value'])))
            else:
                self.menu_list.append(dict(name='{}|'.format(setting_folder_key), value=''))

    def enter_on_setting_selection(self):
        is_file, name = self.extract_file_type_and_name_from_menu_format(
                self.menu_list[self.selected_list_index]['name'])
        if is_file:
            folder, setting_name, setting_details = self.data.get_setting_and_folder_from_name(name)
            if setting_details['value'] in setting_details['options']:
                current_value_index = setting_details['options'].index(setting_details['value'])
                new_value_index = (current_value_index + 1) % len(setting_details['options'])
                setting_details = self.data.update_setting_value(folder, setting_name, setting_details['options'][new_value_index])
            self.generate_settings_list()
            return True, setting_details
        else:
            self.update_open_folders(name)
            self.generate_settings_list()
            return False, ''

    def check_for_settings_to_hide(self):
        self.SETTINGS_TO_HIDE = ['OUTPUT']
        if self.data.settings['video']['VIDEOPLAYER_BACKEND']['value'] != 'omxplayer':
            self.SETTINGS_TO_HIDE = self.SETTINGS_TO_HIDE + ['SCREEN_MODE', 'BACKGROUND_COLOUR', 'FRAMERATE', 'IMAGE_EFFECT', 'RESOLUTION', 'SHUTTER']
        else:
            self.SETTINGS_TO_HIDE = self.SETTINGS_TO_HIDE + ['LOOP_TYPE']

    @staticmethod
    def order_keys_from_list(dictionary, order_list):
        ordered_tuple_list = []
        for order_key in order_list:
            if order_key in dictionary:
                ordered_tuple_list.append((order_key, dictionary[order_key]))
        for other_key in sorted(dictionary):
            if other_key not in [i[0] for i in ordered_tuple_list]:
                ordered_tuple_list.append((other_key, dictionary[other_key]))
        return ordered_tuple_list


class PluginsMenu(Menu):
    def __init__(self, data, message_handler, menu_height):
        Menu.__init__(self, data, message_handler, menu_height)

    def enter_on_plugins_selection(self):
        selected_item = sorted(self.data.enabled_plugins)[self.selected_list_index]
        state = self.data.enabled_plugins[selected_item]
        self.data.update_enabled_plugins(selected_item, not state)
        if state:
            self.data.plugins.stop_plugin_name(selected_item)
        else:
            self.data.plugins.start_plugin_name(selected_item)


class ShadersMenu(Menu):
    SHADER_TYPES = ('.frag', '.shader', '.glsl', '.glslf', '.fsh')
    CATEGORIES_JSON = 'shader_categories.json'
    INDENT = '  '
    UNSORTED = 'Not sorted'
    ALL_FOLDERS = 'All by folder'

    def __init__(self, data, message_handler, menu_height):
        Menu.__init__(self, data, message_handler, menu_height)
        self.categories = self.data._read_json(self.CATEGORIES_JSON)
        self.open_folders = [category['name'] for category in self.categories if category.get('open')]

    def generate_raw_shaders_list(self):
        ######## lists the shaders by what they do, then the ones in no category, then the real folders ########
        self.menu_list = []
        found = self._find_shaders()
        for category in self.categories:
            self._add_category(category, found, 0)

        sorted_names = self._names_in(self.categories)
        unsorted = [(path, '') for path in found if os.path.basename(path) not in sorted_names]
        if unsorted and self._add_folder_line(self.UNSORTED, 0):
            self._add_shader_lines(unsorted, 1)

        if self._add_folder_line(self.ALL_FOLDERS, 0):
            for path in self.data.PATHS_TO_SHADERS:
                self._add_folder_to_shaders_list(path, 1)
        return self.menu_list

    def _find_shaders(self):
        ######## returns the path of every shader, in the order they are searched ########
        found = []
        for top_path in self.data.PATHS_TO_SHADERS:
            for root, dirs, files in os.walk(top_path):
                dirs[:] = sorted(d for d in dirs if d[0] != '.')
                found.extend('{}/{}'.format(root, f) for f in sorted(files) if self._is_shader(f))
        return found

    @staticmethod
    def _find_path(found, entry):
        ######## an entry is a file name, or folder/file name where two folders have the same file name ########
        for path in found:
            if path.endswith('/' + entry):
                return path
        return None

    def _is_shader(self, file_name):
        return file_name[0] != '.' and os.path.splitext(file_name)[1].lower() in self.SHADER_TYPES

    def _names_in(self, categories):
        ######## the file names in these categories and the ones inside them ########
        names = set()
        for category in categories:
            names.update(os.path.basename(entry) for entry in category.get('shaders', {}))
            names |= self._names_in(category.get('folders', []))
        return names

    def _add_category(self, category, found, level):
        ######## a category with no shader on this pi, here or further inside, is not listed ########
        present = set(os.path.basename(path) for path in found)
        if not present & self._names_in([category]) or not self._add_folder_line(category['name'], level):
            return
        for folder in category.get('folders', []):
            self._add_category(folder, found, level + 1)
        shaders = [(self._find_path(found, entry), note) for entry, note in category.get('shaders', {}).items()]
        self._add_shader_lines([(path, note) for path, note in shaders if path], level + 1)

    def _add_shader_lines(self, shaders, level):
        for path, note in sorted(shaders, key=lambda shader: (os.path.basename(shader[0]).lower(), shader[0])):
            self._add_shader_line(path, level, note)

    def _add_folder_line(self, name, level):
        is_open, char = self._check_folder_state(name)
        self.menu_list.append(dict(name='{}{}{}'.format(self.INDENT * level, name, char), is_shader=False))
        return is_open

    def _add_shader_line(self, path, level, note=''):
        name = '{}{}'.format(self.INDENT * level, os.path.basename(path))
        self.menu_list.append(dict(name=name, is_shader=True, path=path, note=note))

    def _add_folder_to_shaders_list(self, current_path, current_level):
        ######## adds the folders and shader files at the current level to the results list. recursively recalls at deeper level if folder is open ########
        if not os.path.isdir(current_path):
            return
        root, dirs, files = next(os.walk(current_path))

        for folder in sorted(dirs):
            if folder[0] != '.' and self._add_folder_line(folder, current_level):
                self._add_folder_to_shaders_list('{}/{}'.format(root, folder), current_level + 1)

        for f in sorted(files):
            if self._is_shader(f):
                self._add_shader_line('{}/{}'.format(root, f), current_level)

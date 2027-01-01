import collections
import json
import os
import subprocess
import threading
import xml.etree.ElementTree as ET
from random import randint

from omxplayer.player import OMXPlayer

from data_centre import card, plugin_collection
from data_centre.clip_converter import ClipConverter
from data_centre.clip_resolutions import ClipResolutions
from data_centre.safe_write import write_json_safely, write_safely


class AsyncWrite(threading.Thread):
    def __init__(self, filename, data, mode='json'):
        threading.Thread.__init__(self)
        self.filename = filename
        self.data = data
        self.mode = mode

    def run(self):
        if self.mode == 'json':
            write_json_safely(self.filename, self.data)
        else:
            write_safely(self.filename, self.data.encode())


class Data(object):
    BANK_DATA_JSON = 'display_data.json'
    SHADER_BANK_DATA_JSON = 'shader_bank_data.json'
    # control modes of slot editing. The number keys keep loading shaders while the shader bank is edited
    EDIT_CLIPS = 'NAV_SLOTS'
    EDIT_SHADERS = ['NAV_SLOTS', 'PLAY_SHADER']
    SETTINGS_JSON = 'settings.json'
    ENABLED_PLUGINS_JSON = 'enabled_plugins.json'
    DEFAULT_SETTINGS_JSON = 'settings_default.json'
    KEYPAD_MAPPING_JSON = 'keypad_action_mapping.json'
    OSC_MAPPING_JSON = 'osc_action_mapping.json'
    MIDI_MAPPING_JSON = 'midi_action_mapping.json'
    ANALOG_MAPPING_JSON = 'analog_action_mapping.json'
    EMPTY_SLOT = dict(name='', location='', length=-1, start=-1, end=-1, rate=1)
    PATH_TO_DATA_OBJECTS = '/home/pi/r_e_c_u_r/json_objects/'
    PATH_TO_EXTERNAL_DEVICES = '/media/pi'
    PATH_TO_RECORDINGS = '/home/pi/Videos/'
    PATH_TO_OPENFRAMEWORKS = '/home/pi/openframeworks10.1/'
    PATH_TO_CONJUR_DATA = PATH_TO_OPENFRAMEWORKS + 'apps/myApps/c_o_n_j_u_r/bin/data/settings.xml'
    PATH_TO_DEFAULT_CONJUR_DATA = PATH_TO_OPENFRAMEWORKS + 'apps/myApps/c_o_n_j_u_r/bin/data/settings_default.xml'

    def __init__(self, message_handler):
        self.message_handler = message_handler

        # self.EMPTY_BANK = [self.EMPTY_SLOT for i in range(10)]
        self.PATHS_TO_BROWSER = [self.PATH_TO_EXTERNAL_DEVICES, '/home/pi/Videos']
        self.PATHS_TO_SHADERS = [self.PATH_TO_EXTERNAL_DEVICES, '/home/pi/r_e_c_u_r/Shaders', '/home/pi/Shaders']
        self.PATHS_TO_PLUGIN_DATA = ['/home/pi/r_e_c_u_r/json_objects/plugins', self.PATH_TO_EXTERNAL_DEVICES]

        ### state data
        self.auto_repeat_on = True
        self.function_on = False
        self.is_display_held = False
        self.display_mode = "SAMPLER"
        self.control_mode = 'PLAYER'
        self.bank_number = 0
        self.midi_status = 'disconnected'
        self.midi_port_index = 0
        self.update_screen = True
        self.confirm_action = None
        self.player_mode = 'now'

        self.feedback_active = False
        self.detour_active = False
        self.detour_mix_shaders = self.get_list_of_two_input_shaders()
        self.detour_settings = collections.OrderedDict([('current_detour', 0), ('is_playing', False), ('is_recording', False), ('record_loop', False), ('detour_size', False), ('detour_speed', 0), ('memory_full', False), ('mix_shader', self.detour_mix_shaders[0]), ('detour_position', 5), ('detour_start', 0), ('detour_end', 0), ('detour_mix', 0), ('is_delay', False)])

        self.detour_mix = 0.5  # as last set by the user. the one in detour_settings also follows the LFOs

        self.next_bankslot = '0-0'
        self.current_bankslot = '0-0'

        self.clip_resolutions = ClipResolutions()
        self.clip_converter = ClipConverter(self.PATHS_TO_BROWSER)

        ### state of slot editing on the sampler and shader bank pages, which is on while is_editing_slots()
        self.selected_slot = 0
        self.is_slot_held = False
        self.slot_to_replace = None  # (bank, slot) waiting for a clip from the browser
        self.selected_shader_slot = 0
        self.shader_slot_to_replace = None  # (layer, slot) waiting for a shader from the shader page

        self.shader_layer = 0

        ### persisted data (use default if doesnt exits):
        if not os.path.isfile(self.PATH_TO_CONJUR_DATA):
            self.try_remove_file(self.PATH_TO_DATA_OBJECTS + self.SETTINGS_JSON)  # keep the, in sync
            with open(self.PATH_TO_DEFAULT_CONJUR_DATA, 'rb') as default_file:
                write_safely(self.PATH_TO_CONJUR_DATA, default_file.read())

        self.bank_data = [self.create_empty_bank()]
        if os.path.isfile(self.PATH_TO_DATA_OBJECTS + self.BANK_DATA_JSON):
            self.bank_data = self._read_json(self.BANK_DATA_JSON)

        self.enabled_plugins = {}
        if os.path.isfile(self.PATH_TO_DATA_OBJECTS + self.ENABLED_PLUGINS_JSON):
            self.enabled_plugins = self._read_json(self.ENABLED_PLUGINS_JSON)

        self.shader_bank_data = [self.create_empty_shader_bank() for i in range(3)]
        if os.path.isfile(self.PATH_TO_DATA_OBJECTS + self.SHADER_BANK_DATA_JSON):
            self.shader_bank_data = self._read_json(self.SHADER_BANK_DATA_JSON)
        self.settings = self._read_json(self.DEFAULT_SETTINGS_JSON)
        self.default_settings = self.settings.copy()

        if os.path.isfile(self.PATH_TO_DATA_OBJECTS + self.SETTINGS_JSON):
            self.settings = self._read_json(self.SETTINGS_JSON)
            self.settings['user_input'].setdefault('REMOTE_SERVER',
                                                   self.default_settings['user_input']['REMOTE_SERVER'])['value'] = 'disabled'  # remote server off at boot
            self._drop_removed_backends()
            self._confirm_before_reboot()
            self.settings['system'].setdefault('CONVERT_ALL', self.default_settings['system']['CONVERT_ALL'])
            self.settings['sampler'].setdefault('LOAD_NEXT_FROM', self.default_settings['sampler']['LOAD_NEXT_FROM'])
            self.settings.setdefault('display', self.default_settings['display'])

        self.key_mappings = self._read_json(self.KEYPAD_MAPPING_JSON)
        self.osc_mappings = self._read_json(self.OSC_MAPPING_JSON)
        self.midi_mappings = self._read_json(self.MIDI_MAPPING_JSON)
        self.analog_mappings = self._read_json(self.ANALOG_MAPPING_JSON)

        # TODO: move this to a triggerable command/menu item that will spit out files in a place viewable in browser by the 'remote' system
        # TODO eventually: have config configurable via remote browser
        from utils import docs
        docs.generate_mappings_doc("MIDI mappings", self.midi_mappings)
        docs.generate_mappings_doc("OSC mappings", self.osc_mappings, column_one_header="OSC address")
        docs.generate_mappings_doc("Analog mappings", self.analog_mappings, column_one_header="Analogue input")
        docs.generate_mappings_doc("Key mappings", self.key_mappings, column_one_header="Key mappings")
        # quit()

    def initialise_plugins(self):
        # initialise plugin manager
        self.plugins = plugin_collection.PluginCollection("plugins", self.message_handler, self)
        self.compare_plugins_list()

    def get_enabled_plugin_class_names(self):
        return [k for k, v in self.enabled_plugins.items() if v is True]

    def disable_plugin(self, plugin_class_name):
        del self.enabled_plugins[plugin_class_name]

    def compare_plugins_list(self):
        current_plugins = [type(plugin).__name__ for plugin in self.plugins.get_plugins(include_disabled=True)]
        plugins_to_add = set(current_plugins) - set(self.enabled_plugins.keys())
        plugins_to_remove = set(self.enabled_plugins) - set(current_plugins)
        for k in plugins_to_remove:
            self.enabled_plugins.pop(k, None)
        for k in plugins_to_add:
            self.enabled_plugins[k] = False
        # switch off all plugins if disabled ...
        if self.settings['system']['USE_PLUGINS']['value'] == 'disabled':
            self.enabled_plugins = {x: False for x in self.enabled_plugins}

    def update_enabled_plugins(self, key, value):
        self.enabled_plugins[key] = value
        self._update_json(self.ENABLED_PLUGINS_JSON, self.enabled_plugins)

    def load_midi_mapping_for_device(self, device_name):
        # check if custom config file exists on disk for this device name
        custom_file = self.MIDI_MAPPING_JSON.replace(".json", "_%s.json" % device_name)
        if os.path.isfile(self.PATH_TO_DATA_OBJECTS + custom_file):
            self.midi_mappings = self._read_json(custom_file)
            self.message_handler.set_message('INFO', "Loaded %s for %s" % (custom_file, device_name))
            print("loaded custom midi mapping for %s" % custom_file)
        else:
            print("loading default midi mapping for %s" % (device_name))
            self.midi_mappings = self._read_json(self.MIDI_MAPPING_JSON)
        return self.midi_mappings

    def get_ip_address(self):
        ip_list = subprocess.check_output(['hostname', '-I']).decode('utf-8').split()
        if len(ip_list) > 0:
            return ip_list[0]
        else:
            return 'none'

    def get_ip_for_osc_client(self):
        if self.settings['user_input']['REMOTE_SERVER']['value'] == 'enabled':
            return '127.0.0.1'
        else:
            return self.get_ip_address()

    @staticmethod
    def create_empty_bank():
        empty_slot = dict(name='', location='', length=-1, start=-1, end=-1, rate=1)
        return [empty_slot for i in range(10)]

    @staticmethod
    def create_empty_shader_bank():
        empty_slot = dict(name='', path='', param_number=4, shad_type='-')
        return [empty_slot for i in range(10)]

    def _read_json(self, file_name):
        with open(self.PATH_TO_DATA_OBJECTS + file_name) as data_file:
            data = json.load(data_file)
        return data

    def _update_json(self, file_name, data):
        write_json_safely('{}{}'.format(self.PATH_TO_DATA_OBJECTS, file_name), data)

    def _read_plugin_json(self, file_name):
        for path in self.PATHS_TO_PLUGIN_DATA:
            print("loading plugin data %s" % path)
            try:
                with open("%s/%s" % (path, file_name)) as data_file:
                    data = json.load(data_file)
                    return data
            except:
                pass
        print("no plugin data loaded for %s" % file_name)

    def _update_plugin_json(self, file_name, data):
        # with open("%s/%s" % (self.PATHS_TO_PLUGIN_DATA[0], file_name), "w+") as data_file:
        #    json.dump(data, data_file, indent=4, sort_keys=True)
        writer = AsyncWrite("%s/%s" % (self.PATHS_TO_PLUGIN_DATA[0], file_name), data, mode='json')
        writer.start()

    def update_conjur_dev_mode(self, value):
        print(value)
        tree = ET.parse(self.PATH_TO_CONJUR_DATA)
        tag = tree.find("isDevMode")
        tag.text = str(int(value == 'dev'))
        write_safely(self.PATH_TO_CONJUR_DATA, ET.tostring(tree.getroot()))

    def update_conjur_player_type(self, value):
        tree = ET.parse(self.PATH_TO_CONJUR_DATA)
        tag = tree.find("playerType")
        tag.text = str(value)
        write_safely(self.PATH_TO_CONJUR_DATA, ET.tostring(tree.getroot()))

    def update_conjur_delay_mode(self, value):
        tree = ET.parse(self.PATH_TO_CONJUR_DATA)
        tag = tree.find("delayMode")
        tag.text = str(int(value))
        write_safely(self.PATH_TO_CONJUR_DATA, ET.tostring(tree.getroot()))

    def get_setting_and_folder_from_name(self, setting_name):
        for folder_key, folder_item in self.settings.items():
            for setting_key, setting_item in folder_item.items():
                if setting_key == setting_name:
                    return folder_key, setting_key, setting_item

    ##### setting and adding to sample mapping ######

    def create_new_slot_mapping_in_first_open(self, file_name, location=None):
        ######## used for mapping current video to next available slot ########
        for index, slot in enumerate(self.bank_data[self.bank_number]):
            if (not slot['name']):
                self.create_new_slot_mapping(index, file_name, location)
                return True
        return False

    def create_new_slot_mapping(self, slot_number, file_name, location=None):
        ######## used for mapping current video to a specific slot ########
        has_location = location is not None
        if not has_location:
            has_location, location = self._get_path_for_file(file_name)
        print('file_name:{},has_location:{}, location:{}'.format(file_name, has_location, location))
        length = self._get_length_for_file(location)
        if length:
            new_slot = dict(name=file_name, location=location, length=length, start=-1, end=-1, rate=1)
            self._update_a_slots_data(slot_number, new_slot)
            return True
        return False

    def swap_slots(self, slot_a, slot_b):
        ######## swaps two slots of the current bank, returns the changed bankslot numbers ########
        bank = self.bank_data[self.bank_number]
        bank[slot_a], bank[slot_b] = bank[slot_b], bank[slot_a]
        self._update_json(self.BANK_DATA_JSON, self.bank_data)

        number_a = '{}-{}'.format(self.bank_number, slot_a)
        number_b = '{}-{}'.format(self.bank_number, slot_b)
        changes = {number_a: number_b, number_b: number_a}
        self.next_bankslot = changes.get(self.next_bankslot, self.next_bankslot)
        self.current_bankslot = changes.get(self.current_bankslot, self.current_bankslot)
        return changes

    def is_clip_in_a_slot(self, location):
        return any(slot['location'] == location for bank in self.bank_data for slot in bank)

    def replace_clip_in_slots(self, location, new_location, new_length):
        ######## points every slot with this clip at another copy of it, and keeps the trim and speed ########
        for bank in self.bank_data:
            for slot in bank:
                if slot['location'] == location:
                    slot.update(name=os.path.basename(new_location), location=new_location, length=new_length,
                                end=min(slot['end'], new_length))
        self._update_json(self.BANK_DATA_JSON, self.bank_data)

    def clear_slot(self, slot_number):
        ######## empties one slot, and points whatever was due to load it at the next loaded slot ########
        self._update_a_slots_data(slot_number, self.create_empty_bank()[0])

        loaded_slots = self._get_slots_to_load_from()
        if loaded_slots:
            cleared = '{}-{}'.format(self.bank_number, slot_number)
            replacement = '{}-{}'.format(*self.get_next_loaded_slot((self.bank_number, slot_number), loaded_slots))
            if self.next_bankslot == cleared:
                self.next_bankslot = replacement
            if self.current_bankslot == cleared:
                self.current_bankslot = replacement

    def clear_all_slots(self):
        self.is_slot_held = False
        self.bank_data[self.bank_number] = self.create_empty_bank()
        self._update_json(self.BANK_DATA_JSON, self.bank_data)

    def update_bank_number_by_amount(self, amount):
        self.is_slot_held = False
        empty_bank = self.create_empty_bank()
        if (self.bank_data[-1] != empty_bank):
            self.bank_data.append(empty_bank)
        elif (len(self.bank_data) > 1):
            if self.bank_data[-2] == empty_bank:
                self.bank_data.pop()
        self._update_json(self.BANK_DATA_JSON, self.bank_data)
        self.bank_number = (self.bank_number + amount) % (len(self.bank_data))

    def update_next_slot_number(self, new_value, is_current=False, bank_number=None):
        ######## bank_number: the one on the screen, unless another is given ########
        bank_number = self.bank_number if bank_number is None else bank_number
        if not self._is_slot_number(new_value):
            return False
        elif self.bank_data[bank_number][new_value]['location'] == '':
            self.message_handler.set_message('INFO', 'the slot you pressed is empty')
            return False
        elif self.is_this_path_broken(self.bank_data[bank_number][new_value]['location']):
            self.message_handler.set_message('INFO', 'no device found for this slot')
            return False
        elif is_current:
            self.current_bankslot = '{}-{}'.format(bank_number, new_value)
            return True
        else:
            self.next_bankslot = '{}-{}'.format(bank_number, new_value)
            return True

    ######## setting and adding to shader mapping

    def create_new_shader_mapping_in_first_open(self, file_name, path):
        ######## used for mapping current shader to next available slot ########
        for index, slot in enumerate(self.shader_bank_data[self.shader_layer]):
            if (not slot['name']):
                self.create_new_shader_mapping(index, file_name, path)
                return True
        return False

    def create_new_shader_mapping(self, slot_number, file_name, path):
        ######## used for mapping current shader to a specific slot ########
        new_slot = dict(name=file_name, path=path, shad_type='-', param_number=4)
        self._update_a_shader_slots_data(slot_number, new_slot)

    def is_editing_slots(self):
        return self.control_mode in (self.EDIT_CLIPS, self.EDIT_SHADERS)

    def swap_shader_slots(self, slot_a, slot_b):
        ######## swaps two slots of the shader bank of the current layer ########
        bank = self.shader_bank_data[self.shader_layer]
        bank[slot_a], bank[slot_b] = bank[slot_b], bank[slot_a]
        self._update_json(self.SHADER_BANK_DATA_JSON, self.shader_bank_data)

    def update_shader_slot(self, slot_number, **values):
        ######## changes some values of a slot in the shader bank of the current layer ########
        self._update_a_shader_slots_data(slot_number, dict(self.shader_bank_data[self.shader_layer][slot_number], **values))

    def clear_shader_slot(self, slot_number):
        self._update_a_shader_slots_data(slot_number, self.create_empty_shader_bank()[0])

    def clear_all_shader_slots(self):
        self.is_slot_held = False
        self.shader_bank_data[self.shader_layer] = self.create_empty_shader_bank()
        self._update_json(self.SHADER_BANK_DATA_JSON, self.shader_bank_data)

    def update_shader_layer_by_amount(self, amount):
        self.is_slot_held = False
        self.shader_layer = (self.shader_layer + amount) % len(self.shader_bank_data)

    def update_setting_value(self, setting_folder, setting_name, setting_value):
        self.settings[setting_folder][setting_name]['value'] = setting_value
        self.save_settings()
        return self.settings[setting_folder][setting_name]

    def save_settings(self):
        self._update_json(self.SETTINGS_JSON, self.settings)

    def _drop_removed_backends(self):
        ######## saved settings keep their own list of options, so it can still have ones that are gone ########
        default = self.default_settings['video']['VIDEOPLAYER_BACKEND']
        saved = self.settings['video'].setdefault('VIDEOPLAYER_BACKEND', default)
        saved['options'] = default['options']
        if saved['value'] not in saved['options']:
            saved['value'] = default['value']

    def _confirm_before_reboot(self):
        ######## saved settings keep their own actions, so an old one would still reboot without asking ########
        saved = self.settings['system'].get('REBOOT_PI')
        if saved:
            saved['action'] = self.default_settings['system']['REBOOT_PI']['action']

    @classmethod
    def split_bankslot_number(cls, bankslot_number):
        split = bankslot_number.split('-')
        is_bank_num_int, converted_bank_number = cls.try_convert_string_to_int(split[0])
        is_slot_num_int, converted_slot_number = cls.try_convert_string_to_int(split[1])
        return converted_bank_number, converted_slot_number

    @staticmethod
    def try_convert_string_to_int(string_input):
        try:
            return True, int(string_input)
        except ValueError:
            return False, '*'

    def get_next_context(self, is_current=False):
        ######## loads the slot details, uses settings to modify them and then set next slot number ########
        if is_current:
            bankslot_number = self.current_bankslot
        else:
            bankslot_number = self.next_bankslot
        bank_num, slot_num = self.split_bankslot_number(bankslot_number)

        next_slot_details = self.bank_data[bank_num][slot_num]
        start_value = next_slot_details['start']
        end_value = next_slot_details['end']
        length = next_slot_details['length']

        start_value, end_value = self._overwrite_values_with_sampler_settings(start_value, end_value, length)

        context = dict(location=next_slot_details['location'], name=next_slot_details['name'],
                       length=next_slot_details['length'], rate=next_slot_details['rate'], start=start_value, end=end_value,
                       bankslot_number=bankslot_number)

        self._update_next_bankslot_value(bank_num, slot_num, is_current)
        return context

    def _overwrite_values_with_sampler_settings(self, start, end, length):
        use_rand_start = self.settings['sampler']['RAND_START_MODE']['value'] == 'on'
        use_fixed_length = self.settings['sampler']['FIXED_LENGTH_MODE']['value'] == 'on'
        fixed_length_value = self.settings['sampler']['FIXED_LENGTH']['value']
        fixed_length_multiply = self.settings['sampler']['FIXED_LENGTH_MULTIPLY']['value']
        total_fixed_length = fixed_length_value * fixed_length_multiply
        if start == -1:
            start = 0
        if end == -1:
            end = length
        new_end = end
        new_start = start

        if use_fixed_length and use_rand_start:
            max_increase = int(max(end - start - max(total_fixed_length, 4), 0))
            random_increase = randint(0, max_increase)
            new_start = start + random_increase
            new_end = min(new_start + total_fixed_length, end)
        elif use_fixed_length and not use_rand_start:
            new_end = min(new_start + total_fixed_length, end)
        elif not use_fixed_length and use_rand_start:
            max_increase = int(max(end - start - 4, 0))
            random_increase = randint(0, max_increase)
            new_start = start + random_increase

        return new_start, new_end

    def _update_next_bankslot_value(self, bank_num, slot_num, is_current=False):
        next_setting = self.settings['sampler']['LOAD_NEXT']['value']
        loaded_slots = self._get_slots_to_load_from()
        if loaded_slots:
            # all banks: go on from the clip that was loaded, whichever bank is on the screen
            this_slot = (bank_num if self._is_loading_from_all_banks() else self.bank_number, slot_num)
            if next_setting == 'random':
                next_slot = loaded_slots[randint(0, len(loaded_slots) - 1)]
            elif next_setting == 'consecutive':
                next_slot = self.get_next_loaded_slot(this_slot, loaded_slots)
            else:
                next_slot = this_slot

            if is_current:
                self.current_bankslot = '{}-{}'.format(*next_slot)
            else:
                self.next_bankslot = '{}-{}'.format(*next_slot)

    def _is_loading_from_all_banks(self):
        return self.settings['sampler']['LOAD_NEXT_FROM']['value'] == 'all banks'

    def _get_slots_to_load_from(self):
        ######## the loaded slots the next clip can come from, as (bank, slot) in playing order ########
        banks = range(len(self.bank_data)) if self._is_loading_from_all_banks() else [self.bank_number]
        return [(bank, slot) for bank in banks for slot in self._get_list_of_loaded_slots(bank)]

    def _get_list_of_loaded_slots_in_current_bank(self):
        return self._get_list_of_loaded_slots(self.bank_number)

    def _get_list_of_loaded_slots(self, bank_number):
        list_of_loaded_slots = []
        for index, slot in enumerate(self.bank_data[bank_number]):
            if slot['location'] != '' and not self.is_this_path_broken(slot['location']):
                list_of_loaded_slots.append(index)
        return list_of_loaded_slots

    @staticmethod
    def get_next_loaded_slot(current_slot, loaded_slots):
        later_slots = [slot for slot in loaded_slots if slot > current_slot]
        return min(later_slots) if later_slots else min(loaded_slots)

    def _is_slot_number(self, slot_number):
        ######## the playing clip has no slot ('*') once its slot was replaced or cleared ########
        if slot_number == '*':
            self.message_handler.set_message('INFO', 'this clip is not in a slot')
            return False
        return True

    def update_slot_start_to_this_time(self, bank_number, slot_number, position):
        if not self._is_slot_number(slot_number):
            return
        self.bank_data[bank_number][slot_number]['start'] = position
        self._update_json(self.BANK_DATA_JSON, self.bank_data)

    def update_slot_end_to_this_time(self, bank_number, slot_number, position):
        if not self._is_slot_number(slot_number):
            return
        self.bank_data[bank_number][slot_number]['end'] = position
        self._update_json(self.BANK_DATA_JSON, self.bank_data)

    def update_slot_rate_to_this(self, bank_number, slot_number, rate):
        if not self._is_slot_number(slot_number):
            return
        self.bank_data[bank_number][slot_number]['rate'] = rate
        self._update_json(self.BANK_DATA_JSON, self.bank_data)

    def open_omxplayer_for_reset(self):
        self._get_length_for_file('/ss', no_message=True)

    def _get_length_for_file(self, path, no_message=False):
        try:
            temp_player = OMXPlayer(path, args=['--alpha', '0'], dbus_name='t.t')
            duration = temp_player.duration()
            temp_player.quit()
            return duration
        except Exception as e:
            print(e)
            if not no_message:
                self.message_handler.set_message('INFO', 'cannot load video')
            return None

    def _get_path_for_file(self, file_name):
        ######## returns full path for a given file name ########
        for path in self.PATHS_TO_BROWSER + self.PATHS_TO_SHADERS:
            for root, dirs, files in os.walk(path):
                if file_name in files:
                    return True, '{}/{}'.format(root, file_name)
        return False, ''

    def is_this_path_broken(self, path):
        external_devices = os.listdir(self.PATH_TO_EXTERNAL_DEVICES)
        has_device_in_path = self.PATH_TO_EXTERNAL_DEVICES in path
        has_existing_device_in_path = any([(x in path) for x in external_devices])

        if has_device_in_path and not has_existing_device_in_path:
            return True
        else:
            return False

    def get_background_colour(self):
        colour_name = self.settings['video']['BACKGROUND_COLOUR']['value']
        colour_argb = (255, 0, 0, 0)
        if colour_name == "black":
            colour_argb = (255, 0, 0, 0)
        elif colour_name == "white":
            colour_argb = (255, 255, 255, 255)
        elif colour_name == "green":
            colour_argb = (255, 0, 255, 0)
        elif colour_name == "blue":
            colour_argb = (255, 0, 0, 255)
        elif colour_name == "pink":
            colour_argb = (255, 255, 0, 255)
        elif colour_name == "none":
            colour_argb = (0, 0, 0, 0)
        colour_hex = '%02x%02x%02x%02x' % colour_argb
        return colour_hex

    def get_display_modes_list(self, with_nav_mode=False):
        display_modes = [["SAMPLER", 'PLAYER'], ["BROWSER", 'NAV_BROWSER'], ["SETTINGS", 'NAV_SETTINGS']]
        if self.settings['video']['VIDEOPLAYER_BACKEND']['value'] != 'omxplayer' and self.settings['shader']['USE_SHADER']['value'] == 'enabled':
            display_modes.append(["SHADERS", 'NAV_SHADERS'])
            if self.settings['shader']['USE_SHADER_BANK']['value'] == 'enabled' and ["SHADERS", 'NAV_SHADERS'] in display_modes:
                display_modes.append(["SHDR_BNK", 'PLAY_SHADER'])
            if self.settings['shader']['USE_SHADER_MOD']['value'] == 'enabled' and ["SHADERS", 'NAV_SHADERS'] in display_modes:
                display_modes.append(["SHDR_MOD", ["NAV_MOD", "PLAY_SHADER"]])  ## allow override, but fall back to PLAY_SHADER controls
            if self.settings['detour']['TRY_DEMO']['value'] == 'enabled':
                display_modes.append(["FRAMES", 'NAV_DETOUR'])
            if self.settings['system'].setdefault('USE_PLUGINS',
                                                  self.default_settings.setdefault('USE_PLUGINS', {'value': 'enabled'})).get('value') == 'enabled':
                display_modes.append(["PLUGINS", 'NAV_PLUGINS'])

        if hasattr(self, 'plugins') and self.plugins is not None:
            from data_centre.plugin_collection import DisplayPlugin
            for plugin in self.plugins.get_plugins(DisplayPlugin):
                display_modes.append(plugin.get_display_modes())

        if not with_nav_mode:
            return [mode[0] for mode in display_modes]
        return display_modes

    def get_recording_folder(self):
        ######## a read only card can't hold recordings, so they go on the usb drive then ########
        if not card.is_locked():
            return self.PATH_TO_RECORDINGS
        for name in sorted(os.listdir(self.PATH_TO_EXTERNAL_DEVICES)):
            drive = os.path.join(self.PATH_TO_EXTERNAL_DEVICES, name)
            if os.path.ismount(drive):
                return drive + '/'
        self.message_handler.set_message('INFO', 'insert a usb drive to record')
        return None

    @staticmethod
    def _get_mb_free_diskspace(path):
        st = os.statvfs(path)
        return st.f_bavail * st.f_frsize / 1024 / 1024

    def _update_a_slots_data(self, slot_number, slot_info):
        ######## overwrite a given slots info with new data ########
        self.bank_data[self.bank_number][slot_number] = slot_info
        self._update_json(self.BANK_DATA_JSON, self.bank_data)

    def _update_a_shader_slots_data(self, slot_number, slot_info):
        ######## overwrite a given slots info with new data ########
        self.shader_bank_data[self.shader_layer][slot_number] = slot_info
        self._update_json(self.SHADER_BANK_DATA_JSON, self.shader_bank_data)

    @staticmethod
    def make_empty_if_none(input):
        if input is None:
            return ''
        else:
            return input

    @staticmethod
    def get_list_of_two_input_shaders():
        if os.path.exists('/home/pi/r_e_c_u_r/Shaders/2-input'):
            (_, _, filenames) = next(os.walk('/home/pi/r_e_c_u_r/Shaders/2-input'))
            return filenames
        # elif os.path.exists('/home/pi/r_e_c_u_r/Shaders/2-input'):
        # (_, _, filenames) = next(os.walk('/home/pi/r_e_c_u_r/Shaders/2-input'))
        # return filenames
        else:
            return []

    @staticmethod
    def try_remove_file(path):
        if os.path.exists(path):
            os.remove(path)
            card.keep(path)

import time

import numpy as np

from data_centre.plugin_collection import ActionsPlugin, DisplayPlugin, SequencePlugin
from user_input.audio_input import AudioInput


class SoundReactPlugin(ActionsPlugin, SequencePlugin, DisplayPlugin):
    """Moves shader params with the loudness of the bass, mids and highs, or of everything ('energy').

    Each source feeds one or more of the four modulation slots that the LFOs also use. Which params a slot
    moves is kept in shaders.modulation_level. Silence leaves a param where its knob is, sound pushes it up.
    """
    PRESET_FILE_NAME = "SoundReactPlugin/config.json"

    SOURCES = ['low', 'mid', 'high', 'energy']
    LABELS = {'low': 'bass', 'mid': 'mids', 'high': 'highs', 'energy': 'all'}
    BANDS = {'low': (40, 250), 'mid': (250, 2500), 'high': (2500, 12000), 'energy': (40, 12000)}  # Hz
    # slot A is left free, as it belongs to the first LFO
    DEFAULT_SLOTS = {'low': 1, 'mid': 2, 'high': 3, 'energy': 0}
    DEFAULT_LEVELS = {'low': [0.0, 1.0, 0.0, 0.0], 'mid': [0.0, 0.0, 1.0, 0.0], 'high': [0.0, 0.0, 0.0, 1.0],
                      'energy': [0.0, 0.0, 0.0, 0.0]}
    # gain 0.5 leaves the signal as it is, 1 doubles it. sound below the threshold is ignored
    DEFAULT_CONFIG = {'gain': 0.5, 'threshold': 0.3}

    TARGETS = [None] + [(layer, param) for layer in range(3) for param in range(4)]
    DEPTH = 1.0  # the loudest sound moves a param from 0 to 1

    # the loudest recent sound counts as full, so a quiet mic or a loud room needs no adjusting
    PEAK_HALF_LIFE = 5.0  # s
    # never treat less than this as full, or the noise of a silent room would move things. it is mostly rumble, so bass
    # needs the most. measured with a usb mic (C-Media) at half volume
    MIN_PEAKS = {'low': 0.035, 'mid': 0.004, 'high': 0.0015, 'energy': 0.035}
    RELEASE = 0.3  # s to fall from full to nothing: rises are instant, so that beats are sharp

    STEP = 0.125

    frequency = 33  # ms between updates: about one per video frame
    stop_flag = False
    pause_flag = False

    # TODO: make triggers: on a beat, go to the next preset, next shader, next video..

    def __init__(self, plugin_collection):
        super().__init__(plugin_collection)
        presets = self.pc.read_json(self.PRESET_FILE_NAME) or {}
        # files from before there were bands only have 'energy': its slots must not get a second source
        defaults = {} if presets.get('levels') else self.DEFAULT_LEVELS
        self.levels = {source: list(presets.get('levels', {}).get(source) or defaults.get(source, [0.0] * 4))
                       for source in self.SOURCES}
        self.config = {source: dict(self.DEFAULT_CONFIG, **presets.get('config', {}).get(source, {}))
                       for source in self.SOURCES}
        self.active = presets.get('active', False)
        self.selected_source = self.SOURCES[0]
        self.audio = AudioInput()
        self.values = {source: 0.0 for source in self.SOURCES}
        self.peaks = dict(self.MIN_PEAKS)
        self.sent = {}  # the last value of each slot that sound is moving
        self.last_time = None

        if not self.disabled:
            self.pc.shaders.root.after(1000, self.start_plugin)

    def start_plugin(self):
        super().start_plugin()
        self.audio.open()
        self.pc.shaders.root.after(0, self.run_automation)

    def stop_plugin(self):
        super().stop_plugin()
        self.release_slots()
        self.audio.close()
        self.save_presets()

    def save_presets(self):
        self.pc.update_json(self.PRESET_FILE_NAME, {'config': self.config, 'levels': self.levels, 'active': self.active})

    # DisplayPlugin methods
    def get_display_modes(self):
        return ['SOUNDMOD', 'NAV_SND']

    def show_plugin(self, display, display_mode):
        from tkinter import END
        display.display_text.insert(END, '{} \n'.format(display.body_title))
        # the page has room for 12 lines of 47
        display.display_text.insert(END, "sound is {:<11} mic: {}\n".format(
                "ACTIVE" if self.active else "not active", self.get_mic_status()))
        display.display_text.insert(END, "<> band   [] swing   \u25a0 start/stop\n")
        for source in self.SOURCES:
            slot = self.get_slot(source)
            level, config = self.levels[source][slot], self.config[source]
            display.display_text.insert(END, "{}{:<5} {:<20} {}\n".format(
                    "*" if source == self.selected_source else " ", self.LABELS[source], self.get_target_label(slot),
                    "LFO %s moves it too" % slot if level > 0.0 and self.is_used_by_lfo(slot) else ""))
            display.display_text.insert(END, "   swing {:>3.0f}%{} gain {:>3.0f}%{} now {:>3.0f}%{}\n".format(
                    level * 100, display.get_bar(level), config['gain'] * 200, display.get_bar(config['gain']),
                    self.values[source] * 100, display.get_bar(self.values[source])))
        display.display_text.insert(END, "FN+ <> gain   [] what it moves\n")

    def get_mic_status(self):
        if self.audio.is_listening:
            return "on"
        return "looking" if self.audio.is_opening else "NONE"

    def is_used_by_lfo(self, slot):
        lfos = self.pc.get_plugin_for_class_name('LFOModulationPlugin')
        return lfos is not None and lfos.active and lfos.level[slot] > 0.0

    # SequencePlugin methods
    def run_sequence(self, position):
        # position is irrelevant for this plugin, we just want to run continuously
        now = time.time()
        elapsed = max(0.0, now - (self.last_time or now))  # the pi sets its clock some time after starting, maybe backwards
        self.last_time = now
        if not self.active or self.disabled:
            return
        samples = self.audio.read()
        loudness = self.get_loudness(samples, self.audio.rate) if samples is not None else {}
        for source in self.SOURCES:
            self.update_value(source, loudness.get(source, 0.0), elapsed)
        self.send_slots()

    def get_loudness(self, samples, rate):
        ######## how loud each source is, where 1 is as loud as the input can go ########
        window = np.hanning(len(samples))
        power = np.abs(np.fft.rfft(samples * window)) ** 2
        scale = 2.0 / (len(samples) * np.sum(window ** 2))
        hz_per_bin = float(rate) / len(samples)
        loudness = {}
        for source, (lowest, highest) in self.BANDS.items():
            band = power[int(round(lowest / hz_per_bin)):int(round(highest / hz_per_bin))]
            loudness[source] = float(np.sqrt(np.sum(band) * scale))
        return loudness

    def update_value(self, source, loudness, elapsed):
        self.peaks[source] = max(loudness, self.peaks[source] * 0.5 ** (elapsed / self.PEAK_HALF_LIFE),
                                 self.MIN_PEAKS[source])
        threshold = min(self.config[source]['threshold'], 0.95)
        value = (loudness / self.peaks[source] * self.config[source]['gain'] * 2 - threshold) / (1 - threshold)
        self.values[source] = max(0.0, min(1.0, value), self.values[source] - elapsed / self.RELEASE)

    def send_slots(self):
        for slot in range(4):
            used_by = [source for source in self.SOURCES if self.levels[source][slot] > 0.0]
            if not used_by:
                self.release_slot(slot)
                continue
            value = max(self.values[source] * self.levels[source][slot] for source in used_by)
            if value != self.sent.get(slot):
                self.sent[slot] = value
                # shaders take 0.5 as 'leave it where the knob is'
                self.pc.shaders.modulate_param_to_amount(slot, 0.5 + value / 2)

    def release_slot(self, slot):
        if self.sent.pop(slot, None) is not None:
            self.pc.shaders.modulate_param_to_amount(slot, 0.5)

    def release_slots(self):
        for slot in range(4):
            self.release_slot(slot)
        self.values = {source: 0.0 for source in self.SOURCES}

    # ActionsPlugin methods
    @property
    def parserlist(self):
        # a source name can also be 'selected', for the one picked on the page
        return [
            (r"^toggle_sound_react_active$", self.toggle_active),
            (r"^sound_set_config_([a-z]*)_([a-z]*)$", self.set_config),
            (r"^sound_set_modulation_([a-z]*)_slot_([0-3])_level$", self.set_modulation_source_slot_level),
            (r"^select_next_sound_source$", self.select_next_source),
            (r"^select_previous_sound_source$", self.select_previous_source),
            (r"^increase_sound_level$", self.increase_level),
            (r"^decrease_sound_level$", self.decrease_level),
            (r"^increase_sound_gain$", self.increase_gain),
            (r"^decrease_sound_gain$", self.decrease_gain),
            (r"^select_next_sound_target$", self.select_next_target),
            (r"^select_previous_sound_target$", self.select_previous_target),
        ]

    def get_source(self, name):
        return self.selected_source if name == 'selected' else name

    def set_modulation_source_slot_level(self, sourcename, slot, level):
        self.levels[self.get_source(sourcename)][slot] = max(0.0, min(1.0, level))

    def set_config(self, sourcename, setting, value):
        self.config[self.get_source(sourcename)][setting] = max(0.0, min(1.0, value))

    def toggle_active(self):
        self.active = not self.active
        if self.active:
            if not self.audio.is_listening:
                self.audio.open()  # it may have been plugged in since
            self.ensure_something_moves()
        else:
            self.release_slots()
        self.save_presets()

    def ensure_something_moves(self):
        # without targets nothing would change, so start with the first params of the layer that is selected now
        if any(max(self.levels[source]) > 0.0 and self.pc.shaders.get_slot_targets(self.get_slot(source))
               for source in self.SOURCES):
            return
        layer = self.pc.data.shader_layer
        for param, source in enumerate(['low', 'mid', 'high']):
            if max(self.levels[source]) > 0.0:
                self.pc.shaders.set_slot_target(self.get_slot(source), (layer, param), self.DEPTH)
        self.pc.data.save_settings()
        self.pc.message_handler.set_message('INFO', 'sound now moves layer %s' % layer)

    def get_slot(self, source):
        levels = self.levels[source]
        return levels.index(max(levels)) if max(levels) > 0.0 else self.DEFAULT_SLOTS[source]

    def get_target_label(self, slot):
        targets = self.pc.shaders.get_slot_targets(slot)
        if not targets:
            return "nothing"
        return "layer %s x%s" % targets[0] if len(targets) == 1 else "%s things" % len(targets)

    def move_source(self, amount):
        index = self.SOURCES.index(self.selected_source) + amount
        self.selected_source = self.SOURCES[index % len(self.SOURCES)]

    def select_next_source(self):
        self.move_source(1)

    def select_previous_source(self):
        self.move_source(-1)

    def step_level(self, step):
        slot = self.get_slot(self.selected_source)
        self.set_modulation_source_slot_level('selected', slot, self.levels[self.selected_source][slot] + step)

    def increase_level(self):
        self.step_level(self.STEP)

    def decrease_level(self):
        self.step_level(-self.STEP)

    def increase_gain(self):
        self.set_config('selected', 'gain', self.config[self.selected_source]['gain'] + self.STEP)

    def decrease_gain(self):
        self.set_config('selected', 'gain', self.config[self.selected_source]['gain'] - self.STEP)

    def move_target(self, amount):
        slot = self.get_slot(self.selected_source)
        targets = self.pc.shaders.get_slot_targets(slot)
        index = self.TARGETS.index(targets[0]) if targets else 0
        self.pc.shaders.set_slot_target(slot, self.TARGETS[(index + amount) % len(self.TARGETS)], self.DEPTH)
        self.pc.data.save_settings()
        self.save_presets()

    def select_next_target(self):
        self.move_target(1)

    def select_previous_target(self):
        self.move_target(-1)

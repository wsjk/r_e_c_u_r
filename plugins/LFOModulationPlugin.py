import math

from data_centre.plugin_collection import ActionsPlugin, AutomationSourcePlugin, DisplayPlugin, SequencePlugin


class LFOModulationPlugin(ActionsPlugin, SequencePlugin, DisplayPlugin, AutomationSourcePlugin):
    MAX_LFOS = 4

    PRESET_FILE_NAME = "LFOModulationPlugin/config.json"
    presets = {}

    # active = True (toggle_lfo_active) to enable sending of modulation
    active = False

    selected_lfo = 0

    # for keeping track of LFO levels
    level = [0.0] * MAX_LFOS
    speed = 0.5

    # each LFO drives the modulation slot of the same number. which shader params a slot moves, and how far,
    # is kept in shaders.modulation_level, so targets chosen here and levels set over MIDI/OSC are the same thing
    TARGETS = [None] + [(layer, param) for layer in range(3) for param in range(4)]

    frequency = 40  # ms between updates: the default of 100 is visibly steppy

    stop_flag = False
    pause_flag = False

    def __init__(self, plugin_collection):
        super().__init__(plugin_collection)

        # self.PRESET_FILE_NAME = "ShaderLoopRecordPlugin/frames.json"
        self.presets = self.load_presets()
        self.level = self.presets.get('levels', [0.0] * self.MAX_LFOS).copy()
        self.active = self.presets.get('active', False)
        self.set_lfo_speed_direct(self.presets.get('speed', self.speed))

        self.pc.shaders.root.after(1000, self.start_plugin)

    def start_plugin(self):
        super().start_plugin()
        self.last_delta = -1  # don't count the time spent disabled
        self.pc.shaders.root.after(0, self.run_automation)

    def stop_plugin(self):
        super().stop_plugin()
        self.save_presets()
        self.release_params()

    def load_presets(self):
        print("trying load presets? %s " % self.PRESET_FILE_NAME)
        return self.pc.read_json(self.PRESET_FILE_NAME) or {'levels': [0.0] * self.MAX_LFOS, 'active': self.active}

    def save_presets(self):
        # for cmd,struct in self.commands.items():
        #    self.presets.setdefault('modulation_levels',{})[cmd] = struct.get('modulation',[{},{},{},{}])
        self.pc.update_json(self.PRESET_FILE_NAME, {'levels': self.level.copy(), 'active': self.active, 'speed': self.speed})

    # DisplayPlugin methods
    def get_display_modes(self):
        return ['LFOMODU', 'NAV_LFO']

    def show_plugin(self, display, display_mode):
        from tkinter import END
        # super(DisplayPlugin).show_plugin(display, display_mode)
        display.display_text.insert(END, '{} \n'.format(display.body_title))
        display.display_text.insert(END, "LFOModulation is ")

        display.display_text.insert(END, "ACTIVE" if self.active else "not active")

        display.display_text.insert(END, "\tSpeed: {:4.1f}% {}\n\n".format(self.speed * 100, display.get_speed_indicator(self.speed / 2.0, convert=False)))

        for lfo, value in enumerate(self.level):
            display.display_text.insert(END, "*" if self.selected_lfo == lfo else " ")
            display.display_text.insert(END, "lfo {} level: {:4.2f}% {}\t".format(lfo, value * 100, display.get_bar(value)))
            display.display_text.insert(END, "{}\t{}\n".format(self.last_lfo_status[lfo], display.get_bar(self.last_lfo_value[lfo])))
            display.display_text.insert(END, "\tmoves %s\t%s\n" % (self.get_target_label(lfo), self.formula[lfo]))

        display.display_text.insert(END, "<> lfo  [] level  FN+<> speed  FN+[] target\n")

    # AutomationSourcePlugin methods
    # methods/vars for AutomationSourcePlugin
    # a lot of the nitty-gritty handled in parent class, these are for interfacing to the plugin
    def get_frame_data(self):
        diff = {'levels': self.level.copy(), 'speed': self.speed, 'active': self.active}
        # self.last_record = {}
        # print(">>> reporting frame data for rec\n\t%s" % diff)
        return diff

    def recall_frame_data(self, data):
        if data is None:
            return
        # print(">>>>recall from data:\n\t%s\n" %data)
        if data.get('levels') is not None:
            for slot, level in enumerate(data.get('levels')):
                self.set_lfo_modulation_level(slot, level)
        if data.get('active') is not None:
            self.set_active(data.get('active'))
        if data.get('speed') is not None:
            self.set_lfo_speed_direct(data.get('speed'))

    def get_frame_summary(self, data):
        line = ""
        if data.get('levels') is not None:
            line += "LFO levels ["
            for i in range(4):
                line += self.pc.display.get_bar(data['levels'][i])
            line += "] "
        if data.get('active') is not None:
            line += "active " if data.get('active') else 'inactive '
        if data.get('speed') is not None:
            line += self.pc.display.get_speed_indicator(data.get('speed'))
        # print ("returning %s from %s" %(line, data))
        return line

    # ActionsPlugin methods
    @property
    def parserlist(self):
        return [
            (r"^set_lfo_modulation_([0-3])_level$", self.set_lfo_modulation_level),
            (r"^toggle_lfo_active$", self.toggle_lfo_active),
            (r"^set_lfo_speed", self.set_lfo_speed),
            (r"^select_lfo$", self.select_lfo),
            (r"^select_previous_lfo$", self.select_previous_lfo),
            (r"^select_next_lfo$", self.select_next_lfo),
            (r"^increase_lfo_([0-3])_level$", self.increase_lfo_level),
            (r"^decrease_lfo_([0-3])_level$", self.decrease_lfo_level),
            (r"^increase_selected_lfo_level$", self.increase_selected_lfo_level),
            (r"^decrease_selected_lfo_level$", self.decrease_selected_lfo_level),
            (r"^increase_lfo_speed", self.increase_lfo_speed),
            (r"^decrease_lfo_speed", self.decrease_lfo_speed),
            (r"^select_next_lfo_target$", self.select_next_lfo_target),
            (r"^select_previous_lfo_target$", self.select_previous_lfo_target),
            # TODO: changing formulas and LFO modes
        ]

    def set_lfo_modulation_level(self, slot, value):
        if (value < 0.0):
            value = 0.0
        if (value > 1.0):
            value = 1.0
        if value == 0.0 and self.level[slot] > 0.0:
            self.release_param(slot)
        self.level[slot] = value

    def set_lfo_speed(self, speed):
        self.set_lfo_speed_direct(-4 * (0.5 - (speed)))

    def set_lfo_speed_direct(self, speed):
        self.speed = speed
        if self.speed < -2.0:
            self.speed = -2.0
        if self.speed > 2.0:
            self.speed = 2.0

    def toggle_lfo_active(self):
        self.set_active(not self.active)
        if self.active:
            self.ensure_something_moves()
        self.save_presets()

    def set_active(self, active):
        if self.active and not active:
            self.release_params()
        self.active = active

    def release_param(self, lfo):
        # 0.5 is the middle of the wave: puts the params back where their knobs are
        self.pc.shaders.modulate_param_to_amount(lfo, 0.5)
        self.last_lfo_value[lfo] = self.last_lfo_status[lfo] = None

    def release_params(self):
        for lfo in range(self.MAX_LFOS):
            if self.level[lfo] > 0.0:
                self.release_param(lfo)

    def get_targets(self, lfo):
        levels = self.pc.shaders.modulation_level
        return [t for t in self.TARGETS if t is not None and levels[t[0]][t[1]][lfo] != 0]

    def get_target_label(self, lfo):
        targets = self.get_targets(lfo)
        if not targets:
            return "nothing"
        if len(targets) > 1:
            return "%s params" % len(targets)
        return "layer %s x%s" % targets[0]

    def set_target(self, lfo, target):
        for layer, param in self.get_targets(lfo):
            self.pc.shaders.set_param_layer_slot_modulation_level(param, layer, lfo, 0.0)
        if target is not None:
            layer, param = target
            self.pc.shaders.set_param_layer_slot_modulation_level(param, layer, lfo, 1.0)
        self.pc.data.save_settings()

    def move_target(self, amount):
        targets = self.get_targets(self.selected_lfo)
        index = self.TARGETS.index(targets[0]) if targets else 0
        self.set_target(self.selected_lfo, self.TARGETS[(index + amount) % len(self.TARGETS)])

    def select_next_lfo_target(self):
        self.move_target(1)

    def select_previous_lfo_target(self):
        self.move_target(-1)

    def ensure_something_moves(self):
        # without a target the LFOs run but nothing changes, so start with the param that is selected now
        if any(self.level[lfo] > 0.0 and self.get_targets(lfo) for lfo in range(self.MAX_LFOS)):
            return
        lfo = self.selected_lfo
        if not self.get_targets(lfo):
            self.set_target(lfo, (self.pc.data.shader_layer, self.pc.shaders.focused_param))
        if self.level[lfo] == 0.0:
            self.level[lfo] = 1.0
        self.pc.message_handler.set_message('INFO', 'lfo %s now moves %s' % (lfo, self.get_target_label(lfo)))

    def select_lfo(self, lfo):
        self.selected_lfo = lfo
        if self.selected_lfo >= self.MAX_LFOS:
            self.selected_lfo = 0
        if self.selected_lfo < 0:
            self.selected_lfo = self.MAX_LFOS - 1

    def select_next_lfo(self):
        self.select_lfo(self.selected_lfo + 1)

    def select_previous_lfo(self):
        self.select_lfo(self.selected_lfo - 1)

    level_step = 0.125

    def increase_lfo_level(self, slot):
        self.set_lfo_modulation_level(slot, self.level[slot] + self.level_step)

    def decrease_lfo_level(self, slot):
        self.set_lfo_modulation_level(slot, self.level[slot] - self.level_step)

    def increase_selected_lfo_level(self):
        self.increase_lfo_level(self.selected_lfo)

    def decrease_selected_lfo_level(self):
        self.decrease_lfo_level(self.selected_lfo)

    lfo_step = 0.25

    def increase_lfo_speed(self):
        self.set_lfo_speed_direct(self.speed + self.lfo_step)
        if self.speed == 0.0:  # dont rest on 0 - set to a small amount forward
            self.speed = 0.05

    def decrease_lfo_speed(self):
        self.set_lfo_speed_direct(self.speed - self.lfo_step)
        if self.speed == 0.0:  # dont rest on 0 - set to a small amount forward
            self.speed = -0.05

    # Formula handling for generating automation
    # mapping 0-3 to match the LFO 
    # TODO: save & load this to config file, make editable
    formula = [
        "f_sin",
        "f_double_cos",
        "f_invert_sin",
        # "f_invert_double_cos",
        "f_linear"
    ]

    # run the formula for the stored lfo configuration
    last_lfo_status = [None] * MAX_LFOS  # for displaying status
    last_lfo_value = [None] * MAX_LFOS

    # lfo_speed = [1.0]*MAX_LFOS
    def getLFO(self, position, lfo):
        lfo_value = getattr(self, self.formula[lfo])(position, self.level[lfo])
        self.last_lfo_value[lfo] = lfo_value
        self.last_lfo_status[lfo] = "sent {:03.1f}%".format(lfo_value * 100.0)
        return lfo_value

    # built-in waveshapes
    # outgoing values should be between 0 and 1!!
    # todo: more of the these, and better!
    def f_sin(self, position, level):
        # return level * (( math.sin(position*math.pi)))
        value = math.sin(position * math.pi * 2) / 2
        value *= level
        value += 0.5  # normalise to range 0 - 1

        return value

    def f_invert_sin(self, position, level):
        return 1.0 - self.f_sin(position, level)

    def f_double_cos(self, position, level):
        return self.f_sin(math.cos(position * math.pi), level)

    def f_invert_double_cos(self, position, level):
        return 1.0 - self.f_double_cos(position, level)

    def f_linear(self, position, level):
        return 0.5 + (position - 0.5) * level  # centred on 0.5 like the others

    # SequencePlugin methods
    def run_sequence(self, position):
        if self.pc.data.plugins is None:  # not initialised yet
            return

        if not self.active or self.disabled:  # output is disabled
            return

        for lfo in range(0, self.MAX_LFOS):
            if self.level[lfo] > 0.0:
                self.pc.shaders.modulate_param_to_amount(lfo, self.getLFO(position, lfo))

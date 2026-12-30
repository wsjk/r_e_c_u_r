import math
import random
from statistics import mean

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
    speeds = [0.5] * MAX_LFOS  # waves per second, negative runs backwards

    # each LFO drives the modulation slot of the same number. which shader params a slot moves, and how far,
    # is kept in shaders.modulation_level, so targets chosen here and levels set over MIDI/OSC are the same thing
    # the rest of the targets are not shader params, so this plugin moves them itself
    OTHER_TARGETS = ['speed_0', 'speed_1', 'speed_2', 'detour_mix', 'opacity']
    TARGETS = [None] + [(layer, param) for layer in range(3) for param in range(4)] + OTHER_TARGETS

    DEPTH = 0.5  # half the range each way, so a full swing around the middle just fits without being cut off
    SPEED_INTERVAL = 0.1  # s between shader speed messages: conjur logs each one, and small steps in speed can't be seen

    frequency = 40  # ms between updates: the default of 100 is visibly steppy

    stop_flag = False
    pause_flag = False

    def __init__(self, plugin_collection):
        super().__init__(plugin_collection)

        # self.PRESET_FILE_NAME = "ShaderLoopRecordPlugin/frames.json"
        self.presets = self.load_presets()
        self.level = self.presets.get('levels', [0.0] * self.MAX_LFOS).copy()
        self.active = self.presets.get('active', False)
        # files from before each LFO had its own speed have one 'speed'
        self.recall_speeds(self.presets)
        self.formula = [saved if saved in self.WAVES else default
                        for saved, default in zip(self.presets.get('waves', self.formula), self.formula)]
        self.other_target = [saved if saved in self.OTHER_TARGETS else None
                             for saved in self.presets.get('other_targets', [None] * self.MAX_LFOS)]
        self.last_lfo_value = [None] * self.MAX_LFOS
        self.positions = [0.0] * self.MAX_LFOS
        self.random_from = [0.5] * self.MAX_LFOS
        self.random_to = [random.random() for _ in range(self.MAX_LFOS)]
        self.last_speed_time = 0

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
        self.pc.update_json(self.PRESET_FILE_NAME, {
            'levels': self.level.copy(), 'active': self.active, 'speeds': self.speeds.copy(),
            'waves': self.formula.copy(), 'other_targets': self.other_target.copy()})

    # DisplayPlugin methods
    def get_display_modes(self):
        return ['LFOMODU', 'NAV_LFO']

    def show_plugin(self, display, display_mode):
        from tkinter import END
        # super(DisplayPlugin).show_plugin(display, display_mode)
        display.display_text.insert(END, '{} \n'.format(display.body_title))
        # the page has room for 12 lines of 47
        display.display_text.insert(END, "LFOs are {}\n".format("ACTIVE" if self.active else "not active"))
        display.display_text.insert(END, "<> lfo   [] swing   \u25a0 start/stop\n")
        for lfo, level in enumerate(self.level):
            selector = "*" if self.selected_lfo == lfo else " "
            display.display_text.insert(END, "{}{} {:<20} {}\n".format(
                    selector, lfo, self.get_target_label(lfo), self.WAVES[self.formula[lfo]]))
            value = self.last_lfo_value[lfo]
            display.display_text.insert(END, "   swing {:>3.0f}%{} speed {:>4.0f}%{} out {}\n".format(
                    level * 100, display.get_bar(level),
                    self.speeds[lfo] * 100, display.get_speed_indicator(self.speeds[lfo] / 2.0, convert=False),
                    "-" if value is None else "{:>3.0f}%{}".format(value * 100, display.get_bar(value))))
        display.display_text.insert(END, "FN+ <> speed   [] what it moves   \u25a0 wave\n")

    # AutomationSourcePlugin methods
    # methods/vars for AutomationSourcePlugin
    # a lot of the nitty-gritty handled in parent class, these are for interfacing to the plugin
    def get_frame_data(self):
        diff = {'levels': self.level.copy(), 'speeds': self.speeds.copy(), 'active': self.active}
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
        self.recall_speeds(data)

    def recall_speeds(self, data):
        if data.get('speeds') is not None:
            for lfo, speed in enumerate(data.get('speeds')):
                self.set_lfo_speed_direct(speed, lfo)
        elif data.get('speed') is not None:
            self.set_all_lfo_speeds(data.get('speed'))

    def get_frame_summary(self, data):
        line = ""
        if data.get('levels') is not None:
            line += "LFO levels ["
            for i in range(4):
                line += self.pc.display.get_bar(data['levels'][i])
            line += "] "
        if data.get('active') is not None:
            line += "active " if data.get('active') else 'inactive '
        for speed in data.get('speeds') or [data[key] for key in ['speed'] if data.get(key) is not None]:
            line += self.pc.display.get_speed_indicator(speed / 2.0, convert=False)
        # print ("returning %s from %s" %(line, data))
        return line

    # ActionsPlugin methods
    @property
    def parserlist(self):
        return [
            (r"^set_lfo_modulation_([0-3])_level$", self.set_lfo_modulation_level),
            (r"^toggle_lfo_active$", self.toggle_lfo_active),
            (r"^set_lfo_speed$", self.set_lfo_speed),
            (r"^set_lfo_([0-3])_speed$", self.set_one_lfo_speed),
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
            (r"^select_next_lfo_wave$", self.select_next_lfo_wave),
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
        # one knob for all of them
        self.set_all_lfo_speeds(-4 * (0.5 - speed))

    def set_one_lfo_speed(self, lfo, speed):
        self.set_lfo_speed_direct(-4 * (0.5 - speed), lfo)

    def set_all_lfo_speeds(self, speed):
        for lfo in range(self.MAX_LFOS):
            self.set_lfo_speed_direct(speed, lfo)

    def set_lfo_speed_direct(self, speed, lfo):
        # a new list each time: the class one and recorded frames must not change
        self.speeds = self.speeds[:lfo] + [max(-2.0, min(2.0, speed))] + self.speeds[lfo + 1:]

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
        self.last_lfo_value[lfo] = None
        if self.other_target[lfo] is not None:
            self.send_other_target(self.other_target[lfo], self.get_other_target_base(self.other_target[lfo]))

    def release_params(self):
        for lfo in range(self.MAX_LFOS):
            if self.level[lfo] > 0.0:
                self.release_param(lfo)

    def get_targets(self, lfo):
        levels = self.pc.shaders.modulation_level
        targets = [(layer, param) for layer in range(3) for param in range(4) if levels[layer][param][lfo] != 0]
        return targets + ([self.other_target[lfo]] if self.other_target[lfo] is not None else [])

    def get_target_label(self, lfo):
        targets = self.get_targets(lfo)
        if not targets:
            return "nothing"
        if len(targets) > 1:
            return "%s things" % len(targets)
        if targets[0] == 'detour_mix':
            return "detour mix"
        if targets[0] == 'opacity':
            return "clip opacity"
        if targets[0] in self.OTHER_TARGETS:
            return "layer %s speed" % targets[0][-1]
        return "layer %s x%s" % targets[0]

    def set_target(self, lfo, target):
        self.release_param(lfo)
        self.other_target[lfo] = None
        for layer, param in self.get_targets(lfo):
            self.pc.shaders.set_param_layer_slot_modulation_level(param, layer, lfo, 0.0)
        if target in self.OTHER_TARGETS:
            self.other_target[lfo] = target
        elif target is not None:
            layer, param = target
            self.pc.shaders.set_param_layer_slot_modulation_level(param, layer, lfo, self.DEPTH)
        self.pc.data.save_settings()
        self.save_presets()

    def get_other_target_base(self, target):
        # where its own knob is: the LFO swings around this
        if target == 'detour_mix':
            return self.pc.data.detour_mix
        if target == 'opacity':
            return self.pc.actions.video_driver.current_player.alpha / 255
        return self.pc.shaders.selected_speed_list[int(target[-1])]

    def send_other_target(self, target, amount):
        if target == 'detour_mix':
            self.pc.actions.send_detour_mix(amount)
        elif target == 'opacity':
            self.pc.actions.video_driver.current_player.send_alpha_message(int(round(amount * 255)))
        else:
            self.pc.shaders.send_speed_layer_amount_message(int(target[-1]), amount)

    def move_opacity(self, swing, level):
        # a clip is normally fully shown, so this only dips below that. a hidden clip stays hidden
        shown = self.get_other_target_base('opacity')
        if shown > 0:
            # never quite 0: conjur then drops the clip, and a shader would be left without its input
            self.send_other_target('opacity', max(1 / 255, shown * (1 + swing - level * self.DEPTH)))

    def move_other_targets(self, now):
        is_speed_due = now - self.last_speed_time >= self.SPEED_INTERVAL
        if is_speed_due:
            self.last_speed_time = now
        for target in self.OTHER_TARGETS:
            swings = [(self.last_lfo_value[lfo] - 0.5) * 2 * self.DEPTH for lfo in range(self.MAX_LFOS)
                      if self.other_target[lfo] == target and self.level[lfo] > 0.0]
            if swings and target == 'opacity':
                self.move_opacity(mean(swings), mean(self.level[lfo] for lfo in range(self.MAX_LFOS)
                                                     if self.other_target[lfo] == target and self.level[lfo] > 0.0))
            elif swings and (target == 'detour_mix' or is_speed_due):
                self.send_other_target(target, max(0.0, min(1.0, self.get_other_target_base(target) + mean(swings))))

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
        self.step_lfo_speed(self.lfo_step)

    def decrease_lfo_speed(self):
        self.step_lfo_speed(-self.lfo_step)

    def step_lfo_speed(self, step):
        speed = self.speeds[self.selected_lfo] + step
        # dont rest on 0 - keep a small amount in the same direction
        self.set_lfo_speed_direct(speed if speed != 0.0 else math.copysign(0.05, step), self.selected_lfo)

    # built-in waveshapes and their names on the page
    # each takes the position in the wave, 0 to 1, and gives a value between 0 and 1. the level is applied in getLFO
    WAVES = {
        "f_sin": "sine",
        "f_invert_sin": "inverse sine",
        "f_double_cos": "double",
        "f_linear": "saw",
        "f_random_steps": "random steps",
        "f_random_smooth": "random smooth",
    }
    WAVE_ORDER = ["f_sin", "f_invert_sin", "f_double_cos", "f_linear", "f_random_steps", "f_random_smooth"]

    # the wave of each LFO
    formula = ["f_sin", "f_double_cos", "f_invert_sin", "f_linear"]

    def select_next_lfo_wave(self):
        index = self.WAVE_ORDER.index(self.formula[self.selected_lfo])
        self.formula[self.selected_lfo] = self.WAVE_ORDER[(index + 1) % len(self.WAVE_ORDER)]
        self.save_presets()

    def getLFO(self, position, lfo):
        wave = getattr(self, self.formula[lfo])(position, lfo)
        value = 0.5 + (wave - 0.5) * self.level[lfo]
        self.last_lfo_value[lfo] = value
        return value

    def f_sin(self, position, lfo):
        return 0.5 + math.sin(position * math.pi * 2) / 2

    def f_invert_sin(self, position, lfo):
        return 1.0 - self.f_sin(position, lfo)

    def f_double_cos(self, position, lfo):
        return self.f_sin(math.cos(position * math.pi), lfo)

    def f_linear(self, position, lfo):
        return position

    def f_random_steps(self, position, lfo):
        return self.random_to[lfo]

    def f_random_smooth(self, position, lfo):
        ease = 0.5 - math.cos(position * math.pi) / 2
        return self.random_from[lfo] + (self.random_to[lfo] - self.random_from[lfo]) * ease

    # SequencePlugin methods
    def move_delta(self, delta, speed):
        # each LFO has its own speed, so the shared position is not used
        for lfo in range(self.MAX_LFOS):
            position = self.positions[lfo] + delta * self.speeds[lfo]
            if position >= 1.0:
                self.random_from[lfo], self.random_to[lfo] = self.random_to[lfo], random.random()
            elif position < 0.0:  # backwards: the new wave is entered at its end
                self.random_from[lfo], self.random_to[lfo] = random.random(), self.random_from[lfo]
            self.positions[lfo] = position % 1.0

    def run_sequence(self, position):
        import time
        if self.pc.data.plugins is None:  # not initialised yet
            return

        if not self.active or self.disabled:  # output is disabled
            return

        for lfo in range(self.MAX_LFOS):
            if self.level[lfo] > 0.0:
                self.pc.shaders.modulate_param_to_amount(lfo, self.getLFO(self.positions[lfo], lfo))
        self.move_other_targets(time.time())

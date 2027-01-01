import random
import time

from data_centre.plugin_collection import ActionsPlugin, DisplayPlugin


class ShaderSequencerPlugin(ActionsPlugin, DisplayPlugin):
    """Steps through the shader bank of each layer. Every slot of a bank is one step.

    How long a step lasts and its saved knobs are kept in the slot itself ('length' and 'knobs'), so they move
    along when the shader is moved to another slot, and go when it is cleared or replaced.
    """
    CONFIG_FILE = 'ShaderSequencerPlugin/config.json'
    TICK = 50  # ms
    SKIP = 'skip'
    LENGTHS = [SKIP, '1 clip', '2 clips', '3 clips', '4 clips', '2 s', '5 s', '10 s', '20 s', '30 s', '60 s']
    DEFAULT_LENGTH = '10 s'
    LAYERS = range(3)
    RANDOM_MIX_LAYER = 0

    def __init__(self, plugin_collection):
        super().__init__(plugin_collection)
        config = self.pc.read_json(self.CONFIG_FILE) or {}
        self.is_random = config.get('is_random', [False for layer in self.LAYERS])
        self.selected_step = 0
        self.is_running = [False for layer in self.LAYERS]  # not saved, so it is always stopped after a restart
        self.step = [None for layer in self.LAYERS]  # the slot that is showing, None before the first step
        self.step_start = [0 for layer in self.LAYERS]
        self.clips_started = [0 for layer in self.LAYERS]  # since the step began
        self.last_player = None
        self.is_scheduled = False
        self.pc.shaders.root.after(1000, self.start_plugin)

    ##### starting and stopping ######

    def start_plugin(self):
        super().start_plugin()
        if not self.is_scheduled:
            self.is_scheduled = True
            self._schedule()

    def stop_plugin(self):
        super().stop_plugin()
        self.is_running = [False for layer in self.LAYERS]

    def _schedule(self):
        if self.disabled:
            self.is_scheduled = False
            return
        try:
            self.tick(time.monotonic())  # time.time() can jump, as the pi has no clock of its own
        finally:
            self.pc.shaders.root.after(self.TICK, self._schedule)

    ##### the steps ######

    def _get_bank(self, layer):
        return self.pc.data.shader_bank_data[layer]

    def _get_length(self, slot):
        length = slot.get('length')
        return length if length in self.LENGTHS else self.DEFAULT_LENGTH

    def _get_steps(self, layer):
        ######## the slots that take part in the sequence ########
        return [index for index, slot in enumerate(self._get_bank(layer)) if slot['path'] and self._get_length(slot) != self.SKIP]

    def _get_loaded_slot(self, layer):
        return self.pc.shaders.selected_shader_list[layer].get('slot')

    def _is_waiting(self, layer):
        ######## random mix uses this layer for its mixes while it runs ########
        random_mix = self.pc.get_plugin_for_class_name('RandomMixPlugin')
        return layer == self.RANDOM_MIX_LAYER and random_mix is not None and random_mix.is_running

    ##### running ######

    def tick(self, now):
        player = self.pc.actions.video_driver.current_player
        if player is not self.last_player:  # the players take turns, so this is a new clip, or the same one again
            self.last_player = player
            self.clips_started = [clips + 1 for clips in self.clips_started]
        for layer in self.LAYERS:
            if self.is_running[layer]:
                self._run_layer(layer, now)

    def _run_layer(self, layer, now):
        loaded = self._get_loaded_slot(layer)
        if self._is_waiting(layer):
            self._restart_clock(layer, now)
        elif self.step[layer] is None:
            self._start_first_step(layer, loaded, now)
        elif loaded is not None and loaded != self.step[layer]:
            self._begin_step(layer, loaded, now)  # the user loaded another slot, so go on from there
        elif self._is_step_over(layer, now):
            self._begin_next_step(layer, now)

    def _start_first_step(self, layer, loaded, now):
        steps = self._get_steps(layer)
        if steps:
            self._begin_step(layer, loaded if loaded in steps else steps[0], now)
            self.pc.shaders.start_shader(layer)

    def _is_step_over(self, layer, now):
        length = self._get_length(self._get_bank(layer)[self.step[layer]])
        if length == self.SKIP:  # the user loaded it anyway, or set it to skip while it was showing
            length = self.DEFAULT_LENGTH
        number, unit = length.split()
        passed = now - self.step_start[layer] if unit == 's' else self.clips_started[layer]
        return passed >= int(number)

    def _begin_next_step(self, layer, now):
        steps = self._get_steps(layer)
        current = self.step[layer]
        if not steps or (steps == [current] and self._get_loaded_slot(layer) == current):
            self._restart_clock(layer, now)  # nothing to change to
        elif self.is_random[layer]:
            self._begin_step(layer, random.choice([step for step in steps if step != current] or steps), now)
        else:
            self._begin_step(layer, self.pc.data.get_next_loaded_slot(current, steps), now)

    def _begin_step(self, layer, slot, now):
        self.step[layer] = slot
        self._restart_clock(layer, now)
        self.pc.shaders.play_that_shader(layer, slot)
        knobs = self._get_bank(layer)[slot].get('knobs')
        if knobs:
            self._recall_knobs(layer, knobs)

    def _restart_clock(self, layer, now):
        self.step_start[layer] = now
        self.clips_started[layer] = 0

    def _recall_knobs(self, layer, knobs):
        ######## sets the knobs' own values, which the LFOs and sound then move as usual ########
        shaders = self.pc.shaders
        shaders.selected_param_list[layer] = list(knobs['params'])
        for param in range(4):
            shaders.update_param_layer(param, layer)
        shaders.set_speed_layer_to_amount(layer, knobs['speed'])

    ##### the SHDR_SEQ page ######

    def get_display_modes(self):
        return ['SHDR_SEQ', ['NAV_SSEQ', 'PLAY_SHADER']]  # the other keys do the same as on the shader bank page

    def _get_status(self, layer):
        if not self.is_running[layer]:
            return 'stopped'
        if self._is_waiting(layer):
            return 'waiting for RND_MIX'
        return 'running' if self._get_steps(layer) else 'nothing to play'

    def show_plugin(self, display, display_mode):
        super(ActionsPlugin, self).show_plugin(display)
        layer = self.pc.data.shader_layer
        text = display.display_text
        text.insert('end', '{:<47} \n'.format('layer {}   {:<9}   {}'.format(
            layer, 'random' if self.is_random[layer] else 'in order', self._get_status(layer))))
        for index, slot in enumerate(self._get_bank(layer)):
            is_showing = self.is_running[layer] and index == self.step[layer]
            name = slot['name'].rsplit('.', 1)[0][:20]
            text.insert('end', '{} {}  {:<20} {:<8} {:<12}\n'.format(
                '>' if is_showing else ' ', index, name, self._get_length(slot) if slot['path'] else '',
                'knobs saved' if slot.get('knobs') else ''))
        display._highlight_this_row(self.selected_step)

    @property
    def parserlist(self):
        return [
            (r"^toggle_shader_sequence$", self.toggle_sequence),
            (r"^toggle_shader_sequence_order$", self.toggle_order),
            (r"^select_previous_sequence_step$", self.select_previous_step),
            (r"^select_next_sequence_step$", self.select_next_step),
            (r"^decrease_sequence_step_length$", self.decrease_step_length),
            (r"^increase_sequence_step_length$", self.increase_step_length),
            (r"^save_sequence_step_knobs$", self.save_step_knobs),
            (r"^clear_sequence_step_knobs$", self.clear_step_knobs),
        ]

    def toggle_sequence(self):
        layer = self.pc.data.shader_layer
        if not self.is_running[layer] and not self._get_steps(layer):
            self.pc.message_handler.set_message('INFO', 'this shader bank has no steps to play')
            return
        self.is_running[layer] = not self.is_running[layer]
        self.step[layer] = None

    def toggle_order(self):
        layer = self.pc.data.shader_layer
        self.is_random[layer] = not self.is_random[layer]
        self.pc.update_json(self.CONFIG_FILE, {'is_random': list(self.is_random)})

    def select_previous_step(self):
        self._select_step(-1)

    def select_next_step(self):
        self._select_step(1)

    def _select_step(self, amount):
        self.selected_step = (self.selected_step + amount) % len(self._get_bank(self.pc.data.shader_layer))

    def decrease_step_length(self):
        self._change_step_length(-1)

    def increase_step_length(self):
        self._change_step_length(1)

    def _change_step_length(self, amount):
        index = self.LENGTHS.index(self._get_length(self._get_bank(self.pc.data.shader_layer)[self.selected_step])) + amount
        self._update_selected_step(length=self.LENGTHS[max(0, min(index, len(self.LENGTHS) - 1))])

    def save_step_knobs(self):
        shaders, layer = self.pc.shaders, self.pc.data.shader_layer
        self._update_selected_step(knobs={'params': list(shaders.selected_param_list[layer]), 'speed': shaders.selected_speed_list[layer]})

    def clear_step_knobs(self):
        self._update_selected_step(knobs=None)

    def _update_selected_step(self, **values):
        if not self._get_bank(self.pc.data.shader_layer)[self.selected_step]['path']:
            self.pc.message_handler.set_message('INFO', 'this slot is empty')
            return
        self.pc.data.update_shader_slot(self.selected_step, **values)

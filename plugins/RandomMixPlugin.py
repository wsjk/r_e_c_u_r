import random
import time

from data_centre.plugin_collection import ActionsPlugin, DisplayPlugin


class RandomMixPlugin(ActionsPlugin, DisplayPlugin):
    """Plays random clips from the current bank, sometimes one alone and sometimes two mixed.

    Both players run all the time, so there is always a clip ready to cut or fade to. While running
    it owns shader layer 0 and the player cycle, and hands both back when it stops.
    """
    CONFIG_FILE = 'RandomMixPlugin/config.json'
    TICK = 50  # ms
    FADE = 1.0  # seconds
    LOAD_TIMEOUT = 3  # seconds
    LAYER = 0

    # with x1 at 0 all of these show only the first clip at x0 = 0 and only the second at x0 = 1
    STYLES = [('blend', 'blend_add.frag'), ('wipe', 'wipe.frag'), ('luma key', 'luma_key.frag'),
              ('chroma key', 'chroma_key.frag'), ('add', 'add_mix.frag')]
    MIX_CHOICES = [25, 50, 75, 100]
    SECONDS_CHOICES = [5, 10, 20, 30, 60]

    def __init__(self, plugin_collection):
        super().__init__(plugin_collection)
        self.config = {'active': True, 'mix_percent': 50, 'shortest': 5, 'longest': 20,
                       'styles': [name for name, _ in self.STYLES]}
        self.config.update(self.pc.read_json(self.CONFIG_FILE) or {})
        self.selected_row = 0
        self.is_running = False
        self.is_scheduled = False
        self.style = None  # the running mix, None while one clip is shown
        self.level = self.target = 0.0
        self.is_fading_out = False
        self.is_mix_next = False
        self.phase_end = self.last_tick = 0
        self.seen_positions = {}
        self.load_times = {}
        self.pc.shaders.root.after(1000, self.start_plugin)

    ##### starting and stopping ######

    def start_plugin(self):
        super().start_plugin()
        if not self.is_scheduled:
            self.is_scheduled = True
            self._schedule()

    def stop_plugin(self):
        super().stop_plugin()
        self._release(resume=True)

    def _schedule(self):
        if self.disabled:
            self.is_scheduled = False
            self._release(resume=True)
            return
        try:
            self.tick(time.time())
        finally:
            self.pc.shaders.root.after(self.TICK, self._schedule)

    @property
    def driver(self):
        return self.pc.actions.video_driver

    def _can_run(self):
        settings = self.pc.data.settings
        return self.config['active'] and settings['video']['VIDEOPLAYER_BACKEND']['value'] != 'omxplayer' \
            and settings['shader']['USE_SHADER']['value'] == 'enabled' and len(self._get_loaded_slots()) > 1

    def _get_loaded_slots(self):
        return self.pc.data._get_list_of_loaded_slots_in_current_bank()

    def _take_over(self, now):
        self.driver.pause_cycle()
        self.is_running = True
        self.seen_positions = {}
        self.load_times = {self.driver.next_player.name: now}
        self.last_tick = now
        self._stop_mix()
        self._show_only(self.driver.current_player)
        self._start_phase(now)

    def _release(self, resume):
        if not self.is_running:
            return
        self.is_running = False
        self.style = None
        if resume:
            self._show_only(self.driver.current_player)
            self.driver.resume_cycle()
        shaders = self.pc.shaders
        if shaders.selected_status_list[self.LAYER] != '-':
            shaders.load_shader_layer(self.LAYER)
        for param in range(4):
            shaders.update_param_layer(param, self.LAYER)
        self._send('is_active', shaders.selected_status_list[self.LAYER] == '▶')

    ##### running ######

    def tick(self, now):
        if not self.is_running:
            if self._can_run() and self.driver.in_current_playing_cycle and self.driver.current_player.status == 'PLAYING':
                self._take_over(now)
            return
        if self.driver.is_cycling():  # the user switched players, start again from the clip they chose
            self._release(resume=False)
            return
        if not self._can_run():
            self._release(resume=True)
            return

        elapsed, self.last_tick = now - self.last_tick, now
        for player in self._players():
            self._keep_playing(player, now)
        shown, other = self._players()

        if self.style:
            self._run_mix(shown, other, elapsed, now)
        elif not self._is_playing(shown) or self._get_remaining(shown, now) < 0.4:
            if self._is_playing(other):
                self._show_only(other)
            elif self._is_playing(shown):  # nothing else is ready, so play it again rather than go black
                shown.set_position(max(shown.start, 0))
                shown.position = max(shown.start, 0)
                self.seen_positions[shown.name] = (shown.position, now)
        elif now >= self.phase_end and self._is_playing(other):
            if not self.is_mix_next:
                self._show_only(other)
                self._start_phase(now)
            elif min(self._get_remaining(p, now) for p in (shown, other)) > 3 * self.FADE:
                self._start_mix(shown, other)
                self._start_phase(now)
            # otherwise wait for the next clip, as one of these is about to end

    def _players(self):
        return self.driver.current_player, self.driver.next_player

    @staticmethod
    def _is_playing(player):
        return player.status in ('PLAYING', 'PAUSED')

    def _keep_playing(self, player, now):
        if player.status == 'LOADED':
            player.position = player.start
            self.seen_positions[player.name] = (player.position, now)
            player.start_video()
            player.status = 'PLAYING'
            is_visible = self.style is not None or player is self.driver.current_player
            player.set_alpha_value(255 if is_visible else 0)
        elif not self._is_playing(player):
            is_stuck = now - self.load_times.get(player.name, 0) > self.LOAD_TIMEOUT
            # a reload is first answered with EMPTY for the old clip, then LOADING for the new one
            if player.status not in ('LOADING', 'EMPTY') or is_stuck:
                self._load_random_clip(player, now)

    def _load_random_clip(self, player, now):
        in_use = [p.bankslot_number for p in self._players()]
        slots = ['{}-{}'.format(self.pc.data.bank_number, slot) for slot in self._get_loaded_slots()]
        self.pc.data.next_bankslot = random.choice([slot for slot in slots if slot not in in_use] or slots)
        player.reload(0)
        player.status = 'LOADING'
        self.load_times[player.name] = now

    def _get_remaining(self, player, now):
        ######## seconds left. positions only arrive once a second, so count on from the last one ########
        position, seen_at = self.seen_positions.get(player.name, (None, now))
        if position != player.position:
            position, seen_at = player.position, now
            self.seen_positions[player.name] = (position, seen_at)
        if player.status == 'PAUSED':
            return player.end - position
        rate = abs(player.rate or 1)
        return (player.end - position) / rate - (now - seen_at)

    def _start_phase(self, now):
        shortest = self.config['shortest']
        self.phase_end = now + random.uniform(shortest, max(shortest, self.config['longest']))
        self.is_mix_next = bool(self.config['styles']) and random.uniform(0, 100) < self.config['mix_percent']

    ##### showing one clip or two ######

    def _show_only(self, player):
        if player is self.driver.next_player:  # what is on screen is always the NOW player
            self.driver.next_player, self.driver.current_player = self.driver.current_player, player
        self.driver.current_player.set_alpha_value(255)
        self.driver.next_player.set_alpha_value(0)

    @staticmethod
    def _get_level_showing_only(player, other):
        return 0.0 if player.name < other.name else 1.0  # the app orders its inputs by player name

    def _start_mix(self, shown, other):
        self.style = random.choice(self.config['styles'])
        self.is_fading_out = False
        self.level = self._get_level_showing_only(shown, other)
        self.target = random.uniform(0.35, 0.65)
        _, path = self.pc.shaders.get_path_for_shader(dict(self.STYLES)[self.style])
        self._send('load', [path, True, 4])
        self._send('param', [1, 0.0])
        self._send('param', [2, random.random()])  # the colour a chroma key picks
        self._send('param', [0, self.level])
        self._send('is_active', True)
        other.set_alpha_value(255)

    def _run_mix(self, shown, other, elapsed, now):
        if not self._is_playing(shown) or not self._is_playing(other):
            self._stop_mix()
            self._show_only(shown if self._is_playing(shown) else other)
            self._start_phase(now)
            return
        remaining = [self._get_remaining(p, now) for p in (shown, other)]
        if not self.is_fading_out and (now >= self.phase_end or min(remaining) < 1.5 * self.FADE):
            self.is_fading_out = True
            self.survivor = shown if remaining[0] >= remaining[1] else other
            self.target = self._get_level_showing_only(self.survivor, other if self.survivor is shown else shown)
        if self.level != self.target:
            step = elapsed / self.FADE
            self.level += max(-step, min(step, self.target - self.level))
            self._send('param', [0, self.level])
        elif self.is_fading_out:
            self._show_only(self.survivor)
            self._stop_mix()
            if not self.is_mix_next:
                self._start_phase(now)  # otherwise phase_end has passed, so the next mix follows at once

    def _stop_mix(self):
        self.style = None
        self._send('is_active', False)

    def _send(self, message, value):
        self.pc.shaders.osc_client.send_message('/shader/{}/{}'.format(self.LAYER, message), value)

    ##### the RND_MIX page ######

    def get_display_modes(self):
        return ['RND_MIX', 'NAV_RMIX']

    def _get_rows(self):
        c = self.config
        rows = [('random mix', 'on' if c['active'] else 'off'), ('mix this often', '{}%'.format(c['mix_percent'])),
                ('shortest part', '{}s'.format(c['shortest'])), ('longest part', '{}s'.format(max(c['shortest'], c['longest'])))]
        return rows + [('use ' + name, 'yes' if name in c['styles'] else 'no') for name, _ in self.STYLES]

    def _get_status(self):
        if self.is_running:
            return 'now: ' + (self.style or 'one clip')
        if not self.config['active']:
            return 'off'
        return 'waiting: needs 2 clips in this bank' if len(self._get_loaded_slots()) < 2 else 'waiting for a clip to play'

    def show_plugin(self, display, display_mode):
        super(ActionsPlugin, self).show_plugin(display)
        text = display.display_text
        text.insert('end', '{:<47} \n'.format(self._get_status()))
        for name, value in self._get_rows():
            text.insert('end', '{:<23} {:<22} \n'.format(name, value))
        text.insert('end', '\n')
        display._highlight_this_row(self.selected_row)

    @property
    def parserlist(self):
        return [
            (r"^toggle_random_mix$", self.toggle_random_mix),
            (r"^select_previous_random_mix_setting$", self.select_previous_setting),
            (r"^select_next_random_mix_setting$", self.select_next_setting),
            (r"^change_random_mix_setting$", self.change_selected_setting),
        ]

    def select_previous_setting(self):
        self.selected_row = (self.selected_row - 1) % len(self._get_rows())

    def select_next_setting(self):
        self.selected_row = (self.selected_row + 1) % len(self._get_rows())

    def toggle_random_mix(self):
        self.config['active'] = not self.config['active']
        self.pc.update_json(self.CONFIG_FILE, dict(self.config))

    def change_selected_setting(self):
        if self.selected_row == 0:
            self.toggle_random_mix()
            return
        if self.selected_row > 3:
            style = self.STYLES[self.selected_row - 4][0]
            styles = self.config['styles']
            self.config['styles'] = [s for s, _ in self.STYLES if (s in styles) != (s == style)]
        else:
            key, choices = [('mix_percent', self.MIX_CHOICES), ('shortest', self.SECONDS_CHOICES),
                            ('longest', self.SECONDS_CHOICES)][self.selected_row - 1]
            if key == 'longest':
                choices = [c for c in choices if c >= self.config['shortest']]
            later = [c for c in choices if c > self.config[key]]
            self.config[key] = later[0] if later else choices[0]
        self.pc.update_json(self.CONFIG_FILE, dict(self.config))

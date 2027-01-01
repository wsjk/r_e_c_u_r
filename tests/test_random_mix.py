"""Runs the random mix plugin against simulated players and a simulated clock. Needs no Pi."""
import random
import unittest
from unittest import mock

import test_slots  # also fakes the libraries that only exist on a pi

from plugins.RandomMixPlugin import RandomMixPlugin
from video_centre.alt_video_player import AltVideoPlayer
from video_centre.shaders import Shaders
from video_centre.video_driver import VideoDriver

CLIP_SECONDS = 30
LOAD_SECONDS = 0.8


class FakeApp(object):
    """Stands in for c_o_n_j_u_r: loads, plays and finishes clips, and keeps the state of shader layer 0."""

    def __init__(self):
        self.now = 1000.0
        self.clips = {}
        self.layer = {'is_active': False, 'params': {}}
        self.broken = set()
        self.starts_listening_at = 0
        self.late_replies = []
        self.clip_seconds = CLIP_SECONDS
        self.loads = 0

    def send_message(self, address, value):
        if self.now < self.starts_listening_at:
            return
        parts = address.strip('/').split('/')
        if parts[0] == 'player':
            clip = self.clips.setdefault(parts[1], dict(status='EMPTY', alpha=0, position=0.0, ready=0))
            if parts[2] == 'load':
                self.loads += 1
                clip.update(status='BROKEN' if value[0] in self.broken else 'LOADING', ready=self.now + LOAD_SECONDS, position=0.0, location=value[0])
            elif parts[2] == 'play':
                clip.update(status='PLAYING', alpha=255)
            elif parts[2] == 'quit':
                clip.update(status='EMPTY')
                self.late_replies.append((parts[1], 'EMPTY'))
            elif parts[2] == 'position':
                clip['position'] = value * self.clip_seconds
            elif parts[2] == 'alpha':
                clip['alpha'] = value
        elif parts[:2] == ['shader', '0']:
            if parts[2] == 'param':
                self.layer['params'][value[0]] = value[1]
            else:
                self.layer[parts[2]] = value

    def advance(self, seconds, driver):
        before, self.now = self.now, self.now + seconds
        for name, status in self.late_replies:
            driver.receive_status('', name, status)
        self.late_replies = []
        for name, clip in self.clips.items():
            if clip['status'] == 'LOADING' and self.now >= clip['ready']:
                clip['status'] = 'LOADED'
                driver.receive_status('', name, 'LOADED')
            elif clip['status'] == 'PLAYING':
                clip['position'] += seconds
                if clip['position'] >= self.clip_seconds:
                    clip['status'] = 'FINISHED'
                    driver.receive_status('', name, 'FINISHED')
                elif int(before) != int(self.now):
                    driver.receive_position('', name, clip['position'] / self.clip_seconds)

    def visible(self):
        return sorted(name for name, clip in self.clips.items() if clip['status'] == 'PLAYING' and clip['alpha'] > 0)


class RandomMixTest(unittest.TestCase):
    def setUp(self):
        random.seed(4)
        base = test_slots.SlotTest()
        base.setUp()
        self.addCleanup(base.doCleanups)
        self.data = base.data
        for slot in self.data.bank_data[0]:
            slot['length'] = CLIP_SECONDS
        self.data.settings['video']['VIDEOPLAYER_BACKEND']['value'] = 'ofxomxplayer'
        self.data.settings['shader']['USE_SHADER']['value'] = 'enabled'
        self.data.enabled_plugins = {'RandomMixPlugin': True}
        self.app = FakeApp()

        self.callbacks = []
        root = mock.MagicMock()
        root.after = lambda delay, callback: self.callbacks.append((self.app.now + delay / 1000.0, callback))
        self.driver = VideoDriver(root, self.app, self.data.message_handler, self.data)
        self.shaders = Shaders.__new__(Shaders)
        self.shaders.root, self.shaders.osc_client, self.shaders.data = root, self.app, self.data
        self.shaders.selected_shader_list = [dict(name='mine', path='/mine.frag', shad_type='1in', param_number=4)] * 3
        self.shaders.selected_status_list = ['▶', '-', '-']
        self.shaders.selected_param_list = [[0.1, 0.2, 0.3, 0.4] for _ in range(3)]
        self.shaders.modulation_value = [0.0] * 4
        self.shaders.shader_scales = {}
        self.shaders.param_push = [[0.0] * 4 for _ in range(3)]
        self.shaders.get_path_for_shader = lambda name: (True, '/' + name)
        collection = mock.MagicMock(data=self.data, shaders=self.shaders)
        collection.read_json.return_value = None
        collection.actions.video_driver = self.driver
        self.saved = collection.update_json
        self.now = mock.patch('time.time', lambda: self.app.now)
        self.now.start()
        self.addCleanup(self.now.stop)
        self.plugin = RandomMixPlugin(collection)

    def run_for(self, seconds, check=lambda: None):
        for _ in range(int(seconds / 0.05)):
            self.app.advance(0.05, self.driver)
            due = [c for c in self.callbacks if c[0] <= self.app.now]
            self.callbacks[:] = [c for c in self.callbacks if c[0] > self.app.now]
            for _, callback in due:
                callback()
            check()

    def test_a_long_run_shows_one_and_two_clips_and_never_goes_black(self):
        self.run_for(5)
        self.assertTrue(self.plugin.is_running)
        seen = {'one': 0, 'two': 0}
        shown_clips, styles = set(), set()

        def check():
            visible = self.app.visible()
            self.assertIn(len(visible), (1, 2))
            self.assertEqual(self.app.layer['is_active'], len(visible) == 2)
            self.assertEqual(self.driver.current_player.name[0] in visible, True)  # NOW is on screen
            seen['one' if len(visible) == 1 else 'two'] += 1
            shown_clips.update(self.app.clips[name]['location'] for name in visible)
            if len(visible) == 2:
                styles.add(self.app.layer['load'][0])
        self.run_for(1200, check)
        self.assertGreater(seen['one'], 2000)
        self.assertGreater(seen['two'], 2000)
        self.assertEqual(len(shown_clips), 3)
        self.assertEqual(len(styles), 5)
        self.assertLess(self.app.loads, 2 * 1210 / CLIP_SECONDS + 3)  # each clip is loaded once

    def test_short_clips_are_mixed_too(self):
        self.app.clip_seconds = 9
        for slot in self.data.bank_data[0]:
            slot['length'] = 9
        self.plugin.config.update(mix_percent=100, shortest=5, longest=5)
        self.run_for(5)
        mixed = []
        self.run_for(200, lambda: mixed.append(len(self.app.visible()) == 2))
        self.assertGreater(sum(mixed) / len(mixed), 0.25)

    def test_mixes_fade_from_and_to_the_clip_left_on_screen(self):
        self.run_for(5)
        last = {'visible': self.app.visible(), 'level': None}

        def check():
            visible, level = self.app.visible(), self.app.layer['params'].get(0)
            if len(visible) == 2:
                if len(last['visible']) == 1:
                    self.assertEqual(level, 0.0 if last['visible'][0] == visible[0] else 1.0)
                else:
                    self.assertLess(abs(level - last['level']), 0.08)
            elif len(last['visible']) == 2:
                self.assertEqual(level, 0.0 if visible[0] == last['visible'][0] else 1.0)
            last.update(visible=visible, level=level)
        self.run_for(600, check)

    def test_turning_it_off_keeps_the_clip_and_restores_the_shader(self):
        self.run_for(5)
        while not self.plugin.style:
            self.run_for(1)
        self.run_for(2)
        self.plugin.toggle_random_mix()
        clip = self.app.clips[self.driver.current_player.name[0]]
        position = clip['position']
        self.run_for(1)
        self.assertEqual(self.app.visible(), [self.driver.current_player.name[0]])
        self.assertAlmostEqual(clip['position'], position + 1, places=3)
        self.assertEqual(self.app.layer['load'][0], '/mine.frag')
        self.assertEqual(self.app.layer['params'], {0: 0.1, 1: 0.2, 2: 0.3, 3: 0.4})
        self.assertTrue(self.app.layer['is_active'])
        self.run_for(CLIP_SECONDS + 5)  # the normal cycle carries on to the next clip
        self.assertEqual(len(self.app.visible()), 1)
        self.assertTrue(self.driver.in_current_playing_cycle)

    def test_disabling_the_plugin_stops_it(self):
        self.run_for(5)
        self.data.enabled_plugins['RandomMixPlugin'] = False
        self.plugin.stop_plugin()
        self.run_for(3)
        self.assertFalse(self.plugin.is_running)
        self.assertTrue(self.driver.is_cycling())
        self.data.enabled_plugins['RandomMixPlugin'] = True
        self.plugin.start_plugin()
        self.run_for(3)
        self.assertTrue(self.plugin.is_running)

    def test_switching_players_by_hand_is_respected(self):
        self.run_for(8)
        chosen = self.driver.next_player
        self.driver.switch_players_and_start_video()
        self.run_for(0.2)
        self.assertIs(self.driver.current_player, chosen)
        self.run_for(5)
        self.assertTrue(self.plugin.is_running)

    def test_the_first_clip_plays_even_if_the_app_starts_slowly(self):
        self.app.starts_listening_at = self.app.now + 6
        self.run_for(10)
        self.assertEqual(self.data.bank_data[0][0]['location'], self.app.clips['b']['location'])
        self.assertTrue(self.app.visible())
        self.assertTrue(self.plugin.is_running)

    def test_it_waits_for_two_clips(self):
        self.data.clear_slot(1)
        self.data.clear_slot(2)
        self.run_for(20)
        self.assertFalse(self.plugin.is_running)
        self.assertEqual(len(self.app.visible()), 1)

    def test_a_clip_that_will_not_load_does_not_stop_the_show(self):
        self.app.broken.add(self.data.bank_data[0][2]['location'])
        self.run_for(5)
        self.run_for(300, lambda: self.assertTrue(self.app.visible()))

    def test_settings(self):
        self.plugin.selected_row = 1
        for expected in (75, 100, 25):
            self.plugin.change_selected_setting()
            self.assertEqual(self.plugin.config['mix_percent'], expected)
        self.plugin.config['shortest'] = 30
        self.plugin.selected_row = 3
        self.plugin.change_selected_setting()
        self.assertEqual(self.plugin.config['longest'], 30)
        self.plugin.selected_row = 5
        self.plugin.change_selected_setting()
        self.assertNotIn('wipe', self.plugin.config['styles'])
        self.plugin.change_selected_setting()
        self.assertEqual(self.plugin.config['styles'], ['blend', 'wipe', 'luma key', 'chroma key', 'add'])
        self.assertEqual(self.saved.call_args[0][1], self.plugin.config)


if __name__ == '__main__':
    unittest.main()

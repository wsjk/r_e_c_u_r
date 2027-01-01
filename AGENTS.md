# r_e_c_u_r: agent guide

A video sampler for the Raspberry Pi 3B, played from a keypad, MIDI or OSC. This repo is the python/tkinter UI. The video itself is
played by a separate program, [c_o_n_j_u_r](https://github.com/wsjk/c_o_n_j_u_r) (openFrameworks, C++).

## Ground rules

1. **It must run on a Pi 3B with Python 3.5**: no f-strings, no `capture_output`, no newer syntax.
2. **Never block the tk thread.** Input, display and timing share it, so a slow call is visible as a stutter. Run slow work in a
   thread and hand results back, as `data_centre/clip_resolutions.py` does.
3. **Clips are heavy.** A Pi 3 mixes two 720p clips at 30 fps, but not a 1080p clip with another.
4. **Saved user files are not in git**: `json_objects/settings.json`, `display_data.json`, `shader_bank_data.json`,
   `enabled_plugins.json` and `plugins/*/*.json`. Old copies must keep loading, so give new settings a default and handle options that were removed
   (`Data._drop_removed_backends`).
5. **The sd card can be read only** ([docs/read_only_card.md](docs/read_only_card.md)): changes then live in RAM and are gone after a restart. Save files with
   `write_safely` or `write_json_safely` from `data_centre/safe_write.py`, which also protect against power loss. After changing or removing a
   file any other way, call `card.keep(path)`. Never write large files such as video to the card then: check `card.is_locked()`.
6. **Run the tests before each commit**: `python3 -m unittest discover tests`. They take about 20 seconds and need no Pi.
   `tests/test_sound_react.py` needs `numpy`, and is skipped without it: use a venv that has it when you change sound.
   GitHub runs all of them on Python 3.5 for each pull request (`.github/workflows/tests.yml`).

## How it fits together

```
keypad / MIDI / OSC / analog  ->  user_input/*  ->  action name from json_objects/*_action_mapping.json
  ->  Actions.call_method_name()  ->  VideoDriver, Shaders, Data, plugins  ->  OSC  ->  c_o_n_j_u_r
```

| OSC port | Direction |
| :--- | :--- |
| 8000 | r_e_c_u_r to c_o_n_j_u_r: `/player/<a,b,c>/...`, `/shader/<0-2>/...`, `/capture/...`, `/detour/...` |
| 9000 | c_o_n_j_u_r to r_e_c_u_r: player status and position. Mapped in `actions.py` |
| 8080 | outside controllers to r_e_c_u_r, when `OSC_INPUT` is enabled |

r_e_c_u_r starts c_o_n_j_u_r itself (`Actions.check_if_should_start_openframeworks`). Two running copies fight over these ports.

| Area | Where |
| :--- | :--- |
| Startup and wiring | `r_e_c_u_r.py` |
| Every action a control can trigger | `actions.py` |
| Settings, banks, slots, pages, paths on the Pi | `data_centre/data.py` |
| Page layout / browser, settings and plugin menus | `display_centre/display.py` / `display_centre/menu.py` |
| Saving files, read only sd card | `data_centre/safe_write.py`, `data_centre/card.py`, `dotfiles/read_only_card/` |
| 720p conversion | `data_centre/clip_converter.py` |
| Which clip plays next | `video_centre/video_driver.py` |
| One player, over OSC | `video_centre/alt_video_player.py` (`video_player.py` is the old omxplayer one, no longer offered) |
| Shader layers | `video_centre/shaders.py`; the shaders are in `Shaders/<number of inputs>-input/` |
| Folders and descriptions on the shader page | `json_objects/shader_categories.json`, read by `ShadersMenu` in `display_centre/menu.py` |
| Plugin base classes | `data_centre/plugin_collection.py` |
| Sound from a USB microphone / what it moves | `user_input/audio_input.py` / `plugins/SoundReactPlugin.py` |

## Recipes

**Add an action and a key.** Add a method to `Actions`, then its name to `json_objects/keypad_action_mapping.json` as
`{key: {page: [action, action with FN]}}`. `DEFAULT` is used where the page has no entry. Do the same in the MIDI and OSC mappings where it
makes sense, and update `DEFAULT_CONTROLS.txt`. `dotfiles/generate-list-actions.sh` prints a new `ACTIONS.md`.

**Add a setting.** Add it to `json_objects/settings_default.json` with `options`, `value` and `action` (an `Actions` method name or
null). An existing `settings.json` won't have it, so read it with a default.

**Add a shader.** Put the file in `Shaders/<number of inputs>-input/`, then add it with a description of at most 18 characters to a category in
`json_objects/shader_categories.json`. The files stay where they are, because saved shader banks use their paths. A shader that is in no category
is listed under `Not sorted`. Use `folder/file.frag` when two folders have a file with the same name.
A category can hold `shaders`, `folders` (more categories) or both, and `"open": true` starts it open. Give each category its own name: folders open
and close by name.

**A shader is slow.** Add its file name to `json_objects/shader_scales.json` with the scale c_o_n_j_u_r should draw it at: 0.75 is 960x540 and 0.5 is
640x360. Others draw at the full 1280x720. It needs a c_o_n_j_u_r with `scaledShader.h`; older ones ignore it.
A shader that shows small copies of the picture should read them from `uniform sampler2D tex_small` instead: drawing it smaller hardly helps.

**A shader shows smeared edges or one flat colour.** The player stretches the edge pixels instead of repeating the picture. Read the texture at
`fract(position)` to repeat it, or `abs(mod(position + 1.0, 2.0) - 1.0)` to mirror it without a seam. Measure the speed again after: it costs more.

**Move a shader param from a plugin.** What is sent is the knob value, then the mean of the modulation slots in use, then `Shaders.param_push`
on top. The four slots belong to the LFOs and to MIDI/OSC modulation, so a new source should use `push_param_layer`, as `SoundReactPlugin` does,
and push 0 when it stops.

**Add a page.** Add `[title, control mode]` to `Data.get_display_modes_list` and draw it in `display.py`. Pages are numbered by position,
so add new ones at the end. Slot editing is not a page: it is a control mode, `Data.EDIT_CLIPS` on `SAMPLER` and
`Data.EDIT_SHADERS` on `SHDR_BNK`. Both use the `NAV_SLOTS` keys; check `is_editing_slots()`.

**Add a plugin.** Subclass the classes you need from `plugin_collection.py` in `plugins/`: `ActionsPlugin` for actions, `DisplayPlugin`
for a page, `SequencePlugin` for timing. `plugins/RandomMixPlugin.py` is a full example. Plugins show only when `USE_PLUGINS` is enabled.
If it saves settings, commit `json_objects/plugins/<name>/.gitkeep` too: saving does not create the folder. The Pi has no battery clock, so `time.time()` can
jump either way while the app runs.

**Test.** `tests/test_slots.py` shows how to mock the Pi-only modules and build a `Data` on a temporary folder.

## On the Pi

Use the `recur-hw-test` skill if it is installed: it deploys, builds, benchmarks and rolls back over SSH. With a read only card, unlock it first, or the deploy is gone after a restart. User docs for slots, random mix and 720p clips are in
[docs/slots_random_mix_and_720p.md](docs/slots_random_mix_and_720p.md); update them when behaviour changes, and the complete illustrated user guide, [docs/video_lab.md](docs/video_lab.md)
(its pictures come from `docs/images/make_pictures.py`). `docs/make_video_lab.py` makes the html and pdf from it: run it after each edit. `ACTIONS.md` and `DEFAULT_CONTROLS.txt` are generated, so don't edit
them by hand: `Data.__init__` prints the tables of the second at startup through `utils/docs.py`.

This is a fork of [cyberboy666/r_e_c_u_r](https://github.com/cyberboy666/r_e_c_u_r). Open pull requests against the fork, not upstream:
`gh pr create -R wsjk/r_e_c_u_r`.

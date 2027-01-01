# Slots page, random mix, and 720p clips

- [Edit single slots](#edit-single-slots)
- [Clip speed](#clip-speed)
- [Random mix](#random-mix)
- [LFOs](#lfos)
- [Sound](#sound)
- [See which clips are 720p](#see-which-clips-are-720p)
- [Convert clips to 720p](#convert-clips-to-720p)
- [Video player backends](#video-player-backends)
- [Tests](#tests)

New to this? The [video lab](video_lab.md) is the complete user guide, step by step with pictures.

The keys below are the ones on the keypad. The same actions are mapped for MIDI and OSC wherever those already control the browser; see [DEFAULT_CONTROLS.txt](../DEFAULT_CONTROLS.txt).

## Edit single slots

On the `SAMPLER` page, hold `DISP` for half a second to start editing: the page name changes to `EDITING`. Press `DISP` to stop and stay on the sampler.

With MIDI use cc 47, note 55 or note 91, and with OSC `/edit_slots`. These also work from other pages.

| key | action |
| --- | --- |
| `<` `>` | choose a slot |
| `■` | pick up the clip in this slot. `<` `>` now move it, `■` drops it |
| `[` | replace the clip: choose one in the browser and you return to editing. `DISP` cancels |
| `]` | clear this slot. There is no undo |
| `0`-`9` | trigger slots, as on the sampler page |

`>` marks the slot of the selected player. Start and end points and speed move with a clip; a replacement starts without any.

Changes are saved at once, but a clip that is already queued to play next still plays once.

## Clip speed

`FN` + `<` and `FN` + `>` make the playing clip slower or faster in steps of 0.25, up to 3x. The speed is saved with its slot. On pages that use these keys for something else, go to the sampler first.

On MIDI, `FN` + CC 35 and `FN` + CC 36 do the same; on OSC, `FN` + `m` and `FN` + `n`. On the keypad `FN` + `3` and `FN` + `4` change the seek time instead.

Going below zero plays in reverse, but only with the `ofvideoplayer` [backend](#video-player-backends). `ofxomxplayer` ignores negative speeds, and at 0 it creeps along at about 0.06x.

## Random mix

`RandomMixPlugin` plays random clips from the current bank, sometimes one alone and sometimes two mixed. Set `USE_PLUGINS` to `enabled` in the `system` settings, then turn it on from the `PLUGINS` page. It needs at least two clips in the bank and shaders enabled.

Its settings are on the `RND_MIX` page: `<` `>` choose a row and `■` changes it.

| setting | meaning |
| --- | --- |
| random mix | on or off. The action `toggle_random_mix` can be mapped to a MIDI or OSC control |
| mix this often | how likely each new part is to be a mix rather than one clip |
| shortest part, longest part | each part lasts a random time between these. It ends early if a clip runs out |
| use ... | which mix styles it may pick |

While it runs:

- it uses shader layer 0, so your own shader there is off until it stops. Layers 1 and 2 still work, on top of the mix
- triggering a slot brings that clip in next
- turning it off keeps the clip on screen playing and brings your layer 0 shader back

Two clips play all the time, even while one is shown, so use 720p clips.

## LFOs

`LFOModulationPlugin` moves shader parameters, shader speed, the detour mix and clip opacity up and down by itself. Set `USE_PLUGINS` to `enabled` in the `system` settings, then turn it on from the `PLUGINS` page. A shader must be running to see anything.

Its settings are on the `LFOMODU` page. There are four LFOs, each with its own wave and speed.

| key | action | with `FN` |
| --- | --- | --- |
| `■` | start or stop the LFOs | next wave: sine, inverse sine, double, saw, random steps, random smooth |
| `<` `>` | choose an LFO | slower, faster. Below zero runs backwards |
| `[` `]` | how far the LFO swings | choose what it moves: nothing, `x0`-`x3` of layer 0, 1 or 2, the speed of a layer, the detour mix, or clip opacity |

If no LFO has a target when you start them, the chosen LFO takes the shader parameter that is selected at that moment.

Clip opacity fades the clip that is playing, down from fully shown. Behind it is the other clip if that is showing, or else black. It needs a c_o_n_j_u_r with [this change](https://github.com/wsjk/c_o_n_j_u_r/pull/4); older ones ignore it.

These shaders fade with any c_o_n_j_u_r. Point an LFO at `x0`:

| shader | effect of `x0` |
| --- | --- |
| `1-input/fade.frag` | fades the picture to black: 0 is fully shown, 1 is black |
| `2-input/blend_add.frag` | crossfades two clips that are both showing |

The detour mix only shows in detour mode. The MIDI and OSC control for `set_lfo_speed` sets all four speeds; map `set_lfo_0_speed` to `set_lfo_3_speed` to set them apart.

The parameter swings around its own value, so set it near the middle for the full range. At 0 it reaches only halfway up and rests at 0 for half of each wave. It returns to its own value when the LFOs stop.

## Sound

`SoundReactPlugin` moves shader parameters with the bass, mids and highs from a USB microphone. Turn it on from the `PLUGINS` page, like the LFOs. A shader must be running to see anything.

Its settings are on the `SOUNDMOD` page, and the keys are explained in [the user guide](video_lab.md#audio-reactive-modulation-soundreactplugin). Sound is added on top of what the LFOs do, so both can move the same parameter.

On a Pi 3B it takes about 13% of one processor core and did not lower the frame rate (30 fps, 720p output, no shader running). A heavy shader is slow with or without it.

## See which clips are 720p

The browser and the sampler have a `res` column with the shorter side of the picture: `720`, `1080` and so on. An upright 1080x1920 clip also shows `1080`, as it is just as heavy to play. `..` means it is still being read, `?` that it could not be.

## Convert clips to 720p

A pi 3 can mix two 720p clips smoothly, but not a 1080p clip with another. Make 720p copies on r_e_c_u_r itself, or faster on a computer. Both put copies in a `720p` folder with `_720p` added to their names, never change originals, limit clips to 30 fps and add a keyframe every half second, which makes start points more exact.

### On r_e_c_u_r

In the browser, select a clip and press `FN` + `■`. If the clip is in a slot, r_e_c_u_r asks whether the slot should use the copy: `■` for yes, `<` or `>` for no. The slot keeps its start, end and speed. Press `FN` + `■` on the clip again to stop converting it.

`CONVERT_ALL` in the `system` settings converts every clip on the usb drive that is larger than 720p. Select it again to stop. It leaves the slots alone; press `FN` + `■` on a converted clip to use its copy.

- it only works while no clip is playing and the camera is off, as they need the same video hardware. Pause with `■`; it goes on by itself
- a 1 minute clip takes between 1 and 2 minutes on a pi 3. The browser shows the progress in the bottom line
- it converts H.264 up to 1080p. Larger clips and HEVC need a computer
- it is heavy work: with a weak power supply the pi can freeze. Use 5 V, 2.5 A

The code is in `data_centre/clip_converter.py`.

### On a computer

[utils/recur720](../utils/recur720) makes 720p copies on a computer that has `python3` and `ffmpeg`, and an ssh key for the pi:

```
recur720 --pi                convert the clips on the pi's usb drive
recur720 CLIP_OR_FOLDER...   convert clips on this computer, then copy them to the pi's usb drive
```

Clips that are small enough or already converted are skipped, so it is safe to run again.

It connects to `pi@raspberrypi.local`; set `RECUR_PI` to use another address.

## Video player backends

`VIDEOPLAYER_BACKEND`, in the `video` settings:

| backend | notes |
| --- | --- |
| `ofxomxplayer` | decodes on the graphics chip, so it is by far the lightest. No reverse playback |
| `ofvideoplayer` | uses about a whole cpu core for one 720p clip. Can play in reverse |

Both work with shaders, detour and random mix. The older `omxplayer` backend did not, and is no longer offered.

With `ofxomxplayer` the cpu is so idle that the pi also slows its graphics chip, and 1080p clips drop to about 22 fps. [dotfiles/recur-performance.service](../dotfiles/recur-performance.service) keeps it at full speed:

```
sudo cp ~/r_e_c_u_r/dotfiles/recur-performance.service /etc/systemd/system/
sudo systemctl enable --now recur-performance
```

To undo it: `sudo systemctl disable recur-performance`, then reboot.

## Tests

`python3 -m unittest discover tests` runs on any computer, no pi needed.

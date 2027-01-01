# 🎬 VIDEO LAB

**The complete r_e_c_u_r user guide.**

Every function of the r_e_c_u_r video sampler, with step-by-step procedures. Numbers on the pictures match the numbered steps.

## Conventions

| notation | meaning |
| --- | --- |
| **PRESS** | press the key and release it |
| **HOLD** | keep the key down during the next action |
| **CHECK** | confirm the result on the display |
| `FN` + `>` | hold `FN` and press `>` |

- ⭐ **TIP**: a shortcut or related function
- ❗ **NOTE**: a limitation, a destructive action, or a fix
- 🔧 **SETUP**: hardware, installation or safety requirements
- 🏁 **EXERCISE**: practice for the functions in that part

**Contents:** [1 · Overview](#part-1--overview) → [2 · Playback](#part-2--playback) → [3 · Slots](#part-3--slot-editing) → [4 · Speed](#part-4--playback-speed) → [5 · Resolution](#part-5--clip-resolution) → [6 · Sampler](#part-6--sampler-settings) → [7 · Capture](#part-7--capture) → [8 · Shaders](#part-8--shaders) → [9 · Feedback](#part-9--feedback-and-strobe) → [10 · Random mix](#part-10--random-mix) → [11 · LFOs](#part-11--lfo-modulation) → [12 · Plugins](#part-12--other-plugins) → [13 · Detour](#part-13--detour-frame-sampler) → [14 · Control](#part-14--external-control) → [15 · Settings](#part-15--video-and-system-settings) → [16 · Read-only card](#part-16--read-only-sd-card) → [Troubleshooting](#troubleshooting) → [Key reference](#key-reference)

Parts 1 to 5 cover basic operation. The other parts can be read in any order.

---

## PART 1 · Overview

![The r_e_c_u_r screen and its keys](images/keys.svg)

r_e_c_u_r is a video sampler for the Raspberry Pi. It triggers and loops video files, called **clips**. Each clip is loaded into a **slot**, numbered `0` to `9`. Ten slots form a **bank**.

### Start up

1. Copy video files to a USB drive and connect it.
2. Connect the video output to a display or projector.
3. Connect the power supply. The interface appears when the Pi has booted.

> ⭐ **SECONDARY FUNCTIONS**
> Most keys have a second function, reached by holding `FN`.

### Navigate the pages

1. **PRESS** `DSPLY` to go to the next page.
2. **HOLD** `FN` and **PRESS** `DSPLY` to go to the previous page.
3. **CHECK** the page name at the top right of the display.

> ⭐ **DIRECT PAGE ACCESS**
> **HOLD** `DSPLY` and **PRESS** a number to open a page by position: `0` is `SAMPLER`, `1` is `BROWSER`, `2` is `SETTINGS`.

### Load clips

1. Open the `BROWSER` page. It lists USB drives and the internal `Videos` folder.
2. **PRESS** `<` or `>` to move the selection. With `FN` it moves one screen at a time.
3. **PRESS** `■` to open a folder, or to load a file into the next empty slot.

> ❗ **SUPPORTED FILES**
> The browser lists `.mp4`, `.mkv`, `.mov` and `.avi` files. `.mp4` is recommended.

🏁 **EXERCISE: Load a bank**
- [ ] Open the `SAMPLER`, `BROWSER` and `SETTINGS` pages
- [ ] Load 4 clips into slots 0 to 3

---

## PART 2 · Playback

Playback is controlled from the `SAMPLER` page.

![The SAMPLER page with numbered keys](images/loop.svg)

### Trigger clips

**PRESS** a number key to load that slot into the next player. **PRESS** `→` to switch to it immediately. Otherwise it starts when the current clip ends, with the default settings. The status lines show the current player (`NOW`) and the queued player (`NEXT`).

**PRESS** `■` to pause or resume playback.

### Set loop points

1. **PRESS** `<` or `>` to seek backward or forward.
2. **PRESS** `[` to set the start point at the current position.
3. **PRESS** `]` to set the end point at the current position.
4. **HOLD** `FN` and **PRESS** `[` or `]` to clear the start or end point.

> ⭐ **SEEK TIME**
> `FN` + `3` decreases the seek time and `FN` + `4` increases it. The range is 0.5 to 120 seconds and the default is 5.

### Change banks

**HOLD** `FN` and **PRESS** `1` for the next bank or `0` for the previous bank.

> ❗ **`FN` + `2` CLEARS THE BANK**
> This empties all ten slots of the current bank and cannot be undone. The video files are not deleted.

🏁 **EXERCISE: Trigger and loop**
- [ ] Switch between 4 clips in time with a track
- [ ] Set a one-second loop within a clip

---

## PART 3 · Slot editing

Edit mode on the `SAMPLER` page moves, replaces and clears individual slots.

![The SAMPLER page in edit mode with numbered keys](images/slots.svg)

**Start editing:** on the `SAMPLER` page, **HOLD** `DSPLY` for half a second. The page name changes to `EDITING`. **PRESS** `DSPLY` to stop.

1. **PRESS** `<` or `>` to select a slot. The highlighted row is the selected slot.
2. **PRESS** `■` to pick up the clip, `<` or `>` to move it, and `■` again to place it.
3. **PRESS** `[` to replace the clip. The `BROWSER` opens; select a file to load it into this slot.
4. **PRESS** `]` to clear the slot.

> ❗ **`]` CANNOT BE UNDONE**
> The video file is not deleted, but the clip must be loaded into the slot again.

> ⭐ **CANCEL A REPLACEMENT**
> After pressing `[`, **PRESS** `DSPLY` to leave the browser without replacing the clip.

🏁 **EXERCISE: Reorder a bank**
- [ ] Move a clip to slot 0
- [ ] Replace a clip with another file

---

## PART 4 · Playback speed

The playback rate is set per slot, in steps of 0.25, and saved with the slot.

![The speed keys with numbered dots](images/speed.svg)

Start on the `SAMPLER` page with a clip playing.

1. **HOLD** `FN`.
2. **PRESS** `<` to decrease the rate.
3. **PRESS** `>` to increase the rate.

**CHECK** the rate in the message bar. `1` is normal speed, `0.5` is half speed, and the maximum is `3`.

> ⭐ **REVERSE PLAYBACK**
> Rates below 0 play in reverse, but only with the `ofvideoplayer` backend. Select it with `VIDEOPLAYER_BACKEND` in `SETTINGS`, `video`. It decodes less efficiently than the default, `ofxomxplayer`.

> ❗ **RATES AT OR BELOW 0**
> With `ofxomxplayer`, negative rates are ignored and rate 0 plays at about 0.06x. **HOLD** `FN` and **PRESS** `>` until the message bar shows `1`.

🏁 **EXERCISE: Change the rate**
- [ ] Play one clip at 0.25 and another at 3
- [ ] Trigger both slots again and check that each kept its rate

---

## PART 5 · Clip resolution

Higher resolutions need more decoding power. The `res` column on the `SAMPLER` and `BROWSER` pages shows the shorter side of each clip in pixels.

| value | meaning |
| --- | --- |
| `720` | Two 720p clips can be mixed at 30 fps on a Raspberry Pi 3. |
| `1080` | Plays on its own. Mixing it with another clip drops frames. |
| `..` | The resolution is still being read. |
| `?` | The resolution could not be read. |

### Convert clips to 720p

Use 720p clips for random mix, parallel playback and 2-input shaders. r_e_c_u_r can transcode larger clips with the hardware encoder.

1. **PRESS** `■` on the `SAMPLER` page to pause playback.
2. Open the `BROWSER` page and select the clip.
3. **HOLD** `FN` and **PRESS** `■` to start the conversion.
4. If the clip is in a slot, **PRESS** `■` to use the copy in that slot, or `<` to keep the original.

**CHECK** the progress in the bottom line of the `BROWSER`. The copy is saved in the `720p` folder on the same drive. The original is not changed, and the slot keeps its loop points and rate. `FN` + `■` on the same clip cancels the conversion.

> ⭐ **CONVERT THE WHOLE DRIVE**
> In `SETTINGS`, `system`, select `CONVERT_ALL` and **PRESS** `■`. Select it again to cancel. The slots are not changed.

> ❗ **CONVERSION PAUSES DURING PLAYBACK**
> Playback and capture use the same hardware. Conversion resumes when playback is paused. A 1-minute clip takes about 1 to 2 minutes.

> 🔧 **REQUIREMENTS**
> The source must be H.264, up to 1080p. For 4K or HEVC files, or large batches, [convert on a computer](slots_random_mix_and_720p.md#on-a-computer). Use a 5 V, 2.5 A power supply: conversion is a heavy load.

🏁 **EXERCISE: Check your clips**
- [ ] Find every clip in the bank that is larger than 720p
- [ ] Convert one of them and use the copy in its slot

---

## PART 6 · Sampler settings

The `sampler` settings define how clips are loaded, started and ended.

1. Open the `SETTINGS` page. Move the selection with `<` and `>`.
2. Select `sampler` and **PRESS** `■` to open it.
3. Select a setting and **PRESS** `■` to change its value.

| setting | function |
| --- | --- |
| `LOAD_NEXT` | the slot loaded next: the same slot (`now`), a `random` slot, or the `consecutive` slot |
| `LOAD_NEXT_FROM` | where `random` and `consecutive` pick from: `this bank`, the one on the screen, or `all banks` |
| `RAND_START_MODE` | `on`: playback starts at a random position |
| `FIXED_LENGTH_MODE` | `on`: every clip plays for a fixed duration |
| `FIXED_LENGTH` | the fixed duration. Select it, then **PRESS** `■` repeatedly to tap the tempo. `<` exits |
| `FIXED_LENGTH_MULTIPLY` | multiplies the fixed duration by 1, 2, 4, 8 or 16 |
| `ON_FINISH` | `switch`: start the next player when a clip ends. `nothing`: wait for a manual switch |
| `ON_LOAD` | `show` or `hide` a clip when it has loaded |
| `ON_START` | the state of a clip when it starts: playing or paused, shown or hidden |
| `ON_ACTION` | the function of `■`: play/pause, show/hide, or both |
| `ACTION_GATED` | `on`: `■` is momentary and reverts on release |
| `FUNC_GATED` | `on`: `FN` is momentary. `off`: `FN` latches for the next key press |
| `RESET_PLAYERS` | stops and unloads all players |

> ⭐ **PLAY THROUGH ALL BANKS**
> Set `LOAD_NEXT_FROM` to `all banks`. With `consecutive`, the last clip of a bank is followed by the first clip of the next loaded bank, and the last bank by the first one. With `random`, clips come from every bank. The bank on the screen does not change; the status line shows the bank and slot of each player.

### Parallel playback

In `seamless` mode one player runs while the other preloads the next clip. Set `LOOP_TYPE` to `parallel` to control both players independently:

- number key: load and start the slot in the selected player
- `FN` + `→`: select the other player. The status line is yellow for `NOW` and cyan for `NEXT`
- `→`: switch which player is visible
- `FN` + `■`: show or hide the selected player

Set `LOOP_TYPE` back to `seamless` for gapless playback.

🏁 **EXERCISE: Generative playback**
- [ ] Set `LOAD_NEXT` to `random` and `RAND_START_MODE` to `on`
- [ ] Turn on `FIXED_LENGTH_MODE` and tap in a tempo

---

## PART 7 · Capture

r_e_c_u_r can preview and record a live video input.

> 🔧 **CAPTURE DEVICE**
> Connect the device before powering on. In `SETTINGS`, `capture`, set `TYPE` to `piCamera`, `usb`, or `piCaptureSd1` for an analog capture board. Select its input with `PICAPTURE_INPUT`. Then set `DEVICE` to `enabled`.

![The camera keys with numbered dots](images/camera.svg)

1. **PRESS** `⦿` to start or stop the live preview.
2. **HOLD** `FN` and **PRESS** `⦿` to start or stop recording.

Wait until the `saving` status clears. The recording is then loaded into the next empty slot. The file is stored in the `recordings` folder, available in the `BROWSER`. With a [read-only SD card](#part-16--read-only-sd-card), recording needs a USB drive and the `recordings` folder is on that drive.

> ⭐ **SHADERS ON LIVE INPUT**
> Shaders also process the capture preview. See [Part 8](#part-8--shaders).

> ❗ **BLACK PREVIEW**
> Check the cable and the `TYPE` setting. A black Pi camera preview is a known issue with no confirmed cause. A USB camera is an alternative.

🏁 **EXERCISE: Sample a live source**
- [ ] Record 5 seconds from the camera
- [ ] Set loop points on the recording

---

## PART 8 · Shaders

A **shader** is a GLSL program that generates or processes video in real time on the GPU. The source clip is not changed.

### Load a shader

![The SHADERS page with numbered keys](images/shaders.svg)

Start a clip and open the `SHADERS` page.

1. **PRESS** `<` or `>` to move the selection and `■` to open or close a folder. Open `One video (effects)`, `Mirror + kaleidoscope`, `Kaleidoscopes` and select `kaleidoscope`.
2. **PRESS** `■` to load the shader.
3. **HOLD** `FN` and **PRESS** `6` to turn shader processing on or off. **CHECK** for `▶` in the header line.

> ❗ **NO VISIBLE CHANGE**
> Some shaders have little effect while their parameters are at 0. Raise a parameter.

### Adjust parameters

A shader has up to four parameters, `x0` to `x3`. The header line shows their values from `00` to `99`.

1. **PRESS** `■` on the loaded shader. The control mode changes to `SHADER_PARAM`.
2. **PRESS** `>` to increase the parameter or `<` to decrease it.
3. **PRESS** `]` for the next parameter or `[` for the previous one.
4. **PRESS** `■` to leave `SHADER_PARAM` mode.

**HOLD** `FN` and **PRESS** `<` or `>` to change how far one press moves a parameter, from 0.01 to 0.4.

> ⭐ **SHADER SPEED**
> With `X3_AS_SPEED` enabled in `SETTINGS`, `shader`, `x3` is the speed of the shader: `75` is normal, `99` is double, `50` is frozen, and below that it runs backward.

### Shader types

Shaders are grouped by the number of videos they use, then by effect. Each has a short description.

| folder | type |
| --- | --- |
| `No video (patterns)` | generators: create video without a source |
| `One video (effects)` | processors: transform one source |
| `Two videos (mix + key)` | mixers: combine two sources |
| `Not sorted` | your own shaders that have no group yet. Hidden when empty |
| `All by folder` | every shader, in the folders they are stored in |

### Shader banks

A shader bank holds ten shaders for direct access from the number keys.

**Enable it:** in `SETTINGS`, `shader`, set `USE_SHADER_BANK` to `enabled`.

**Fill it:** on the `SHADERS` page, select a shader, **HOLD** `FN` and **PRESS** `■`. It is assigned to the next empty slot.

**Use it:** open the `SHDR_BNK` page.

![The SHDR_BNK page with numbered keys](images/shader_bank.svg)

1. **PRESS** a number key to load the shader in that slot.
2. **PRESS** `■` to turn it on or off. The row is white when on and grey when off.
3. **PRESS** `[` or `]` to select a parameter.
4. **PRESS** `<` or `>` to change its value.

#### Edit a shader bank

Edit mode moves, replaces and clears single slots, as on the `SAMPLER` page.

![The SHDR_BNK page in edit mode with numbered keys](images/shader_bank_edit.svg)

**Start editing:** on the `SHDR_BNK` page, **HOLD** `DSPLY` for half a second. The page name changes to `EDITING`. **PRESS** `DSPLY` to stop.

1. **PRESS** `<` or `>` to select a slot. The highlighted row is the selected slot, and `>` marks the loaded shader.
2. **PRESS** `■` to pick up the shader, `<` or `>` to move it, and `■` again to place it.
3. **PRESS** `[` to replace the shader. The `SHADERS` page opens; select a shader and **PRESS** `■` to put it in this slot. **PRESS** `DSPLY` to cancel.
4. **PRESS** `]` to clear the slot. This cannot be undone.

The picture does not change while you edit: the loaded shader stays loaded. The number keys still load shaders.

> ❗ **`FN` + `2` CLEARS THE SHADER BANK**
> On the shader pages this empties the shader bank of the current layer and cannot be undone.

> ⭐ **SHADER LAYERS**
> Three layers, `0` to `2`, are processed in series. Each has its own shader bank. **HOLD** `FN` and **PRESS** `1` for the next layer or `0` for the previous one. The first number in the header line is the current layer.

> ⭐ **FREEZE A SHADER**
> On the `SHDR_BNK` page, `FN` + `■` freezes a time-based shader. Press it again to return to normal speed.

> ❗ **RANDOM MIX USES LAYER 0**
> While random mix runs, use layers 1 and 2 for your own shaders.

🏁 **EXERCISE: Build a shader chain**
- [ ] Assign 4 shaders to a shader bank
- [ ] Load `kaleidoscope` on layer 0 and `wobble` on layer 1, and turn both on
- [ ] Switch shaders in time with a track

---

## PART 9 · Feedback and strobe

### Feedback

**Feedback** routes the video output back into the shader chain as an input. This produces trails, echoes and tunnel patterns.

![The feedback keys with numbered dots](images/feedback.svg)

1. **HOLD** `FN`.
2. **PRESS** `8` to turn feedback on or off. **CHECK** for `FDBCK` in the bottom line.

> ⭐ **USE A 2-INPUT SHADER**
> Feedback needs a mixer shader to combine the source with the previous output. Load `luma_key` from `Two videos (mix + key)`, `Key` and adjust `x0`.

### Strobe

`STROBE_AMOUNT` in `SETTINGS`, `shader`, reduces the refresh rate of the output: the picture updates only every nth frame. `0` is off and `10` is the maximum.

> 🔧 **PHOTOSENSITIVE EPILEPSY**
> Flashing images and rapid cuts can trigger seizures. Warn the audience before using strobe or fast switching.

🏁 **EXERCISE: Feedback patch**
- [ ] Combine a clip with feedback through `luma_key.frag`
- [ ] Find the range of `x0` where the trails stay stable

---

## PART 10 · Random mix

`RandomMixPlugin` sequences random clips from the current bank, either one at a time or mixed in pairs.

### Enable plugins

1. In `SETTINGS`, select `system` and **PRESS** `■` to open it.
2. Set `USE_PLUGINS` to `enabled`.
3. Open the `PLUGINS` page, select `RandomMixPlugin` and **PRESS** `■`.
4. **PRESS** `DSPLY` until the `RND_MIX` page opens.

### Configure random mix

![The RND_MIX page with numbered keys](images/random_mix.svg)

The bank needs at least **two** clips, and one must be playing.

1. **PRESS** `<` or `>` to select a setting.
2. **PRESS** `■` to change its value.

| setting | function |
| --- | --- |
| `random mix` | turns random mix `on` or `off` |
| `mix this often` | the probability that a part is a two-clip mix |
| `shortest part` | the minimum planned duration of a part |
| `longest part` | the maximum planned duration of a part |
| `use ...` | includes or excludes a mix type |

> ⭐ **MANUAL OVERRIDE**
> **PRESS** a number key while random mix runs to queue that slot as the next clip.

> ❗ **STATUS MESSAGES**
> `waiting: needs 2 clips in this bank` means the bank has too few clips. `waiting for a clip to play` means playback has not started.

> ❗ **DROPPED FRAMES**
> Both players decode continuously, even while one clip is visible. Use 720p clips.

🏁 **EXERCISE: Automatic set**
- [ ] Run random mix on a bank of 10 clips
- [ ] Compare `mix this often` at `25%` and `100%`

---

## PART 11 · LFO modulation

An **LFO** (low-frequency oscillator) varies a parameter periodically. `LFOModulationPlugin` provides four, each with its own waveform, rate, depth and target.

**Enable it:** turn on `LFOModulationPlugin` on the `PLUGINS` page, then open the `LFOMODU` page.

![The LFOMODU page with numbered keys](images/lfo.svg)

This example modulates the opacity of the playing clip:

1. **HOLD** `FN`.
2. **PRESS** `[` once. **CHECK** that the target of LFO 0 is `clip opacity`.
3. Release `FN` and **PRESS** `■`. The status changes to `ACTIVE`.

**PRESS** `■` again to stop. Every modulated parameter returns to its own value.

### LFO controls

| keys | function |
| --- | --- |
| `<` or `>` | select an LFO |
| `[` or `]` | decrease or increase the depth |
| `FN` + `<` or `>` | decrease or increase the rate. Negative rates run in reverse |
| `FN` + `■` | next waveform: sine, inverse sine, double, saw, random steps, random smooth |
| `FN` + `[` or `]` | select the target |

> ⭐ **MODULATE A SHADER PARAMETER**
> Turn on a shader from [Part 8](#part-8--shaders) and set the target to `layer 0 x0`. Modulation is centred on the parameter's own value, so set that near `50` for the full range.

> ❗ **OPACITY DOES NOT CHANGE**
> Clip opacity needs a recent version of c_o_n_j_u_r: see [LFOs](slots_random_mix_and_720p.md#lfos). With older versions, load `fade.frag` and modulate its `x0`.

🏁 **EXERCISE: Modulation**
- [ ] Modulate clip opacity at two different rates
- [ ] Modulate `x0` and `x1` of a shader with separate LFOs

---

## PART 12 · Other plugins

Turn these on from the `PLUGINS` page. [Part 10](#part-10--random-mix) explains how to enable plugins.

### Shader presets: ShaderQuickPresetPlugin

Stores and recalls the complete shader state in 8 presets, on the `QUIKSHDR` page.

![The QUIKSHDR page with numbered keys](images/presets.svg)

1. **PRESS** `<` or `>` to select a preset.
2. **HOLD** `FN` and **PRESS** `■` to store the current shader state.
3. **PRESS** `0` to `7` to recall a preset.

`■` recalls the selected preset. `]` clears it and cannot be undone. In the status row, `=` is a stored preset and `_` is an empty one.

### Shader sequencer: ShaderSequencerPlugin

Changes the shader automatically, on the `SHDR_SEQ` page. Each slot of the [shader bank](#shader-banks) is one step with its own length.

![The SHDR_SEQ page with numbered keys](images/sequencer.svg)

1. Fill a shader bank and turn on `ShaderSequencerPlugin` on the `PLUGINS` page. Open the `SHDR_SEQ` page.
2. **PRESS** `<` or `>` to select a step.
3. **PRESS** `[` or `]` to make it shorter or longer: `skip`, 1 to 4 clips, or 2 to 60 seconds. A new step lasts 10 seconds.
4. **PRESS** `■` to start or stop. Starting also turns the shader on. `>` marks the step that is showing.

| keys | function |
| --- | --- |
| `FN` + `■` | play the steps `in order` or `random` |
| `FN` + `]` | save the current parameters and speed in the selected step |
| `FN` + `[` | forget the saved parameters of the selected step |
| `FN` + `<` or `>` | previous or next layer |
| `0` to `9` | jump to that step. The sequence goes on from there |

A step with saved parameters sets them each time it starts. The other steps leave the parameters as they are. LFOs and sound keep moving the same parameters of the layer through all steps, around the saved value.

Each layer has its own sequence, and they can run at the same time. To change the order of the steps, move the shaders in the [shader bank](#edit-a-shader-bank): length and saved parameters move along. Sequences are always stopped after a restart.

> ❗ **STEPS COUNTED IN CLIPS**
> A clip that repeats counts again. In `parallel` mode clips repeat without being counted, so use seconds there.

> ❗ **RANDOM MIX USES LAYER 0**
> While random mix runs, the sequence of layer 0 shows `waiting for RND_MIX`. Use layers 1 and 2.

### Audio-reactive modulation: SoundReactPlugin

Bass, mids and highs each move their own shader parameter. It needs a USB microphone or audio interface: the Raspberry Pi has no audio input.

![The SOUNDMOD page with numbered keys](images/sound.svg)

1. Connect the microphone, turn on `SoundReactPlugin` on the `PLUGINS` page and turn on a shader from [Part 8](#part-8--shaders).
2. Open the `SOUNDMOD` page. **CHECK** that it shows `mic: on`.
3. **PRESS** `■`. If no target is set, bass takes `x0`, mids `x1` and highs `x2` of the current shader layer.
4. **PRESS** `<` or `>` to select a band.
5. **PRESS** `[` or `]` to set how far it moves its parameter.

| keys | function |
| --- | --- |
| `■` | start or stop. Starting also looks for a microphone connected since |
| `<` or `>` | select bass, mids, highs or all (the overall level) |
| `[` or `]` | decrease or increase the depth |
| `FN` + `<` or `>` | decrease or increase the gain |
| `FN` + `[` or `]` | select the target |

Sound pushes a parameter up from its own value, so set that low for the full range. LFOs can move the same parameter: sound is added on top. The loudest sound of the last few seconds counts as full level, so the input adapts to quiet and loud rooms. `all` has no target until you choose one.

With a MIDI controller or OSC, the first two shader parameter controls set the gain and the threshold of the selected band, and the next four set the depths of bass, mids, highs and `all`.

> ❗ **SOUND HAS NO EFFECT**
> If `now` stays at `0%` while music plays, raise the microphone's own level with `alsamixer` on the Raspberry Pi. Half way suits a small USB microphone. To keep the level after a restart, run `sudo alsactl store`, and with a [read-only card](read_only_card.md) also `sudo recur-card save /var/lib/alsa/asound.state`.

### Plugin list

| plugin | function |
| --- | --- |
| `ShaderLoopRecordPlugin` | records and loops parameter automation in 8 clips. Page `LOOPREC`. Mapped by default on the Akai APC Key 25 and the Launchpad only |
| `MidiFeedbackAPCKey25Plugin`, `MidiFeedbackLaunchpadPlugin` | LED feedback for those two controllers |
| `WJSendPlugin` | controls Panasonic video mixers over a serial connection. Page `WJMXSEND` |
| `SerialSendPlugin` | sends serial commands to the veboard, an Arduino-based device |
| `ManipulatePlugin` | formulas, variables and chained actions in control mappings. Page `MANIPULA` |
| `MultiActionsPlugin` | runs several actions from one control |
| `TestPlugin` | example code for plugin developers |

🏁 **EXERCISE: Presets**
- [ ] Store 4 shader states and recall them in time with a track

---

## PART 13 · Detour frame sampler

**Detour** records video frames into memory and plays them back at variable speed, in either direction.

> ❗ **EXPERIMENTAL**
> Detour can crash the video engine. To recover, use `SETTINGS`, `system`, `RESTART_OPENFRAMEWORKS`. Control of speed, position and loop points needs a MIDI controller.

**Enable it:** in `SETTINGS`, `detour`, set `TRY_DEMO` to `enabled`. Open the `FRAMES` page with a clip playing.

![The FRAMES page with numbered keys](images/frames.svg)

1. **HOLD** `FN` and **PRESS** `7` to turn detour mode on or off.
2. **PRESS** `→` to start or stop recording frames.
3. **PRESS** `■` to start or stop playback of the recorded frames.

| MIDI slider | function |
| --- | --- |
| 1 | playback speed and direction. While paused, the frame position |
| 2 | start point |
| 3 | end point |

| keys | function |
| --- | --- |
| `0` to `3` | select one of four detours. They share memory for about 500 frames |
| `FN` + `0` or `1` | set the detour mix to 0 (live input) or 1 (recorded frames) |
| `[` or `]` | select the mix shader |
| `FN` + `→` | loop recording: overwrite existing frames instead of adding frames |
| `FN` + `2` | clear the current detour |

🏁 **EXERCISE: Frame sampling**
- [ ] Record a short movement and scrub through it while paused

---

## PART 14 · External control

### MIDI

1. Connect a MIDI controller to a USB port.
2. In `SETTINGS`, `user_input`, set `MIDI_INPUT` to `usb`. **CHECK** for the device name in the message bar.
3. Turn on a shader and move the sliders.

With the default mapping, for the Korg nanoKONTROL, sliders 1 to 4 control `x0` to `x3` on the current layer and sliders 5 to 8 control the next layer. Set `FIX_PARAM_OFFSET_LAYER` in `shader` to `enabled` to fix them to layers 0 and 1.

> ❗ **NO MIDI RESPONSE**
> Use `CYCLE_MIDI_PORT` to try the other ports. Match `MIDI_CHANNEL` to the controller. `MIDI_STATUS` shows the connection.

### Web remote

The web remote controls r_e_c_u_r from a browser on a phone, tablet or computer.

![The two pages of the web remote](images/remote.svg)

1. In `SETTINGS`, `user_input`, set `REMOTE_SERVER` to `enabled`. Wait a few seconds.
2. Set `OSC_INPUT` to `enabled`.
3. **PRESS** `■` on `SHOW_IP`. **CHECK** the address, for example `192.168.1.20:8080`.
4. Connect the other device to the same network. Open `http://` followed by that address in a browser.
5. Select `Keyboard` or `ShaderParams`.

- `Keyboard`: all keys of the r_e_c_u_r keypad
- `ShaderParams`: sliders for `x0` to `x3` on the current shader layer

> ⭐ **FN ON THE WEB REMOTE**
> `FN` latches. Press `FN`, press the other key, then press `FN` again to release it.

> ⭐ **ACCESS POINT**
> Set `ACCESS_POINT` to `enabled` to make the Pi host its own Wi-Fi network. Its name and password are set during installation.

> ❗ **THE PAGE DOES NOT LOAD OR RESPOND**
> `REMOTE_SERVER` is disabled at every restart, so enable it again. If the browser shows `404 not found`, open the address without a path after `8080`.

> 🔧 **INSTALLATION AND SECURITY**
> The server is a separate Node.js program, [r_e_m_o_t_e](https://github.com/guergana/r_e_m_o_t_e). The [setup notes](../dotfiles/README.md) cover its installation and the access point. It has no authentication: any device on the network can use every key, including shutdown. Use it only on a trusted network.

### Other inputs

| input | setup |
| --- | --- |
| OSC, for example TouchOSC | set `OSC_INPUT` to `enabled` and send to the address from `SHOW_IP`. The OSC addresses are in [DEFAULT_CONTROLS.txt](../DEFAULT_CONTROLS.txt) |
| mouse | set `MOUSE_INPUT` to `enabled`. The X and Y axes control `x0` and `x1` |
| analog, on the i_n_c_u_r board | set `ANALOG_INPUT` to `enabled` |
| serial MIDI (DIN) | set `MIDI_INPUT` to `serial` |
| computer keyboard | the letters `a` to `s` correspond to the keypad keys |

🏁 **EXERCISE: Remote control**
- [ ] Trigger clips and adjust shader parameters from a phone

---

## PART 15 · Video and system settings

### `video`

| setting | function |
| --- | --- |
| `VIDEOPLAYER_BACKEND` | the video decoder: `ofxomxplayer` (default, most efficient) or `ofvideoplayer` (supports reverse) |
| `HDMI_MODE` | the HDMI output mode. Try another mode if there is no picture or the signal drops out |
| `COMPOSITE_TYPE`, `COMPOSITE_RATIO`, `COMPOSITE_PROGRESSIVE` | the composite output: `PAL` or `NTSC`, aspect ratio, and progressive scan |

### `shader`

| setting | function |
| --- | --- |
| `USE_SHADER` | enables the shader and plugin pages |
| `SHADER_PARAM` | the parameter change per key press, 0.01 to 0.4 |
| `X3_AS_SPEED` | uses parameter `x3` to control the shader speed: 75 is normal, 50 is frozen |

### `detour`

| setting | function |
| --- | --- |
| `SHADER_POSITION` | processes shaders before detour (`input`) or after it (`output`) |
| `DELAY_MODE` | uses the detour buffer as a video delay. Experimental |

### `display`

| setting | function |
| --- | --- |
| `THEME` | the interface colours: `normal`, or `dark` with softer colours for a dark room. The backlight stays the same |

### `system`

| setting | function |
| --- | --- |
| `CONVERT_ALL` | converts every clip on the USB drive to 720p: see [Part 5](#part-5--clip-resolution) |
| `EJECT_USB_DRIVES` | unmounts USB drives. Use it before removing a drive |
| `CLEAR_MESSAGE_BAR` | clears the message bar |
| `RESTART_PROGRAM` | restarts r_e_c_u_r |
| `RESTART_OPENFRAMEWORKS` | restarts only the video engine, c_o_n_j_u_r |
| `REBOOT_PI` | reboots the Raspberry Pi after confirmation |
| `SHUTDOWN_PI` | shuts down immediately, without confirmation |
| `QUIT` | exits r_e_c_u_r |
| `UPDATE_CODE` | pulls the latest code with git and resets the saved settings. Needs a writable SD card: see [Part 16](#part-16--read-only-sd-card) |
| `DEV_MODE_RESET` | moves the interface to the HDMI output for development |

> ⭐ **SCREEN MIRROR**
> `FN` + `5` mirrors the video output on the built-in display. Press it again to return to the interface.

> ❗ **SHUT DOWN BEFORE REMOVING POWER**
> Removing power while the Pi runs can corrupt the SD card or the USB drive. A [read-only SD card](#part-16--read-only-sd-card) protects the card, but not the drive. **HOLD** `FN` and **PRESS** `9`, then **PRESS** `■` to confirm. Disconnect the power when shutdown is complete.

🏁 **EXERCISE: Full performance setup**
- [ ] Arrange a bank of 720p clips
- [ ] Store 4 shader presets
- [ ] Run random mix with one LFO on a layer 1 parameter
- [ ] Control the set from a MIDI controller or the web remote

---

## PART 16 · Read-only SD card

In read-only mode the SD card is locked, so a power loss is much less likely to corrupt it. Changes go to a layer in RAM, which is cleared at each restart. r_e_c_u_r unlocks the card for a moment to save banks, settings and presets.

| data | after a restart |
| --- | --- |
| Banks, settings, shader banks, plugin presets | kept. They are saved about a second after each change |
| Display and composite output settings | kept |
| Recordings, and 720p copies of clips on a USB drive | kept, on the USB drive |
| Code updates, new Wi-Fi networks, files copied to the SD card | **lost**, unless the card is unlocked first |
| Log files | lost |

> 🔧 **COMMAND LINE**
> The commands in this part run in a terminal on the Pi: over SSH, or with a keyboard. **PRESS** `Ctrl` + `Alt` + `F2` for a text console and `Ctrl` + `Alt` + `F7` to return to r_e_c_u_r.

### Install and lock

1. Run `~/r_e_c_u_r/dotfiles/read_only_card/install.sh` to install the commands. This is needed only once.
2. Run `sudo recur-card lock`, then `sudo reboot`.
3. Run `sudo recur-card status`. **CHECK** that the first line is `card: read only`.

> ⭐ **TRY IT ONCE FIRST**
> The [read-only card notes](read_only_card.md#install) describe a one-time trial. If the Pi does not start correctly, disconnect and reconnect the power: it then starts with a writable card.

### Unlock for changes

1. Run `sudo recur-card unlock`, then `sudo reboot`.
2. Make the changes: update the code, add a Wi-Fi network, or copy files to the card.
3. Run `sudo recur-card lock`, then `sudo reboot`.

> ❗ **LIMITATIONS**
> Without a USB drive, recording shows `insert a usb drive to record`. Clips stored on the SD card can't be converted to 720p. `UPDATE_CODE` shows `card is read only: unlock to update`.

> ❗ **THE USB DRIVE IS STILL WRITABLE**
> Shut down with `FN` + `9` before disconnecting the power or the drive.

🏁 **EXERCISE: Verify read-only mode**
- [ ] Lock the card and check its status
- [ ] Load a clip into a slot, restart, and check that it is still there
- [ ] Record a clip and find it on the USB drive

---

## Troubleshooting

| symptom | solution |
| --- | --- |
| Unexpected key function | The bottom line is yellow when `FN` is active. Release it, or press it again if it is latched |
| Wrong playback speed | On `SAMPLER`, `FN` + `<` or `>` until the rate is `1` |
| Random mix keeps running | On `RND_MIX`, select `random mix` and **PRESS** `■` |
| Layer 0 shader is inactive during random mix | Random mix uses layer 0 and restores your shader when it stops. Use layer 1 or 2 |
| Shader has no effect | **CHECK** for `▶` in the header line of `SHADERS`. If it is missing, `FN` + `6`. Then raise a parameter |
| No `SHDR_BNK` page | Enable `USE_SHADER_BANK` in `SETTINGS`, `shader` |
| No `PLUGINS` page | Enable `USE_PLUGINS` in `system` and `USE_SHADER` in `shader` |
| The display shows video instead of the interface | `FN` + `5` turns off screen mirror |
| `insert a usb drive to record` | The SD card is read-only. Connect a USB drive: see [Part 16](#part-16--read-only-sd-card) |
| Copied files or updates are gone after a restart | The SD card is read-only. Unlock it first: see [Part 16](#part-16--read-only-sd-card) |
| The Pi does not start after locking the card | [Unlock it on a computer](read_only_card.md#if-the-pi-does-not-start) |
| Conversion does not progress | Pause playback and stop the capture preview |
| Web remote does not respond | Enable `REMOTE_SERVER` again, and check `OSC_INPUT` |
| Video output is frozen but the interface responds | `SETTINGS`, `system`, `RESTART_OPENFRAMEWORKS` |
| r_e_c_u_r is unstable | `SETTINGS`, `system`, `RESTART_PROGRAM`. If that fails, `REBOOT_PI`: `■` confirms, `<` or `>` cancels |

---

## Key reference

| page | `<` `>` | `■` | `[` | `]` |
| --- | --- | --- | --- | --- |
| `SAMPLER` | seek | play, pause | set start | set end |
| `BROWSER` | select | open, load | | |
| `SAMPLER`, editing | select or move | pick up, place | replace | clear |
| `RND_MIX` | select setting | change value | | |
| `SHADERS` | select | open, load, edit parameters | | |
| `SHDR_BNK` | parameter value | shader on, off | previous parameter | next parameter |
| `SHDR_BNK`, editing | select or move | pick up, place | replace | clear |
| `SHDR_SEQ` | select step | start, stop | shorter step | longer step |
| `SHDR_MOD` | select layer | | previous slot | next slot |
| `QUIKSHDR` | select preset | recall | | clear |
| `FRAMES` | | play, pause | previous mix shader | next mix shader |
| `LFOMODU` | select LFO | start, stop | decrease depth | increase depth |

| with `FN` | function |
| --- | --- |
| `<` `>` on `SAMPLER` | decrease, increase playback rate |
| `[` `]` on `SAMPLER` | clear start, end point |
| `■` on `SAMPLER` | show or hide the clip |
| `■` on `BROWSER` | convert the clip to 720p, or cancel |
| `<` `>` on `LFOMODU` | decrease, increase LFO rate |
| `[` `]` on `LFOMODU` | select LFO target |
| `■` on `LFOMODU` | next waveform |
| `■` on `SHADERS` | assign shader to the shader bank |
| `<` `>` on `SHDR_BNK` | decrease, increase the step of a parameter |
| `■` on `SHDR_BNK` | freeze or resume the shader |
| `■` on `QUIKSHDR` | store preset |
| `■` on `SHDR_SEQ` | steps in order or random |
| `[` `]` on `SHDR_SEQ` | forget, save the parameters of a step |
| `<` `>` on `SHDR_SEQ` | previous, next layer |
| `→` | select the other player. On `FRAMES`: loop recording |
| `⦿` | start, stop recording |
| `DSPLY` | previous page |
| `0` `1` | previous, next bank. On the shader pages: previous, next layer |
| `2` | clear the bank. Cannot be undone |
| `3` `4` | decrease, increase seek time |
| `5` | screen mirror on, off |
| `6` | shaders on, off |
| `7` | detour mode on, off |
| `8` | feedback on, off |
| `9` | shut down, with confirmation |

**Further reading:** [Slots page, random mix, and 720p clips](slots_random_mix_and_720p.md) covers slots, speed, random mix, LFOs and conversion in detail. [ACTIONS.md](../ACTIONS.md) lists every action that can be mapped to a control.

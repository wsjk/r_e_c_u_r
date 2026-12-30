# what's new in this fork

these pages describe [wsjk/r_e_c_u_r](https://github.com/wsjk/r_e_c_u_r), a fork of [cyberboy666/r_e_c_u_r](https://github.com/cyberboy666/r_e_c_u_r). they started as a copy of the original wiki.

## added to r_e_c_u_r

| feature | what it does | read more |
| --- | --- | --- |
| `SLOTS` page | move, replace or clear one sampler slot | [operating guide](operate_docs.md#slots-display-mode) |
| random mix plugin | plays random clips from the bank, alone or two mixed | [Plugins](Plugins.md#randommixplugin) |
| LFOs that move more | four LFOs, each with its own wave and speed, for shader params, shader speed, detour mix and clip opacity | [Plugins](Plugins.md#lfomodulation) |
| `res` column | shows how heavy a clip is in the browser and sampler | [operating guide](operate_docs.md#clip-resolutions-and-720p) |
| `recur720` | makes 720p copies of clips, which a pi 3 can mix smoothly | [operating guide](operate_docs.md#clip-resolutions-and-720p) |
| clip speed on the keypad | `FN + <` and `FN + >`, in steps of 0.25 | [operating guide](operate_docs.md#clip-speed) |
| `fade.frag` | a `1-input` shader that fades the picture to black | [Plugins](Plugins.md#lfomodulation) |
| `REBOOT_PI` | reboots from the _system_ settings | [operating guide](operate_docs.md#system) |
| full speed service | keeps the graphics chip at full speed | [operating guide](operate_docs.md#clip-resolutions-and-720p) |

## changed

- `FN + <` and `FN + >` used to change the seek time. that is now `FN + 3` and `FN + 4` on the keypad
- the default midi map also has the params of shader layers 0 and 1 on cc 120-127, next to cc 0-7. see [default midi mapping](default_midi_mappling.md)
- the old `omxplayer` backend is no longer offered. saved settings that use it switch to another backend

## in c_o_n_j_u_r, the video player

these need the [c_o_n_j_u_r fork](https://github.com/wsjk/c_o_n_j_u_r) too, built on the pi:

- `ofxomxplayer` clips stay on the graphics chip, which leaves the cpu almost idle
- clips with `ofxomxplayer` now reach their end and loop on time, and no longer freeze when they start after their last keyframe
- `ofxomxplayer` plays at every 0.25 speed step up to 3x
- clips can be partly see-through, which the LFO clip opacity target needs

see [updating firmware](updating_firmware.md) for how to get both.

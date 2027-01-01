#!/usr/bin/env python3
"""Draws the pictures in docs/video_lab.md: the screen, the keypad and numbered dots. Run it to write the .svg files again."""
import os
from html import escape

KEYS = [('<', '', 0, 0), ('>', '', 1, 0), ('■', '', 2, 0), ('→', '', 3, 0),
        ('[', 'clr [', 0, 1), (']', 'clr ]', 1, 1), ('⦿', 'rec', 2, 1), ('dsply', '', 3, 1), ('fn', '', 4, 1),
        ('0', 'prv bnk', 0, 2), ('1', 'nxt bnk', 1, 2), ('2', 'clr bnk', 2, 2), ('3', '', 3, 2), ('4', '', 4, 2),
        ('5', 'mirror', 0, 3), ('6', 'shader', 1, 3), ('7', 'frames', 2, 3), ('8', 'feedbck', 3, 3), ('9', 'shutdwn', 4, 3)]
COLOURS = {'<': '#ff4b4b', '>': '#ff4b4b', '■': '#ff4b4b', '→': '#1fe0f5', 'dsply': '#ff5cf4', 'fn': '#ffe600'}
MONO = "font-family='Menlo,DejaVu Sans Mono,Consolas,monospace'"
SANS = "font-family='Verdana,DejaVu Sans,sans-serif'"
KEYPAD_X, KEYPAD_Y, PITCH, KEY = 590, 40, 82, 70
ROW = 21

SLOTS = """0-slot name              length start end   res
> 0    beach             00:12              720
  1    city              00:10              720
  2    dog               00:31             1080
  3    robot             00:08              720
  4
  5
  6
  7
  8
  9"""
SAMPLER = SLOTS.replace('> 0', '  0')
SLOTS = SLOTS.replace('name              length', 'move / replace / clear  ')
LOOP = SAMPLER.replace('00:12              720', '00:12 00:03 00:07  720')
PRESETS = """ShaderQuickPresetPluginSelected: [/#==____]
Showing stored preset slot 1"""
FRAMES = """        SETTING                 VALUE
          DETOUR_ACTIVE True
         current_detour 0
             is_playing True
           is_recording False
            record_loop False
            detour_size 180
           detour_speed 0.5
            memory_full False
             mix_shader luma_key.frag
|--[---------------*-----------------]--------|"""
RANDOM = """now: blend
random mix              on
mix this often          50%
shortest part           5s
longest part            20s
use blend               yes
use wipe                yes
use luma key            yes
use chroma key          yes
use add                 yes"""
SHADERS = """0»▄▶:1  kaleidoscope.fra x0:30x1:00x2:00x3:00
No video (patterns)|
One video (effects)/
  Color|
  Light + blur|
  Mirror + kaleidoscope/
    Mirrors|
    Kaleidoscopes/
      kaleidoscope       kaleidoscope       1in
    Triangles + tiles|
  Tunnel + spiral|"""
SHADER_BANK = """  0 »▄ name        type  x0:30x1:00x2:00x3:00
  0    kaleidoscope      -
  1    mirror            -
  2    wobble            -
  3    hsv_control       -
  4                      -
  5                      -
  6                      -
  7                      -
  8                      -
  9                      -"""
SHADER_BANK_EDIT = """  0    move / replace / clear
> 0    kaleidoscope      -
  1    mirror            -
  2    wobble            -
  3    hsv_control       -
  4                      -
  5                      -
  6                      -
  7                      -
  8                      -
  9                      -"""
SEQUENCER = """layer 0   in order    running
  0  kaleidoscope         10 s     knobs saved
> 1  mirror               5 s
  2  wobble               2 clips
  3  hsv_control          skip
  4
  5
  6
  7
  8
  9"""
LFO = """LFOs are ACTIVE
<> lfo   [] swing   ■ start/stop
*0 clip opacity         sine
   swing 100%█ speed   50%›▂ out  95%▇
 1 nothing              double
   swing 100%█ speed   50%›▂ out  91%▇
 2 nothing              inverse sine
   swing 100%█ speed   50%›▂ out   5%_
 3 nothing              saw
   swing 100%█ speed   50%›▂ out  82%▆
FN+ <> speed   [] what it moves   ■ wave"""
SOUND = """sound is ACTIVE      mic: on
<> band   [] swing   ■ start/stop
*bass  layer 0 x0
   swing 100%█ gain 100%▄ now  82%▆
 mids  layer 0 x1
   swing 100%█ gain 100%▄ now  54%▄
 highs layer 0 x2
   swing 100%█ gain 100%▄ now  36%▂
 all   nothing
   swing 100%█ gain 100%▄ now  71%▅
FN+ <> gain   [] what it moves"""

# file name: title, screen, highlighted row, bottom line, colour, {key: number on its dot}
PICTURES = {
    'keys': ('SAMPLER', SAMPLER, 0, 'CONTROL: PLAYER', '#3d7bf5', {}),
    'slots': ('EDITING', SLOTS, 2, '■ : move   [ : replace   ] : clear', '#f27437', {'<': 1, '>': 1, '■': 2, '[': 3, ']': 4}),
    'loop': ('SAMPLER', LOOP, 0, 'CONTROL: PLAYER', '#ea4c74', {'<': 1, '>': 1, '[': 2, ']': 3, 'fn': 4}),
    'camera': ('SAMPLER', SAMPLER, 0, 'CONTROL: PLAYER', '#d9480f', {'⦿': 1, 'fn': 2}),
    'feedback': ('SHADERS', SHADERS, 7, 'CONTROL: NAV_SHADERS     FDBCK', '#b8860b', {'fn': 1, '8': 2}),
    'presets': ('QUIKSHDR', PRESETS, None, "CONTROL: ['NAV_QKSH', 'PLAY_SHADER']", '#5b5bd6',
                {'<': 1, '>': 1, 'fn': 2, '■': 2, '0': 3, '1': 3, '2': 3, '3': 3, '4': 3, '5': 3, '6': 3, '7': 3}),
    'frames': ('FRAMES', FRAMES, None, 'CONTROL: NAV_DETOUR', '#c2255c', {'fn': 1, '7': 1, '→': 2, '■': 3}),
    'speed': ('SAMPLER', SAMPLER, 0, 'changing rate to 1.25', '#3fa7dc', {'fn': 1, '<': 2, '>': 3}),
    'random_mix': ('RND_MIX', RANDOM, 2, 'CONTROL: NAV_RMIX', '#9b59f0', {'<': 1, '>': 1, '■': 2}),
    'shaders': ('SHADERS', SHADERS, 7, 'CONTROL: NAV_SHADERS', '#0c938b', {'<': 1, '>': 1, '■': 2, 'fn': 3, '6': 3}),
    'shader_bank': ('SHDR_BNK', SHADER_BANK, 0, 'CONTROL: PLAY_SHADER', '#0c938b',
                    {'0': 1, '1': 1, '2': 1, '3': 1, '■': 2, '[': 3, ']': 3, '<': 4, '>': 4}),
    'shader_bank_edit': ('EDITING', SHADER_BANK_EDIT, 2, '■ : move   [ : replace   ] : clear', '#0c938b',
                         {'<': 1, '>': 1, '■': 2, '[': 3, ']': 4}),
    'sequencer': ('SHDR_SEQ', SEQUENCER, 2, "CONTROL: ['NAV_SSEQ', 'PLAY_SHADER']", '#0c938b',
                  {'<': 2, '>': 2, '[': 3, ']': 3, '■': 4}),
    'lfo': ('LFOMODU', LFO, None, 'CONTROL: NAV_LFO', '#3fae6a', {'fn': 1, '[': 2, '■': 3}),
    'sound': ('SOUNDMOD', SOUND, None, 'CONTROL: NAV_SND', '#e8590c', {'■': 3, '<': 4, '>': 4, '[': 5, ']': 5}),
}


def key_box(name, column, row):
    width = KEY + PITCH if name == '→' else KEY
    return KEYPAD_X + column * PITCH, KEYPAD_Y + row * PITCH, width


def draw(title, screen, selected, bottom, colour, dots):
    out = ["<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 1020 390'>",
           "<rect x='2' y='2' width='1016' height='386' rx='22' fill='#eef0f5' stroke='#23242b' stroke-width='3'/>",
           "<rect x='24' y='24' width='536' height='342' rx='14' fill='#08080f'/>",
           "<text x='540' y='52' text-anchor='end' font-size='17' font-weight='bold' fill='#ff5cf4' {}>{}</text>".format(MONO, title)]
    for i, line in enumerate(screen.split('\n')):
        y = 78 + i * ROW
        is_selected = selected is not None and i == selected + 1
        if is_selected:
            out.append("<rect x='34' y='{}' width='516' height='{}' fill='#fff'/>".format(y - 16, ROW))
        out.append("<text x='38' y='{}' font-size='16.5' textLength='{:.0f}' lengthAdjust='spacingAndGlyphs' xml:space='preserve' fill='{}' {}>{}</text>".format(
            y, len(line) * 10.4, '#08080f' if is_selected else '#e8e8ee', MONO, escape(line)))
    out.append("<rect x='34' y='324' width='516' height='28' fill='{}'/>".format('#2747e8' if 'rate' in bottom else '#1b1c26'))
    out.append("<text x='292' y='344' text-anchor='middle' font-size='16' fill='{}' xml:space='preserve' {}>{}</text>".format(
        '#fff' if 'rate' in bottom else '#ff6b6b', MONO, escape(bottom)))
    for name, small, column, row in KEYS:
        x, y, width = key_box(name, column, row)
        ring = colour if name in dots else '#444b4d'
        out.append("<rect x='{}' y='{}' width='{}' height='{}' rx='11' fill='#101018' stroke='{}' stroke-width='{}'/>".format(
            x, y, width, KEY, ring, 6 if name in dots else 4))
        middle = x + width / 2
        out.append("<text x='{}' y='{}' text-anchor='middle' font-size='{}' font-weight='bold' fill='{}' {}>{}</text>".format(
            middle, y + (38 if small else 44), 19 if name == 'dsply' else 26, COLOURS.get(name, '#e8e8ee'), SANS, escape(name)))
        if small:
            out.append("<text x='{}' y='{}' text-anchor='middle' font-size='11.5' fill='#b9bcc6' {}>{}</text>".format(middle, y + 58, SANS, escape(small)))
    for name, small, column, row in KEYS:
        if name in dots:
            x, y, width = key_box(name, column, row)
            out.append("<circle cx='{0}' cy='{1}' r='15' fill='{2}' stroke='#fff' stroke-width='3'/>".format(x + width - 3, y + 3, colour))
            out.append("<text x='{}' y='{}' text-anchor='middle' font-size='16' font-weight='bold' fill='#fff' {}>{}</text>".format(
                x + width - 3, y + 9, SANS, dots[name]))
    return '\n'.join(out + ['</svg>', ''])


def draw_remote():
    """The two pages of the web remote, on two phones."""
    out = ["<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 1020 470'>"]
    for x, title in ((215, 'Keyboard'), (555, 'ShaderParams')):
        out.append("<rect x='{}' y='6' width='250' height='424' rx='30' fill='#08080f' stroke='#444b4d' stroke-width='7'/>".format(x))
        out.append("<text x='{}' y='458' text-anchor='middle' font-size='19' font-weight='bold' fill='#23242b' {}>{}</text>".format(x + 125, SANS, title))
    for name, small, column, row in KEYS:
        width = 86 if name == '→' else 38
        x, y = 229 + column * 45, 110 + row * 58
        out.append("<rect x='{}' y='{}' width='{}' height='48' rx='7' fill='#16161f' stroke='#444b4d' stroke-width='2'/>".format(x, y, width - 2))
        out.append("<text x='{}' y='{}' text-anchor='middle' font-size='{}' font-weight='bold' fill='{}' {}>{}</text>".format(
            x + width / 2 - 1, y + 30, 10 if name == 'dsply' else 17, COLOURS.get(name, '#e8e8ee'), SANS, escape(name)))
    out.append("<text x='680' y='70' text-anchor='middle' font-size='17' font-weight='bold' fill='#e8e8ee' {}>ShaderParams</text>".format(SANS))
    for i, value in enumerate((0.6, 0.25, 0.8, 0.45)):
        x, y = 599 + i * 54, 380 - value * 270
        out.append("<rect x='{}' y='110' width='8' height='270' rx='4' fill='#ccc'/>".format(x - 4))
        out.append("<rect x='{}' y='{}' width='8' height='{}' rx='4' fill='#ffe600'/>".format(x - 4, y, 380 - y))
        out.append("<circle cx='{}' cy='{}' r='20' fill='#808080'/><rect x='{}' y='{}' width='14' height='5' fill='#ccc'/>".format(x, y, x - 7, y - 2))
    return '\n'.join(out + ['</svg>', ''])


if __name__ == '__main__':
    for file_name, picture in PICTURES.items():
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), file_name + '.svg'), 'w', encoding='utf-8') as f:
            f.write(draw(*picture))
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'remote.svg'), 'w', encoding='utf-8') as f:
        f.write(draw_remote())

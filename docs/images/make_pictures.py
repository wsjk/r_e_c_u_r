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

# file name: title, screen, highlighted row, bottom line, colour, {key: number on its dot}
PICTURES = {
    'keys': ('SAMPLER', SAMPLER, 0, 'CONTROL: PLAYER', '#3d7bf5', {}),
    'slots': ('SLOTS', SLOTS, 2, '■ : move   [ : replace   ] : clear', '#f27437', {'<': 1, '>': 1, '■': 2, '[': 3, ']': 4}),
    'speed': ('SAMPLER', SAMPLER, 0, 'changing rate to 1.25', '#3fa7dc', {'fn': 1, '<': 2, '>': 3}),
    'random_mix': ('RND_MIX', RANDOM, 2, 'CONTROL: NAV_RMIX', '#9b59f0', {'<': 1, '>': 1, '■': 2}),
    'lfo': ('LFOMODU', LFO, None, 'CONTROL: NAV_LFO', '#3fae6a', {'fn': 1, '[': 2, '■': 3}),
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


if __name__ == '__main__':
    for file_name, picture in PICTURES.items():
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), file_name + '.svg'), 'w', encoding='utf-8') as f:
            f.write(draw(*picture))

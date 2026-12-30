#!/usr/bin/env python3
"""Makes video_lab.html and video_lab.pdf from video_lab.md. Edit the .md, then run this again.

The PDF needs Google Chrome or Chromium; set CHROME to its path if it is not found. This knows only the markdown that video_lab.md uses.
"""
import os
import re
import shutil
import subprocess
import tempfile
from html import escape

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = 'https://github.com/wsjk/r_e_c_u_r/blob/master/docs/'
COLOURS = ['#3d7bf5', '#ea4c74', '#f27437', '#2f97cf', '#7a5c3e', '#4a6fa5', '#d9480f', '#0c938b',
           '#b8860b', '#9b59f0', '#2f9c5a', '#5b5bd6', '#c2255c', '#2b8a3e', '#495057', '#087f8c']  # one for each part
BOXES = {'⭐': 'tip', '❗': 'oops', '🔧': 'help'}
CSS = """
@page { size: A4; margin: 13mm 14mm 16mm; @bottom-center { content: counter(page); font: bold 10pt Verdana, sans-serif; color: #888 } }
@page cover { margin: 0; @bottom-center { content: none } }
* { box-sizing: border-box; -webkit-print-color-adjust: exact; print-color-adjust: exact }
body { margin: 0; background: #e9ebf1; color: #22232b; font: 17px/1.5 Poppins, Verdana, 'DejaVu Sans', sans-serif }
h1, h2, h3, .part, .mission b, .box b:first-child { font-family: 'Arial Rounded MT Bold', 'Baloo 2', Nunito, Verdana, sans-serif }
section { max-width: 860px; margin: 28px auto; padding: 0 44px 34px; background: #fff; border-radius: 18px; overflow: hidden }
.part { margin: 0 -44px 26px; padding: 9px 44px; background: var(--c); color: #fff; font-size: 14px; letter-spacing: 1px }
h2 { margin: 0 0 18px; font-size: 38px; line-height: 1.15 }
h2::after { content: ''; display: block; width: 90px; height: 9px; margin-top: 12px; border-radius: 5px; background: var(--c) }
h3 { margin: 26px 0 8px; font-size: 23px }
a { color: var(--c) }
svg { display: block; width: 100%; height: auto; margin: 18px 0 }
code { padding: 1px 7px; border-radius: 6px; background: #2d2e36; color: #fff; font: bold .84em Menlo, 'DejaVu Sans Mono', Consolas, monospace; white-space: nowrap }
.do { padding: 1px 9px; border: 2px solid #ea4c74; border-radius: 99px; color: #d6335d; font-size: .76em; font-weight: bold; letter-spacing: .5px }
ol { margin: 16px 0; padding: 0; list-style: none; counter-reset: step }
ol li { position: relative; min-height: 34px; margin: 11px 0; padding: 3px 0 0 48px; counter-increment: step }
ol li::before { content: counter(step); position: absolute; left: 0; top: 0; width: 34px; height: 34px; border-radius: 50%; background: var(--c); color: #fff; font: bold 17px/34px Verdana, sans-serif; text-align: center }
table { width: 100%; margin: 16px 0; border-collapse: collapse; font-size: 16px }
th { padding: 8px 10px; background: var(--c); color: #fff; text-align: left }
td { padding: 8px 10px; border-bottom: 1px solid #d9dce5; vertical-align: top }
.box { margin: 16px 0; padding: 13px 20px; border: 2px solid; border-radius: 16px }
.box p { margin: 0 } .box b:first-child { display: block }
.tip { border-color: #3d7bf5; background: #eaf1ff } .tip b:first-child { color: #2257c5 }
.oops { border-color: #ea4c74; background: #fff0f3 } .oops b:first-child { color: #c52b52 }
.help { border-color: #2f9c5a; background: #ebf8f0 } .help b:first-child { color: #22763f }
.mission { margin: 20px 0 0; padding: 14px 20px; border: 3px dashed #e0a100; border-radius: 16px; background: #fff9e3 }
.mission ul { margin: 8px 0 0; padding: 0; list-style: none } .mission li { margin: 6px 0 }
.mission li::before { content: ''; display: inline-block; width: 17px; height: 17px; margin-right: 11px; border: 2px solid #22232b; border-radius: 4px; vertical-align: -3px }
.cover { padding: 90px 44px; background: #0d0e13; color: #fff; text-align: center }
.cover h1 { margin: 0; font-size: 84px; line-height: 1.1 } .cover p { font-size: 21px } .cover svg { margin: 50px 0 }
@media (max-width: 640px) { section { margin: 0; padding: 0 18px 28px; border-radius: 0 } .part { margin: 0 -18px 20px; padding: 9px 18px }
  .cover { padding: 50px 18px } .cover h1 { font-size: 52px } h2 { font-size: 30px } code { white-space: normal } td, th { padding: 6px } }
@media print {
  body { background: #fff; font-size: 11pt; line-height: 1.4 } table { font-size: 10.5pt }
  p, svg, ol, table, .box, .mission { margin: 10px 0 } ol li { margin: 6px 0 } .box, .mission { padding: 9px 16px }
  section { max-width: none; margin: 0; padding: 0; border-radius: 0; overflow: visible; break-before: page }
  .part { margin: 0 0 14px; padding: 6px 16px; border-radius: 9px }
  .cover p { margin: 24px 0 } .cover { page: cover; height: 296mm; padding: 38mm 16mm; break-before: auto }
  svg, .box, .mission, table, ol { break-inside: avoid } h2, h3 { break-after: avoid }
}
"""


def inline(text):
    codes = []

    def keep(match):
        codes.append('<code>{}</code>'.format(escape(match.group(1))))
        return '\0{}\0'.format(len(codes) - 1)

    def link(match):
        target = match.group(2)
        return '<a href="{}">{}</a>'.format(target if target.startswith(('#', 'http')) else REPO.replace('docs/', '') + target[3:] if target.startswith('../') else REPO + target, match.group(1))

    text = escape(re.sub(r'`([^`]+)`', keep, text), quote=False)
    text = re.sub(r'\[([^\]]+)\]\(([^)]+)\)', link, text)
    text = re.sub(r'\*\*(PRESS|HOLD|CHECK)(:?)\*\*', r'<span class="do">\1</span>\2', text)
    text = re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', text)
    return re.sub('\0(\\d+)\0', lambda m: codes[int(m.group(1))], text)


def slug(heading):  # the same anchors as github
    return re.sub(r'[^\w\- ]', '', heading.lower()).replace(' ', '-')


def table(lines):
    rows = [[inline(cell.strip()) for cell in line.strip().strip('|').split('|')] for line in lines if not re.match(r'\| ?---', line)]
    rows = [row + [''] * (len(rows[0]) - len(row)) for row in rows]
    html = '<tr>{}</tr>'.format(''.join('<th>{}</th>'.format(c) for c in rows[0]))
    return '<table>{}</table>'.format(html + ''.join('<tr>{}</tr>'.format(''.join('<td>{}</td>'.format(c) for c in row)) for row in rows[1:]))


def picture(alt, path):
    with open(os.path.join(HERE, path), encoding='utf-8') as f:
        return f.read().strip().replace('<svg ', '<svg role="img" aria-label="{}" '.format(escape(alt)), 1)


def blocks(text):
    html = []
    for block in re.split(r'\n\s*\n', text.strip()):
        lines = block.split('\n')
        image = re.match(r'!\[(.*)\]\((.*)\)$', block)
        if image:
            html.append(picture(*image.groups()))
        elif block.startswith('### '):
            html.append('<h3>{}</h3>'.format(inline(block[4:])))
        elif block.startswith('|'):
            html.append(table(lines))
        elif block.startswith('> '):
            body = ' '.join(line[2:] for line in lines)
            html.append('<div class="box {}"><p>{}</p></div>'.format(BOXES[body[0]], inline(re.sub(r'^(\S+) \*\*', r'**\1 ', body))))
        elif block.startswith('🏁'):
            html.append('<div class="mission">{}<ul>{}</ul></div>'.format(inline(lines[0]), ''.join('<li>{}</li>'.format(inline(i[6:])) for i in lines[1:])))
        elif block.startswith('- '):
            html.append('<ul>{}</ul>'.format(''.join('<li>{}</li>'.format(inline(line[2:])) for line in lines)))
        elif block.startswith('1. '):
            html.append('<ol>{}</ol>'.format(''.join('<li><div>{}</div></li>'.format(inline(line.split('. ', 1)[1])) for line in lines)))
        else:
            html.append('<p>{}</p>'.format(inline(' '.join(lines))))
    return '\n'.join(html)


def make_html(markdown):
    intro, *sections = re.split(r'^## ', markdown.replace('\n---\n', '\n'), flags=re.M)
    title, intro = intro.strip().split('\n', 1)
    title = title.lstrip('# ')
    first, rest = intro.strip().split('\n\n', 1)
    html = ['<section class="cover"><h1>{}</h1>{}{}{}</section>'.format(
        title, blocks(first), picture('The r_e_c_u_r screen and its keys', 'images/keys.svg'), blocks(rest))]
    for section in sections:
        heading, body = section.split('\n', 1)
        part = re.match(r'PART (\d+) · (.*)', heading)
        colour = COLOURS[int(part.group(1)) - 1] if part else '#d6335d' if heading == 'Troubleshooting' else '#3d7bf5'
        html.append('<section id="{}" style="--c:{}"><div class="part">{}</div><h2>{}</h2>\n{}</section>'.format(
            slug(heading), colour, 'PART ' + part.group(1) if part else 'VIDEO LAB', part.group(2) if part else heading, blocks(body)))
    return ('<!DOCTYPE html>\n<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
            '<title>Video Lab for r_e_c_u_r</title><style>{}</style></head><body>\n{}\n</body></html>\n').format(CSS, '\n'.join(html))


def find_chrome():
    names = [os.environ.get('CHROME'), 'google-chrome', 'chromium', 'chromium-browser', '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome']
    return next((path for path in (shutil.which(name) for name in names if name) if path), None)


def make_pdf(source, target):
    chrome = find_chrome()
    if not chrome:
        raise SystemExit('No Chrome found, so the pdf was not made. Set CHROME to its path.')
    with tempfile.TemporaryDirectory() as profile:
        subprocess.run([chrome, '--headless', '--disable-gpu', '--user-data-dir=' + profile, '--no-pdf-header-footer',
                        '--print-to-pdf=' + target, 'file://' + source], check=True, timeout=50, stderr=subprocess.DEVNULL)


if __name__ == '__main__':
    base = os.path.join(HERE, 'video_lab')
    with open(base + '.md', encoding='utf-8') as f:
        page = make_html(f.read())
    with open(base + '.html', 'w', encoding='utf-8') as f:
        f.write(page)
    make_pdf(base + '.html', base + '.pdf')

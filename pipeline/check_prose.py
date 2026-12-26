"""Flag wording the owner asked to keep out of the visible text (2026-11-21).

Usage: python3 -I pipeline/check_prose.py <page.md> [...]
Pages in Traditional Chinese (the root). A site with Japanese and Korean pages has their patterns
in its copy (endfield-wiki).
Checks the body only (the frontmatter may name sources). Exit code 1 when a page has a hit.
Each hit is one of:
  SOURCE   the prose names a source; the page notes name it. Allowed only where two sources
           disagree on something a reader acts on; a fact from one player's guide alone
           carries a footnote, whose note line is not checked.
  HEDGE    a disclaimer: what is unknown, unannounced, not stated, or true "as of" a date.
  TIMED    time-limited content: events, sales, sign-ins, compensation, pre-downloads.
  SERVER   a second service's clock beside a date; dates are UTC+8, stated once in llms.txt.
  SELF     a sentence about the site or the page instead of the game: who runs the site, what
           it covers, how many pages a section has. The header's "unofficial" label and
           llms.txt say it is unofficial; the description says what the page is about.
With no argument (as in `pnpm verify`), checks every page except zh-cn/, which a script writes
from the root pages.
A line that must keep a hit carries the marker <!-- keep --> nowhere: rewrite it instead, or
add the page to ALLOW below with the reason.
"""
import json
import os
import pathlib
import re
import sys

PATTERNS = {
    'SOURCE': [r'BWIKI', r'biligame', r'巴哈', r'TapTap', r'游民星空', r'遊民星空', r'OSLink', r'NGA', r'官方公告', r'公告(稱|只|中|寫|列|提到|未)', r'official notices?',
               r'notices? (say|says|name|names|list|lists|use|uses|call|calls)', r'the game data (list|lists|show|shows|give|gives)',
               r'遊戲資料(列|顯示|中|寫)', r'according to', r'根據', r'記載'],
    'HEDGE': [r'截至', r'目前', r'尚未', r'未公布', r'沒有公告', r'未說明', r'未提及', r'不明', r'未知',
              r'\bas of\b', r'up to 20\d\d', r'not (yet )?(announced|stated|confirmed|known)', r'\bunknown\b',
              r'no (official )?notice', r'unverified', r'(?<!版)本頁', r'this page'],
    'TIMED': [r'補償', r'預先下載', r'預下載', r'簽到', r'限時', r'登入活動', r'compensation', r'pre-?download',
              r'limited-time', r'sign-in', r'log-in event', r'過期', r'expire'],
    'SERVER': [r'UTC\+9', r'UTC\+0?8.{0,6}(台港澳|大陸)', r'(日服|韓服|陸服)時間'],
    'SELF': [r'本站', r'this site', r'not run by', r'(並非|不是|非).{0,12}(經營|營運|官方網站)',
             r'(?<![第前後0-9])([2-9]|[1-9][0-9]+|[二三四五六七八九十兩][一二三四五六七八九十]*) ?頁', r'\b(two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|[0-9]+) pages\b'],
}
# Pages that explain a pattern on purpose.
ALLOW = {
    'index.md': {'SERVER'},
    'systems/housing.md': {'SOURCE'},  # a video and the game data disagree on what the feeding spot yields
    'systems/kibo.md': {'SOURCE'},  # two players' guides disagree on mutation once a Kibo has 8 factors
}


# The game's own text of the launch build (records/launch.json, pipeline/build_launch.py) is shown
# as the game gives it and is not the site's prose: its words (目前 in a skill text) are not hedges.
# Each string is cut out of a line, as the page writes it (lines joined by a space, | as ／).
_launch = pathlib.Path(__file__).resolve().parent.parent / 'records' / 'launch.json'
GAME_TEXT = []
if _launch.exists():
    _data = json.loads(_launch.read_text(encoding='utf-8'))
    for _c in _data.get('characters', {}).values():
        GAME_TEXT += [g['text'] for g in _c['skills'] + _c['grades']]
    for _k in _data.get('kibo', {}).values():
        GAME_TEXT += [g['text'] for g in _k['skills'] + _k['traits']]
    for _x in _data.get('lingzi', {}).values():
        GAME_TEXT += [_x['one'], _x['full']]
    GAME_TEXT = sorted({' '.join(t.strip() for t in g.split('\n') if t.strip()).replace('|', '／') for g in GAME_TEXT}, key=len, reverse=True)


# Exclude exact archive title/text pairs on their own character pages.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from archive_text import translations
ARCHIVE_CELLS = translations()


def body_of(text):
    m = re.match(r'---\n.*?\n---\n', text, flags=re.S)
    return text[m.end():] if m else text


def check(path):
    norm = path.replace(os.sep, '/')
    rel = re.sub(r'^.*?src/content/docs/(zh-tw/|ja/|ko/)?', '', norm)
    allowed = ALLOW.get(rel, set())
    hits = []
    for n, line in enumerate(body_of(open(path, encoding='utf8').read()).split('\n'), 1):
        if re.match(r'\[\^\w+\]:', line):
            continue  # a footnote's note names its source on purpose
        line = re.sub(r'\]\([^)]*\)', ']', line)  # link targets are addresses, not prose
        for pair in ARCHIVE_CELLS.get(rel, ()):
            line = line.removesuffix(pair)
        for g in GAME_TEXT:
            if g in line:
                line = line.replace(g, '')
        for kind, pats in PATTERNS.items():
            if kind in allowed:
                continue
            for p in pats:
                m = re.search(p, line, flags=re.I)
                if m:
                    hits.append(f'{kind:6} {path}:{n}: "{m.group(0)}" in: {line.strip()[:90]}')
                    break
    return hits


if __name__ == '__main__':
    bad = False
    paths = sys.argv[1:] or sorted(str(f) for f in pathlib.Path('src/content/docs').rglob('*.md') if 'zh-cn' not in f.parts)
    for path in paths:
        hits = check(path)
        for h in hits:
            print(h)
        if not hits and sys.argv[1:]:
            print(f'ok     {path}')
        bad = bad or bool(hits)
    sys.exit(1 if bad else 0)

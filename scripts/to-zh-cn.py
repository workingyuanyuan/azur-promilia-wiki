# Writes the Simplified Chinese pages (src/content/docs/zh-cn/) from the Traditional
# Chinese pages at the root (src/content/docs/, without zh-cn/). Run it after every change
# to a root page:
#
#   uv run --with opencc-python-reimplemented python3 -I scripts/to-zh-cn.py
#
# Steps: replace names that the two services write differently (taken from records/), then
# Taiwan wording with mainland wording (VOC), convert the characters (OpenCC tw2s), swap the
# title with its Simplified alias, and point links at /zh-cn/. Source URLs are kept.
# OpenCC's phrase mode (tw2sp) is not used: it rewrites game terms.

import glob
import json
import os
import re
import sys

from opencc import OpenCC

cc = OpenCC('tw2s')
root = sys.argv[1] if len(sys.argv) > 1 else 'src/content/docs'
records = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'records')

# Names: the mainland name of every character and Kibo whose Traditional name does not
# convert to it (the Taiwan service chose another name, or another character form).
# A Kibo of the launch build (records/launch.json) takes its two names from there.
NAMES = []
launch = os.path.join(records, 'launch.json')
LAUNCH_KIBO = json.load(open(launch, encoding='utf-8')).get('kibo', {}) if os.path.exists(launch) else {}
launch_ids = {k['id'] for k in LAUNCH_KIBO.values()}
for f in ('characters.json', 'kibo.json'):
    path = os.path.join(records, f)
    if os.path.exists(path):
        for r in json.load(open(path, encoding='utf-8')):
            if f == 'kibo.json' and r['id'] in launch_ids:
                continue
            if cc.convert(r['name_tw']) != r['name_cn']:
                NAMES.append((r['name_tw'], r['name_cn']))
for k in LAUNCH_KIBO.values():
    if cc.convert(k['name']) != k['name_cn']:
        NAMES.append((k['name'], k['name_cn']))
NAMES.sort(key=lambda p: -len(p[0]))

# Taiwan wording -> mainland wording. Applied after the names, before the character
# conversion. Add a pair when a root page brings in a Taiwan term.
VOC = [
    ('伺服器', '服务器'), ('透過', '通过'), ('帳號', '账号'), ('登入', '登录'), ('資訊', '信息'),
    ('網路', '网络'), ('台港澳', '港澳台'), ('預約', '预约'), ('軟體', '软件'), ('品質', '质量'),
    ('影片', '视频'),
    # Devices and key names (systems/controls), as the game's Simplified settings text writes them
    ('呼出滑鼠', '呼出鼠标'), ('滑鼠', '鼠标'), ('手把', '手柄'), ('空白鍵', '空格键'), ('觸控板', '触摸板'), ('檢視鍵', '视图键'),
    ('選單', '菜单'), ('預設按鍵', '默认按键'), ('預設鍵', '默认键'), ('預設值', '默认值'), ('預設為「', '默认为「'), ('「設定」', '「设置」'), ('設定「', '设置「'),
    ('介面操作', '界面操作'), ('R 圖示', 'R 图标'), ('倒數結束', '倒计时结束'), ('由左到右依序', '从左到右依次'),
]

NAMES_FIX = []

# Game text of the launch build (records/launch.json): the Simplified page shows the mainland
# client's own text, not a conversion of the Taiwan client's. Each Traditional string, as the
# page writes it (lines joined by a space, | as ／), is set aside before the conversion and the
# mainland string is put in its place after it. Names are swapped where the conversion differs.
def one_line(t):
    return ' '.join(x.strip() for x in t.split('\n') if x.strip()).replace('|', '／')


sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'pipeline'))
from archive_text import translations
ARCHIVE_CELLS = translations()


GAME = {}
if os.path.exists(launch):
    data = json.load(open(launch, encoding='utf-8'))
    for c in data.get('characters', {}).values():
        for s in c['skills'] + c['grades']:
            GAME[one_line(s['text'])] = one_line(s['text_cn'])
            if cc.convert(s['name']) != s['name_cn']:
                GAME[s['name']] = s['name_cn']
    for x in data.get('lingzi', {}).values():
        for k in ('one', 'full'):
            GAME[one_line(x[k])] = one_line(x[k + '_cn'])
        for a, b in ((x['name'], x['name_cn']), (x['skill'], x['skill_cn'])):
            if cc.convert(a) != b:
                GAME[a] = b
    for k in data.get('kibo', {}).values():
        for s in k['skills'] + k['traits']:
            GAME[one_line(s['text'])] = one_line(s['text_cn'])
            if cc.convert(s['name']) != s['name_cn']:
                GAME[s['name']] = s['name_cn']
        pairs = list(zip(k['drops'], k['drops_cn']))
        for t in k.get('talents', []):
            GAME[one_line(t['levels'][0])] = one_line(t['levels_cn'][0])
            pairs.append((t['name'], t['name_cn']))
        for e in (k.get('evolves_from'), k.get('evolves_to')):
            pairs += [(x['name'], x['name_cn']) for x in (e or {}).get('items', [])]
        sd = k.get('mount') and k['mount']['saddle']
        if sd:
            pairs += [(sd['name'], sd['name_cn'])] + [(m['name'], m['name_cn']) for m in sd['materials']]
        for a, b in pairs:
            if cc.convert(a) != b:
                GAME[a] = b
    for g in data.get('home', {}).get('gathering', []):
        for a, b in [(g['name'], g['name_cn'])] + [(x['name'], x['name_cn']) for x in g['products']]:
            if cc.convert(a) != b:
                GAME[a] = b
    gear = data.get('gear', {})
    for x in gear.get('sets', []):
        for k in ('two', 'four'):
            GAME[one_line(x[k])] = one_line(x[k + '_cn'])
        if cc.convert(x['name']) != x['name_cn']:
            GAME[x['name']] = x['name_cn']
    for i in gear.get('items', {}).values():
        if cc.convert(i['name']) != i['name_cn']:
            GAME[i['name']] = i['name_cn']
        for e in i['entries']:
            GAME[one_line(e['text'])] = one_line(e['text_cn'])
GAME_KEYS = sorted(GAME, key=len, reverse=True)

# Japanese is never converted: the value of a table row labelled 日文配音 (the Japanese voice
# actors, as BWIKI writes them: 小清水亜美, 長縄まりあ) or 日服名稱 (青華の幼狐) and 日本語, the language's own name as
# the Japanese client's settings write it (「日本語」), stay as written. page() stops when a
# Japanese run (kana with the kanji around it; not the middle dot ・, which Chinese names use too)
# of a root page is missing from its zh-cn output. A creator's handle that carries kana (黑禮服え,
# records/community/sources.json) is Chinese and converts, so the check leaves it out.
JA_KEEP = re.compile(r'(?<=^\| 日文配音 \| )[^|\n]+(?= \|$)|(?<=^\| 日服名稱 \| )[^|\n]+(?= \|$)|日本語', re.M)
_sources = os.path.join(records, 'community', 'sources.json')
CREATORS = sorted({x['creator'] for x in json.load(open(_sources, encoding='utf-8'))['sources']} if os.path.exists(_sources) else (), key=len, reverse=True)
KANA_RUN = re.compile(r'[\u3005\u4e00-\u9fff\u3041-\u3096\u30a1-\u30fa\u30fc]*[\u3041-\u3096\u30a1-\u30fa\u30fc][\u3005\u4e00-\u9fff\u3041-\u3096\u30a1-\u30fa\u30fc]*')


def conv(s):
    for a, b in NAMES + VOC:
        s = s.replace(a, b)
    return cc.convert(s)


def page(src, rel):
    text = open(src, encoding='utf-8').read()
    m = re.match(r'---\n(.*?)\n---\n(.*)', text, re.S)
    lines, body = m.group(1).split('\n'), m.group(2)

    unquote = lambda v: json.loads(v) if v.startswith('"') else v
    title = unquote(next(l for l in lines if l.startswith('title:'))[6:].strip())
    start = next((k for k, l in enumerate(lines) if l.startswith('aliases:')), None)
    aliases, end = [], None
    if start is not None:
        end = start + 1
        while end < len(lines) and lines[end].startswith('  - '):
            aliases.append(unquote(lines[end][4:]))
            end += 1
    # The Simplified name is an alias of the zh-tw page: it becomes the title, and the
    # Traditional title takes its place among the aliases.
    simplified = conv(title)
    if simplified != title:
        if simplified not in aliases:
            sys.exit(f'{rel}: add the alias "{simplified}" to the root page')
        aliases = [title if a == simplified else a for a in aliases]
        title = simplified

    out = []
    for k, l in enumerate(lines):
        if l.startswith('title:'):
            out.append('title: ' + json.dumps(title, ensure_ascii=False))
        elif start is not None and start < k < end:
            out.append('  - ' + json.dumps(aliases[k - start - 1], ensure_ascii=False))
        elif l.lstrip().startswith('url:'):
            out.append(l)
        else:
            out.append(conv(l))
    front = '\n'.join(out)

    if '```' in body:
        sys.exit(f'{rel}: code blocks are not handled; keep them unconverted before using them')
    kept = []
    def keep_ja(m):
        kept.append(m.group(0))
        return f'\ue000{len(kept) - 1}\ue001'
    body = JA_KEEP.sub(keep_ja, body)
    for a, b in ARCHIVE_CELLS.get(rel, {}).items():
        if a not in body:
            sys.exit(f'{rel}: missing archive entry {a[:18]}')
        body = body.replace(a, f'\ue000{len(kept)}\ue001')
        kept.append(b)
    for k in GAME_KEYS:
        if k in body:
            body = body.replace(k, f'\ue000{len(kept)}\ue001')
            kept.append(GAME[k])
    body = conv(body)
    body = re.sub('\ue000(\\d+)\ue001', lambda m: kept[int(m.group(1))], body)
    # Internal links are root-relative (/characters/lily/); the Simplified page links its own language.
    # Images under /art/ are shared by both languages and keep their path.
    body = re.sub(r'\]\((/(?!/|art/))', r'](/zh-cn\1', body)
    checked = m.group(2)
    for c in CREATORS:
        checked = checked.replace(c, ' ')
    for run in sorted(set(KANA_RUN.findall(checked))):
        if run not in body:
            sys.exit(f'{rel}: the Japanese text "{run}" was converted; keep it with JA_KEEP')

    dst = os.path.join(root, 'zh-cn', rel)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    open(dst, 'w', encoding='utf-8').write('---\n' + front + '\n---\n' + body)


files = sorted(f for f in glob.glob(root + '/**/*.md', recursive=True) if not os.path.relpath(f, root).startswith('zh-cn' + os.sep))
for f in glob.glob(os.path.join(root, 'zh-cn', '**', '*.md'), recursive=True):
    os.remove(f)
for f in files:
    page(f, os.path.relpath(f, root))
print(len(files), 'pages written to', os.path.join(root, 'zh-cn'), '| names that differ:', len(NAMES))

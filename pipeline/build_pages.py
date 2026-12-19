"""Write the generated pages (Traditional Chinese, the root language) from records/.

Pages: characters/index, characters/<slug> (for characters with restated text in
records/text/characters/<slug>.json), kibo/index, kibo/work, kibo/elements, kibo/riding,
kibo/<slug> (the Kibo of records/launch.json, joined to records/kibo.json by id),
systems/lingzi, systems/elements, systems/housing (records/housing.json), systems/entrust and the other
system pages that main() writes (records/azurdata.json), systems/banners (records/banners.json).
Simplified Chinese is written from these by scripts/to-zh-cn.py; never edit either by hand.

Usage: uv run --with opencc-python-reimplemented python3 -I pipeline/build_pages.py
"""

import json
import sys
import urllib.parse
import re
from pathlib import Path
from urllib.parse import quote

from opencc import OpenCC

# The sibling modules are outside sys.path with `-I`.
sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_community
from archive_text import ARCHIVES, cells as archive_cells, variants

tw2s = OpenCC('tw2s')

ROOT = Path(__file__).resolve().parent.parent
RECORDS = ROOT / 'records'
DOCS = ROOT / 'src' / 'content' / 'docs'
TODAY = '2026-11-22'
# The character pages and their index were last read against the newest BWIKI revision of each
# character and the launch data on this date.
CHARS_READ = '2026-12-09'
BWIKI = 'https://wiki.biligame.com/ap/'
TW_SITE = 'https://azurpromilia.com/zh-tw/home/'
ART = json.loads((ROOT / 'records' / 'art.json').read_text(encoding='utf-8'))
# The game's own skill and trait text, as BWIKI gives it, converted to Traditional characters
# (pipeline/gametext.py). Shown as it is, never restated.
NAMES_JA = json.loads((ROOT / 'records' / 'names_ja.json').read_text(encoding='utf-8'))
GAMETEXT = json.loads((ROOT / 'records' / 'gametext.json').read_text(encoding='utf-8'))
# Changes of the launch build (公測 1.0) against the third test, per character, read from a
# player's video while the game text above is still the test build's (records/launch_changes.json).
LAUNCH = json.loads((ROOT / 'records' / 'launch_changes.json').read_text(encoding='utf-8'))
# The launch build's data and game text (pipeline/build_launch.py, owner decision 2026-12-08).
# Where an entry is here, its page rests on the launch build and the records above give way.
LAUNCH_DATA = json.loads((ROOT / 'records' / 'launch.json').read_text(encoding='utf-8'))
NUM = re.compile(r'\d+(?:\.\d+)?%?')
LSRC = LAUNCH_DATA['source']
# AzurPromiliaData (pipeline/build_azurdata.py): facts 星原檔案室 lacks, from the mainland 1.0.1 tables.
AZD = json.loads((ROOT / 'records' / 'azurdata.json').read_text(encoding='utf-8'))
ASRC = AZD['source']


def azd_source(path, what):
    return {'title': f"AzurPromiliaData：{path}，{what}（國服 Android {ASRC['client']}，資源 {ASRC['package']}；commit {ASRC['commit'][:10]}）",
            'url': f"{ASRC['repo']}/blob/{ASRC['commit']}/{path}"}


AZD_APPLIES = f"國服 Android 客戶端 {ASRC['client']}（資源 {ASRC['package']}）的設定表，AzurPromiliaData commit {ASRC['commit'][:10]}"
AZD_KIBO = AZD['kibo']
AZD_SPECIAL = {k['id']: k for k in AZD['special_forms']}
AZD_HATCHED = AZD['eggs']['hatched_by']
# pet.json's weight types as the pages name the forms (systems/kibo), in the order they are listed there.
FORMS = [('異色', '異色'), ('星彩', '星彩'), ('閃光', '閃光'), ('異色閃光', '閃光異色'), ('星彩閃光', '閃光星彩')]
EGG_TABLES = ['pet_egg', 'egg_poolitem', 'egg_pooltype', 'egg_prob_list']
# Eggs of one name with different pools are told apart by how many Kibo each can hatch, as
# systems/kibo-eggs writes them (星彩的恩贊奇波蛋（蛋池 24 種）), or by item id where those counts are equal.
EGG_POOL, EGG_IDS = {}, {}
for _v in AZD_HATCHED.values():
    for _e in _v:
        EGG_POOL[_e['egg_id']] = EGG_POOL.get(_e['egg_id'], 0) + 1
        EGG_IDS.setdefault(_e['egg'], set()).add(_e['egg_id'])


def egg_label(e):
    ids = EGG_IDS[e['egg']]
    if len({EGG_POOL[i] for i in ids}) == len(ids):
        return f"{e['egg']}（蛋池 {EGG_POOL[e['egg_id']]} 種）"
    return f"{e['egg']}（道具編號 {e['egg_id']}）"


def pct(f, places):
    """A chance as a percent: 100% for certain, 0% for never, else rounded to `places` decimals."""
    return '100%' if f == 1 else '0%' if f == 0 else f'{f * 100:.{places}f}%'


def kibo_azd(k):
    """The sections of a Kibo page from records/azurdata.json, the sources they rest on and the appliesTo clause."""
    body, sources = [], []
    sp = AZD_SPECIAL.get(k['id'])
    if sp:
        if any((sp[w]['異色'] > 0) != bool(k['shiny']) for w in ('once', 'daily')):
            sys.exit(f"kibo {k['slug']}: 異色 weight {sp['once']['異色']} but 異色 {k['shiny']}")
        rows = [[name, pct(sp['once'][t] / sp['once_total'], 4), pct(sp['daily'][t] / sp['daily_total'], 4)] for t, name in FORMS]
        body += ['## 特殊形態的機率', '', table(['形態', '其他時候的刷新', '每天 04:00 的刷新'], rows)]
        alt = sp['alt_weights']
        if alt:
            if not k['shiny']:
                sys.exit(f"kibo {k['slug']}: 異色 weights {alt} but no 異色")
            body += [f"- {len(alt)} 種異色的權重" + ('相同。' if len(set(alt)) == 1 else f"為 {':'.join(map(str, alt))}。"), '']
    eggs = AZD_HATCHED.get(k['id'], [])
    if eggs:
        def chance(e):
            f = e['num'] / e['den']
            return pct(f, 2) + (f"，{e['guarantee']} 次孵化之內必定孵出" if e['guarantee'] else '')
        # Two item ids of one name with the same chance are one row (稀有的恩贊奇波蛋 with and without
        # affixes); with different chances, each name carries its pool's size.
        rows = {}
        for e in eggs:
            same = [x for x in eggs if x['egg'] == e['egg']]
            label = e['egg'] if len({chance(x) for x in same}) == 1 else egg_label(e)
            if rows.setdefault(label, chance(e)) != chance(e):
                sys.exit(f"kibo {k['slug']}: two eggs {label} with different chances")
        body += ['## 奇波蛋', '', table(['蛋', '每次孵化孵出的機率'],
                                       [[f"[{n}](/systems/kibo-eggs/)", c] for n, c in rows.items()])]
    if sp or AZD_KIBO[k['id']]['place']:
        sources.append(azd_source('CN/tables/pet.json', '奇波（' + '、'.join(
            x for x, on in [('特殊形態的刷新權重', sp), ('圖鑑提示', AZD_KIBO[k['id']]['place'])] if on) + '）'))
    sources.append({'title': f"AzurPromiliaData：JP/tables/pet.json，奇波的日服名稱（日服 PC 客戶端 {ASRC['jp_client']}，資源 {ASRC['jp_package']}；commit {ASRC['commit'][:10]}）",
                    'url': f"{ASRC['repo']}/blob/{ASRC['commit']}/JP/tables/pet.json"})
    if eggs:
        sources += [azd_source(f'CN/tables/{t}.json', '奇波蛋') for t in EGG_TABLES + ['egg_guarantee'] * any(e['guarantee'] for e in eggs)]
    what = '、'.join(x for x, on in [('圖鑑提示的地點', AZD_KIBO[k['id']]['place']), ('特殊形態的機率', sp), ('奇波蛋', eggs)] if on)
    applies = (f"日服名稱依日服 PC 客戶端 {ASRC['jp_client']}（資源 {ASRC['jp_package']}）的設定表"
               + (f"，{what}依{AZD_APPLIES}" if what else '')
               + ('，地名為國服文字轉為繁體字' if AZD_KIBO[k['id']]['place'] else ''))
    return body, sources, applies
LAUNCH_APPLIES = (f"公測 1.0 的遊戲資料：國服 PC 客戶端 {LSRC['client']}（資源 {LSRC['package']}），"
                  f"繁體版技能與背景故事採台服客戶端（資源 {LSRC['tw_package']}）原文，簡體版採國服原文，由星原檔案室解出，{LSRC['read']} 讀取")


def launch_source(module, id_, title):
    return {'title': f"星原檔案室：{title}（國服公測 {LSRC['client']}，資源 {LSRC['package']}；{LSRC['read']} 讀取）",
            'url': f"https://promilia.wiki/zh-Hant/{module}/{id_}"}


KIBO_APPLIES = (f"公測 1.0 的遊戲資料：國服 PC 客戶端 {LSRC['client']}（資源 {LSRC['package']}），"
                f"奇波名稱與技能、特性文字為台服客戶端（資源 {LSRC['tw_package']}）的原文，由星原檔案室解出，{LSRC['read']} 讀取")
KIBO_LIST_APPLIES = (f"公測 1.0 的遊戲資料：國服 PC 客戶端 {LSRC['client']}（資源 {LSRC['package']}），"
                     f"奇波名稱為台服客戶端（資源 {LSRC['tw_package']}）的原文，由星原檔案室解出，{LSRC['read']} 讀取")
KIBO_LAUNCH_SOURCE = {'title': f"星原檔案室：奇波（國服公測 {LSRC['client']}，資源 {LSRC['package']}；{LSRC['read']} 讀取）",
                      'url': 'https://promilia.wiki/zh-Hant/pet'}
GEAR_LAUNCH_SOURCE = {'title': f"星原檔案室：裝備（國服公測 {LSRC['client']}，資源 {LSRC['package']}；{LSRC['read']} 讀取）",
                      'url': 'https://promilia.wiki/equipment'}


def gear_upgrade(i):
    """One piece's enhancement costs to the cap, split into 靈粹 and 尤尼 (the same for every piece of
    a rarity), element particles and pasture products (records/launch.json gear `upgrade`)."""
    ranch = {d for k in LAUNCH_DATA['kibo'].values() for d in k['drops']}
    out = {'common': [], 'element': [], 'ranch': []}
    for c in i['upgrade']:
        kind = ('common' if c['name'].endswith('靈粹') or c['name'] == '尤尼' else
                'element' if c['name'].endswith('元素微粒') else 'ranch' if c['name'] in ranch else None)
        if not kind:
            sys.exit(f"gear {i['name']}: enhancement cost {c['name']} is no 靈粹, 尤尼, particle or pasture product")
        out[kind].append(c)
    return out


def launch_kibo(old):
    """The Kibo of the launch build (records/launch.json), in its order, each joined by id to its
    record of records/kibo.json for its slug, its English name and its test-build names, which
    stay as aliases. A Kibo is
    rideable (`ride`) when the launch build has a saddle for it. A Kibo absent from the launch
    build has no page and no row. `old` is None for a Kibo only in the launch build."""
    by_id = {k['id']: k for k in old}
    out = []
    for slug, L in LAUNCH_DATA['kibo'].items():
        o = by_id.get(L['id'])
        out.append({'slug': slug, 'id': L['id'], 'name_tw': L['name'], 'name_cn': L['name_cn'],
                    'name_en': o and o.get('name_en'), **{f: L[f] for f in ('element', 'race', 'stage', 'tag', 'height', 'size', 'work', 'drops')},
                    'no': L['no'], 'shiny': L['shiny'],
                    'ride': L['mount'] if L['mount'] and L['mount']['saddle'] else None,
                    'old': o, 'L': L})
    return out


def game_text(s):
    """The game's text on one line: its line breaks become spaces."""
    return ' '.join(line.strip() for line in s.split('\n') if line.strip())
# BWIKI's names for the tests -> how pages write them.
BUILD = {'一测': '第一次測試', '二测': '第二次測試', '三测': '第三次測試', '四测': '第四次測試', '1.0': '公測 1.0'}
ELEMENTS = ['火', '水', '風', '雷', '冰', '木', '地', '光', '暗', '無']


def load(name):
    return json.loads((RECORDS / name).read_text(encoding='utf-8'))


def yaml_str(s):
    return json.dumps(s, ensure_ascii=False)


def bwiki_source(rec):
    src = rec['source']
    return {'title': f"BWIKI：{src['title']}（修訂 {src['revid']}，{src['timestamp'][:10]}）",
            'url': f"{BWIKI}index.php?title={quote(src['title'])}&oldid={src['revid']}"}


def front(title, description, applies, caveat, sources, aliases=(), effective=None, art=None, verified=None):
    lines = ['---', f'title: {yaml_str(title)}', f'description: {yaml_str(description)}', f'appliesTo: {yaml_str(applies)}',
             f'caveat: {yaml_str(caveat)}', f'lastVerified: {verified or TODAY}']
    if effective:
        lines.append(f'effectiveDate: {effective}')
    # The Simplified title is an alias of every page: scripts/to-zh-cn.py makes it the title there.
    aliases = [a for a in dict.fromkeys([*aliases, tw2s.convert(title)]) if a and a != title]
    if aliases:
        lines.append('aliases:')
        lines += [f'  - {yaml_str(a)}' for a in aliases]
    if art:
        lines += ['art:']
        for a in (art if isinstance(art, list) else [art]):
            lines += [f"  - title: {yaml_str(a['title'])}", f"    url: {a['url']}"]
    lines.append('sources:')
    for s in sources:
        lines += [f"  - title: {yaml_str(s['title'])}", f"    url: {s['url']}"]
    lines.append('---')
    return '\n'.join(lines) + '\n'


def write(path, text):
    out = DOCS / path
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding='utf-8')


def cell(s):
    return str(s if s not in (None, '') else '—').replace('|', '／').replace('\n', ' ')


def table(head, rows):
    out = ['| ' + ' | '.join(head) + ' |', '| ' + ' | '.join('---' for _ in head) + ' |']
    out += ['| ' + ' | '.join(cell(c) for c in r) + ' |' for r in rows]
    return '\n'.join(out) + '\n'


def stars(r):
    return {'5星': '五星', '4星': '四星', '3星': '三星'}.get(r, r or '—')


KIBO_PAGES = set()
# Character id -> (Taiwan name, link or plain name), for a character's own Kibo (專屬奇波); filled in main().
OWNERS = {}


def own_kibo_how(name, e):
    """How a character's own Kibo is received (records/launch.json kibo `exclusive`)."""
    return f"{name}的牽絆等級達 {e['bond_level']} 級時領取" if e.get('bond_level') else '主線任務中取得'


def kibo_link(k):
    return f"[{k['name_tw']}](/kibo/{k['slug']}/)" if k['slug'] in KIBO_PAGES else k['name_tw']


# ---------------------------------------------------------------- characters

# The standard pool of 恆常觀測, as systems/gacha.md lists it from the official rate notice, and the
# limited characters: the rate-up 五星 of each 弦定觀測 banner in records/banners.json.
POOL_SOURCES = [
    {'title': '《藍色星原：旅謠》「恆常觀測」玩法機率公告（台港澳官方網站，2026-11-26）：常駐角色',
     'url': 'https://azurpromilia.jimi-global.com/home/news/detail/898706509226184704'},
    {'title': '《藍色星原：旅謠》「弦定觀測」玩法機率公告（台港澳官方網站，2026-11-26）：限定角色',
     'url': 'https://azurpromilia.jimi-global.com/home/news/detail/841385703681167360'},
]
BANNERS = load('banners.json')['banners']
NOTICE = 'https://azurpromilia.jimi-global.com/home/news/detail/'


def pools():
    """character id -> 常駐 or 限定: the pool list of systems/gacha.md, and the banners' 弦定觀測 rate-ups."""
    text = (DOCS / 'systems' / 'gacha.md').read_text(encoding='utf-8')
    section = text.split('\n## 常駐角色\n', 1)[1].split('\n## ', 1)[0]
    by_slug = {c['slug']: c['id'] for c in load('characters.json')}
    out = {by_slug[s]: '常駐' for s in re.findall(r'/characters/([a-z-]+)/', section)}
    for b in BANNERS:
        if b['type'] == '弦定觀測':
            out.update({u['id']: '限定' for u in b['up5'] if u.get('id')})
    if list(out.values()).count('常駐') != 20 or '限定' not in out.values():
        sys.exit(f'pool lists of systems/gacha.md and records/banners.json: {out}')
    return out


POOLS = pools()


def launch_character(c):
    """A character with the launch build's values where it has them; 類型 from the pool lists."""
    L = LAUNCH_DATA['characters'].get(c['slug'])
    if not L:
        return c, None
    t = POOLS.get(c['id'])
    if t and c['type'] != t:
        sys.exit(f"{c['slug']}: BWIKI 類型 {c['type']}, pool lists {t}")
    return {**c, **{k: L[k] for k in ('element', 'weapon', 'faction', 'race', 'rarity', 'class', 'name_en')}, 'type': t}, L


def plot_rows(hero):
    rewards = AZD['favorability']['heroes'][hero]['plots']
    rows = []
    for p, reward in zip(AZD['profiles'][hero]['plots'], rewards, strict=True):
        other = (f"星識等級 {p['player_level']} 級" if p['player_level'] else f"完成「{p['previous']}」")
        rows.append([p['title'], p['level'], other, f"{reward['name']} ×{reward['count']}"])
    return rows


PLOT_HEAD = ['個人劇情', '牽絆等級', '其他解鎖條件', '好感度說明中的完成獎勵']
PLOT_SOURCE = azd_source('CN/tables/char_plot.json', '個人劇情名稱、星識等級與前置任務')


def archive_sections(hero):
    archive = ARCHIVES[hero]
    body = []
    if AZD['profiles'][hero]['plots']:
        body += ['## 個人劇情', '', table(PLOT_HEAD, plot_rows(hero))]
    bond = any(s['level'] for s in archive['stories'])
    head = ['故事', '故事內容']
    rows = [archive_cells(s) for s in archive['stories']]
    if bond:
        head.insert(0, '[牽絆等級](/systems/favorability/)')
        for row, story in zip(rows, archive['stories']):
            row.insert(0, story['level'])
    body += ['## 角色檔案與背景故事', '', table(head, rows)]
    for gender, key in variants(hero):
        heading = '## 檔案語音' + (f'（{gender}）' if gender else '')
        body += [heading, '', table(['語音', '台詞'], [archive_cells(v) for v in ARCHIVES[key]['voices']])]
    return body


def character_page(c, text, kibo_by_cn):
    c, L = launch_character(c)
    skills = []
    for s in (L['skills'] if L else []):
        cost = [f"冷卻 {s['cooldown']:g} 秒"] if s['cooldown'] else []
        cost += [f"能量 {s['energy']:g}"] if s['energy'] else []
        skills.append([s['name'], s['kind'], game_text(s['text']), s['level12'], '、'.join(cost)])
    for s in ([] if L else c['skills']):
        g = GAMETEXT['characters'].get(c['slug'], {}).get(str(s['n']))
        if not g:  # a slot the game data leaves empty (no name, no text)
            continue
        kind = text['skills'].get(str(s['n']), {}).get('kind', s['kind'])
        lv12 = '、'.join(f'{n} {v}' for n, v in zip(s['value_names'], s['values_by_level'][-1])) if len(s['values_by_level']) > 1 and s['value_names'] else ''
        cost = []
        if s['cooldown'] and float(s['cooldown']) > 0:
            cost.append(f"冷卻 {float(s['cooldown']):g} 秒")
        if s['energy'] and float(s['energy']) > 0:
            cost.append(f"能量 {float(s['energy']):g}")
        skills.append([g['name'], kind, game_text(g['text']), lv12, '、'.join(cost)])
    facts = [
        ['稀有度', stars(c['rarity'])], ['屬性', c['element']], ['職業', c['class']], ['武器', c['weapon']],
        ['日服名稱', NAMES_JA.get(c['slug'], {}).get('name_ja')], ['戰鬥定位', '、'.join(c['role'])], ['類型', c['type']], ['陣營', c['faction']], ['種族', c['race']],
        ['日文配音', text.get('cv_ja') or c['cv_ja']], ['加入版本', BUILD.get(c['release_version'], c['release_version'])],
    ]
    profile = AZD['profiles'][c['id']]
    if profile['birthday']:
        facts.append(['生日', profile['birthday']])
    own = L and L['kibo'] and next((slug, k) for slug, k in LAUNCH_DATA['kibo'].items() if k['id'] == L['kibo'])
    if own:
        facts.append(['專屬奇波', f"[{own[1]['name']}](/kibo/{own[0]}/)：{own_kibo_how(c['name_tw'], own[1]['exclusive'])}"])
    facts = [f for f in facts if f[1] and f[1] != '未知']  # the game data's 未知 tells the reader nothing
    # Two kinds of picture (records/art.json): our cutout of an official illustration of the
    # Taiwan site (pipeline/cut_art.py), which links to the original; or the game's own card
    # art as wikiru hosts it, shown unchanged but resized, which links to the wikiru page.
    entry = ART.get(c['slug'], {})
    art = ROOT / 'public' / 'art' / 'characters' / f"{c['slug']}.webp"
    has_art = art.exists() and entry.get('original')
    wikiru = entry.get('source') == 'wikiru'
    if has_art:
        alt, link = (f"{c['name_tw']}，遊戲立繪", entry['page']) if wikiru else (f"{c['name_tw']}，官方立繪", entry['original'])
        body = [f"[![{alt}](/art/characters/{c['slug']}.webp)]({link})", '']
        credits = ([{'title': f"アズールプロミリア有志Wiki（{urllib.parse.unquote(entry['page'].split('?', 1)[1])}）", 'url': entry['page']},
                    {'title': f"立繪原檔：{entry['file_title']}（讀取於 {entry['read']}）", 'url': entry['original']}] if wikiru else
                   [{'title': '台港澳官方網站（角色）', 'url': TW_SITE},
                    {'title': f"{c['name_tw']}立繪原圖（去背前）", 'url': entry['original']}])
    else:
        body, credits = [], None
    body += ['## 人物與打法', '', text['lead'], '', '## 基本資料', '', table(['項目', '內容'], facts)]
    body += ['## 技能', '', text.get('skills_intro', ''), '', table(['技能', '種類', '效果（技能等級 1）', '技能等級 12 的倍率', '冷卻與消耗'], skills)]
    if L:
        body += ['## 定弦', '', table(['定弦', '名稱', '效果'], [[g['grade'], g['name'], game_text(g['text'])] for g in L['grades']])]
    body += archive_sections(c['id'])
    changes = None if L else LAUNCH['characters'].get(c['slug'])
    if changes:
        # A skill kind becomes the skill's name on this page; slot 5 is the passive.
        slot = {'普攻': 1, '星鳴技': 2, '星決技': 3, '星攜技': 4, '被動': 5}
        names = {s['n']: GAMETEXT['characters'].get(c['slug'], {}).get(str(s['n']), {}).get('name') for s in c['skills']}
        def item(label):
            return '、'.join(f"{names[slot[k]]}（{k}）" if names.get(slot.get(k)) else k for k in label.split('、'))
        src = LAUNCH['sources']['wanzi']
        # One video stands alone for these rows, so the header carries a footnote that links it.
        body += ['## 公測改動', '',
                 # The header names the direction only where a row gives a value before and after.
                 table(['技能', ('改動（第三次測試 → 公測 1.0）' if any('→' in v for _, v in changes) else '公測 1.0 的改動') + '[^1]'],
                       [[item(k), v] for k, v in changes]),
                 f"[^1]: [{src['title']}]({src['url']})", '']
    if text.get('kibo'):
        body += ['## 奇波', '', text['kibo'], '']
    sources = ([launch_source('hero', L['id'], c['name_tw'])] if L else []) + [bwiki_source(c)]
    if own:  # how the character's own Kibo is received is on the Kibo's page
        sources.insert(1, launch_source('pet', own[1]['id'], own[1]['name']))
    if L and c['type']:
        sources.append(POOL_SOURCES[c['type'] == '限定'])
    applies = (LAUNCH_APPLIES + '；戰鬥定位、日文配音與加入版本為 BWIKI 整理的資料' + ('；類型依官方機率公告的卡池名單' if c['type'] else '')
               if L else text['applies'])
    if c['id'] == '199001':
        sources.append(launch_source('hero', '199002', '星臨者（男）'))
    if c['id'] == '104001':
        package = ARCHIVES[c['id']]['package']
        sources.append({'title': f'星原檔案室：源千代（國服 PC 資源 {package}，2026-12-19 讀取）',
                        'url': 'https://promilia.wiki/zh-Hant/hero/104001'})
        applies += f'；背景故事與檔案語音採國服 PC 資源 {package} 的文字，繁體版轉為繁體字'
    else:
        applies += '；檔案語音採國服台詞，繁體版轉為繁體字'
    sources += [azd_source('CN/tables/char_data.json', '角色檔案'),
                azd_source('CN/tables/char_story.json', '背景故事與解鎖條件'),
                azd_source('CN/tables/char_voice.json', '檔案語音')]
    applies += f'；角色檔案依{AZD_APPLIES}'
    if profile['plots']:
        sources += [PLOT_SOURCE, azd_source('CN/tables/hero_favorability_info.json', '個人劇情獎勵')]
        applies += '，個人劇情名稱與解鎖條件依同版國服設定'
    if changes:
        sources.append({'title': src['title'], 'url': src['url']})
        applies += f"；公測改動讀自 {src['label']} 的 Bilibili 影片（{src['date']}）"
    ja = NAMES_JA.get(c['slug'])
    if ja:
        sources.append({'title': f"アズールプロミリア有志Wiki：{ja['name_ja']}（日服名稱，2026-11-25 讀取）", 'url': ja['page']})
    if c['name_tw_source'] == 'official-tw':
        sources.append({'title': '藍色星原：旅謠 台港澳官方網站（角色）', 'url': TW_SITE})
    head = front(c['name_tw'], text['description'], applies, text['caveat'], sources,
                 aliases=[c['name_cn'], *c.get('romaji_former', []), c.get('romaji'), c.get('name_en'), ja and ja['name_ja']],
                 art=credits, verified=CHARS_READ)
    return head + '\n' + '\n'.join(body).replace('\n\n\n', '\n\n')


def released(c):
    """Characters the game data dates to a later version (`1.x`, `2027年xx月`) are left out."""
    return 'x' not in (c['release_version'] or '') + (c['release_date'] or '')


def characters_index(chars, written):
    chars = [launch_character(c) for c in chars if released(c)]
    rows = []
    for c, L in sorted(chars, key=lambda x: (-int((x[0]['rarity'] or '0')[0]), ELEMENTS.index(x[0]['element'].split('、')[0]), x[0]['name_tw'])):
        name = f"[{c['name_tw']}](/characters/{c['slug']}/)" if c['slug'] in written else c['name_tw']
        rows.append([name, c['name_cn'], c['name_en'] if L else c.get('romaji'), stars(c['rarity']), c['element'], c['class'], c['weapon'], c['type']])
    rows.sort(key=lambda r: 0 if r[0].startswith('[') else 1)
    n5 = sum(c['rarity'] == '5星' for c, _ in chars)
    old = [c for c, L in chars if not L]  # in the records, not in the launch client (源千代)
    applies = (f"公測 1.0 的遊戲資料：國服 PC 客戶端 {LSRC['client']}（資源 {LSRC['package']}），角色名稱為台服客戶端（資源 {LSRC['tw_package']}）的原文，"
               f"由星原檔案室解出，{LSRC['read']} 讀取；類型依官方機率公告的卡池名單")
    if old:
        applies += f"；{'、'.join(c['name_tw'] for c in old)}為 BWIKI 整理的公測前測試版資料"
    head = front('角色列表', f'《藍色星原：旅謠》的 {len(chars)} 名可用角色，其中 {n5} 名是 5 星。', applies,
                 '限定角色只在限定卡池（弦定觀測）抽得到；主角星臨者不在任何卡池。',
                 [{'title': f"星原檔案室：角色（國服公測 {LSRC['client']}，資源 {LSRC['package']}；{LSRC['read']} 讀取）",
                   'url': 'https://promilia.wiki/zh-Hant/hero'}, *POOL_SOURCES,
                  *[bwiki_source(c) for c in old], {'title': '藍色星原：旅謠 台港澳官方網站', 'url': TW_SITE}],
                 aliases=['角色一覽', '角色图鉴', 'Azur Promilia characters'], verified=CHARS_READ)
    lead = f"其餘 {len(chars) - n5} 名是四星；名單含玩家操作的主角「星臨者」。"
    return head + '\n## 角色\n\n' + lead + '\n\n' + table(['名稱', '簡體', '英文名', '稀有度', '屬性', '職業', '武器', '類型'], rows)


# ---------------------------------------------------------------- Kibo

def talent_up(t):
    """The values of a home talent at levels 2 and 3: '5%、10%'. Its three texts differ only there."""
    a, b, c = (NUM.findall(x) for x in t['levels'])
    diff = [(y, z) for x, y, z in zip(a, b, c) if not x == y == z]
    if len(a) != len(b) or len(a) != len(c) or len(diff) != 1:
        sys.exit(f"talent {t['name']}: levels differ in shape {t['levels']}")
    return '、'.join(diff[0])


def kibo_page(k, by_id):
    """One Kibo of the launch build (launch_kibo)."""
    L, o = k['L'], k['old']

    def link(id_):
        return kibo_link(by_id[id_])
    facts = [
        ['圖鑑編號', k['no']], ['屬性', k['element']], ['種族', k['race']], ['成長階段', k['stage']], ['定位', k['tag']],
        ['身高', k['height']], ['體型', k['size']], ['異色', '有' if k['shiny'] else '無'],
    ]
    more = AZD_KIBO[k['id']]
    facts.insert(1, ['日服名稱', more['ja']])
    if more['place']:
        facts.append(['圖鑑提示的地點', ' · '.join(more['place'])])
    facts = [f for f in facts if f[1]]
    ex = L['exclusive']
    if ex:
        # The answer line names the character; the row gives how the Kibo is received.
        facts.append(['取得', own_kibo_how(OWNERS[ex['hero']][1], ex)])
    if k['ride']:
        r = k['ride']
        facts.insert([f[0] for f in facts].index('異色'), ['騎乘', f"可騎乘（{'、'.join(r['movement'])}），鞍具：[{r['saddle']['name']}](/kibo/riding/)"])
    rows = [[s['name'], s['kind'], game_text(s['text'])] for s in L['skills']]
    def need(e, start):
        items = '、'.join(f"{x['name']} ×{x['count']}" for x in e['items'])
        return f"等級 {e['level']}{start}" + (f"，道具：{items}" if items else '')
    evo = []
    if L['chain']:
        evo.append(['進化鏈', ' → '.join((f"**{by_id[i]['name_tw']}**" if i == k['id'] else link(i)) + f"（{by_id[i]['stage']}）"
                                        for i in L['chain'])])
    if L['evolves_from']:
        e = L['evolves_from']
        evo.append(['進化自', f"{link(e['id'])}（{need(e, '')}）"])
    if L['evolves_to']:
        e = L['evolves_to']
        evo.append(['進化為', f"{link(e['id'])}（{need(e, ' 起')}）"])
    work = '、'.join(k['work']) or '無'
    desc = (f"{k['name_tw']}是{OWNERS[ex['hero']][0]}的專屬奇波，{k['element']}屬性，{k['stage']}，家園工作：{work}。" if ex else
            f"{k['name_tw']}是{k['element']}屬性奇波，{k['stage']}，家園工作：{work}。")
    body = ['## 基本資料', '', table(['項目', '內容'], facts)]
    body += ['## 特性', '', table(['特性', '效果'], [[t['name'], game_text(t['text'])] for t in L['traits']])]
    body += ['## 技能', '', table(['技能', '種類', '效果（等級 1）'], rows)]
    if evo:
        body += ['## 進化', '', table(['項目', '內容'], evo)]
    if L['labor']:
        body += ['## 家園工作', '', table(['工作', '初始評分（世界等級 1）'],
                                       [[f"[{x['work']}](/kibo/work/#{x['work']})", f"{x['min']}–{x['max']}"] for x in L['labor']])]
    if L['talents']:
        body += ['## 家園天賦', '', table(['天賦', '工作', '效果（第 1 級）', '第 2、3 級'], [
            [t['name'], t['work'], game_text(t['levels'][0]), talent_up(t)] for t in L['talents']])]
    if L['ranch']:
        body += ['## 牧場產物', '', table(['產物', '數量', '間隔'],
                                       [[x['name'], x['count'], f"每 {x['minutes']} 分鐘"] for x in L['ranch']])]
    azd_body, azd_sources, azd_applies = kibo_azd(k)
    body += azd_body
    applies = KIBO_APPLIES
    if any(x['status'] != 'official' for x in L['skills'] + L['traits']):
        applies += '；台服客戶端未收錄的文字為國服原文轉為繁體字'
    if L['talents']:
        applies += '；家園天賦文字為國服原文轉為繁體字'
    applies += '；' + azd_applies
    sources = [launch_source('pet', k['id'], k['name_tw'])] + azd_sources
    aliases = [k['name_cn'], k.get('name_en'), more['ja']] + ([o['name_tw'], o['name_cn']] if o else [])
    if ex:
        aliases += [f"{OWNERS[ex['hero']][0]}的專屬奇波", f"{OWNERS[ex['hero']][2]}专属奇波"]
    head = front(k['name_tw'], desc, applies,
                 '進化後是另一隻奇波，有自己的技能、特性與家園工作；技能倍率為技能等級 1 的數值。',
                 sources, aliases=aliases, verified=LSRC['read'])
    return head + '\n' + '\n'.join(body)


def kibo_index(kibo):
    rows = [[kibo_link(k), k['element'], k['stage'], k['tag'], '、'.join(k['work']), '有' if k['shiny'] else ''] for k in kibo]
    head = front('奇波列表', f'《藍色星原：旅謠》的 {len(kibo)} 隻奇波，分屬火、水、風、雷、冰、木、地、光、暗九種屬性。',
                 KIBO_LIST_APPLIES,
                 '同一系列的幼年期與成熟期是不同的奇波，各有自己的技能與家園工作；「（特殊）」是劇情用的另一個版本。',
                 [KIBO_LAUNCH_SOURCE],
                 aliases=['奇波一覽', '奇波图鉴', 'Kibo list'], verified=LSRC['read'])
    return head + '\n## 奇波\n\n' + table(['奇波', '屬性', '階段', '定位', '家園工作', '異色'], rows)


def kibo_work(kibo):
    jobs = {}
    for k in kibo:
        for w in k['work']:
            jobs.setdefault(w, []).append(k)
    order = sorted(jobs, key=lambda w: -len(jobs[w]))
    # Home talents: one row per talent and work (小胃口的好帮手 names another facility for each
    # work); every Kibo that can carry it is counted.
    talents = {}
    for k in kibo:
        for t in k['L']['talents']:
            row = talents.setdefault((t['work'], t['name']), {'t': t, 'n': 0})
            if row['t']['levels'] != t['levels']:
                sys.exit(f"talent {t['name']} ({t['work']}): two texts")
            row['n'] += 1
    trows = [[f"[{w}](#{w})", t['t']['name'], game_text(t['t']['levels'][0]), talent_up(t['t']), t['n']]
             for w in order for (w2, _), t in talents.items() if w2 == w]
    head = front('家園工作查詢', '《藍色星原：旅謠》奇波的家園工作：耕作、澆水、照料、採礦、伐木等，每隻奇波能做的工作與評分不同。',
                 KIBO_LIST_APPLIES + '；家園天賦文字為國服原文轉為繁體字',
                 '初始評分是世界等級 1 的範圍，隨已解鎖的最高世界等級提高；家園天賦是個體可能帶的天賦，不是每隻都有。',
                 [KIBO_LAUNCH_SOURCE],
                 aliases=['家园工种', '奇波 家園 工作', '哪隻奇波會澆水', '奇波 工作評分', '家园天赋', '奇波 家園天賦'],
                 verified=LSRC['read'])
    summary = table(['工作', '奇波數'], [[f'[{w}](#{w})', len(jobs[w])] for w in order])
    parts = [head, '\n## 各工作的奇波數', '', summary, '## 家園天賦', '',
             table(['工作', '天賦', '效果（第 1 級）', '第 2、3 級', '奇波數'], trows)]
    for w in order:
        rows = []
        score = lambda k: next(x for x in k['L']['labor'] if x['work'] == w)
        for k in sorted(jobs[w], key=lambda k: (-score(k)['max'], -score(k)['min'])):
            x = score(k)
            rows.append([kibo_link(k), k['element'], k['stage'], f"{x['min']}–{x['max']}", '、'.join(y for y in k['work'] if y != w)])
        parts += [f'## {w}', '', table(['奇波', '屬性', '階段', '初始評分', '其他工作'], rows)]
    return '\n'.join(parts)


# The team's letter of 2026-12-07: what the build in play changed and what 1.1 plans. Pages take
# from it only what holds in the build in play.
LETTER = {'title': '《藍色星原：旅謠》公測版本 項目組來信（台港澳官方網站，2026-12-07）',
          'url': 'https://azurpromilia.jimi-global.com/home/news/detail/918296694548992000'}


def kibo_riding(kibo):
    ride = [k for k in kibo if k['ride']]
    rarity = {k['ride']['saddle']['rarity'] for k in ride}
    if rarity != {'5星'}:
        sys.exit(f'saddle rarities {rarity}: the riding page says every saddle is 五星')
    head = front('騎乘查詢', f'《藍色星原：旅謠》有 {len(ride)} 隻奇波可以騎乘，每隻要用牠專用的鞍具。',
                 f"公測 1.0 的遊戲資料：國服 PC 客戶端 {LSRC['client']}（資源 {LSRC['package']}），"
                 f"奇波、鞍具與材料的名稱為台服客戶端（資源 {LSRC['tw_package']}）的原文，由星原檔案室解出，{LSRC['read']} 讀取；"
                 '鞍具製造的入口依官方 2026-12-07 的項目組來信',
                 '一種鞍具只對應一隻奇波，進化前後也不通用。',
                 [KIBO_LAUNCH_SOURCE, {'title': f"星原檔案室：物品（國服公測 {LSRC['client']}，資源 {LSRC['package']}；{LSRC['read']} 讀取）",
                                       'url': 'https://promilia.wiki/zh-Hant/items'}, LETTER],
                 aliases=['奇波 騎乘', '坐騎', '坐骑', '鞍具', '哪些奇波可以騎', '飛行坐騎', '會飛的奇波'], verified=LSRC['read'])
    rows = [[kibo_link(k), k['element'], k['size'], k['stage'], '、'.join(k['ride']['movement']), k['ride']['saddle']['name'],
             '、'.join(f"{m['name']} ×{m['count']}" for m in k['ride']['saddle']['materials'])] for k in ride]
    lead = '鞍具都是五星。'
    return (head + '\n## 可騎乘的奇波\n\n' + lead + '\n\n' + table(['奇波', '屬性', '體型', '階段', '移動方式', '鞍具', '製作材料'], rows)
            + '\n- 坐騎輪盤有「鞍具製造」入口，可直接打開鞍具製造介面。\n')


ELEMENT_SLUG = {'火': 'fire', '水': 'water', '風': 'wind', '雷': 'thunder', '冰': 'ice', '木': 'wood', '地': 'earth', '光': 'light', '暗': 'dark', '無': 'none'}


def kibo_by_element(kibo):
    """Element -> Kibo; a Kibo of two elements is listed under each."""
    by = {}
    for k in kibo:
        for e in k['element'].split('、'):
            by.setdefault(e, []).append(k)
    return {e: by[e] for e in ELEMENTS if e in by}


def kibo_elements(kibo):
    """The summary page: how many Kibo per element, each linking its element page."""
    by = kibo_by_element(kibo)
    head = front('屬性查詢', '《藍色星原：旅謠》的奇波分九種屬性：火、水、風、雷、冰、木、地、光、暗，部分奇波兼有兩種。',
                 KIBO_LIST_APPLIES, '一隻奇波可以有兩種屬性，因此各屬性的奇波數相加多於奇波總數；奇波的屬性決定牠技能的傷害屬性，與角色的屬性分開計算。',
                 [KIBO_LAUNCH_SOURCE],
                 aliases=['奇波 属性', '奇波 元素'], verified=LSRC['read'])
    rows = [[f'[{e}屬性奇波](/kibo/elements/{ELEMENT_SLUG[e]}/)', len(by[e])] for e in by]
    return head + '\n' + table(['屬性', '奇波數'], rows)


def kibo_element_page(e, ks):
    head = front(f'{e}屬性奇波', f"《藍色星原：旅謠》的 {len(ks)} 隻{e}屬性奇波，其中 {sum(bool(k['ride']) for k in ks)} 隻可以騎乘。",
                 KIBO_LIST_APPLIES,
                 '部分奇波兼有兩種屬性；同一系列進化前後是不同的奇波，各有自己的技能與家園工作。',
                 [KIBO_LAUNCH_SOURCE],
                 aliases=[f'{e}屬性奇波', tw2s.convert(f'{e}屬性奇波'), f'{e}系奇波'], verified=LSRC['read'])
    rows = [[kibo_link(k), k['element'], k['stage'], k['tag'], '、'.join(k['work']), '可' if k['ride'] else ''] for k in ks]
    return head + '\n' + f'## {e}屬性奇波\n\n' + table(['奇波', '屬性', '階段', '定位', '家園工作', '騎乘'], rows)


def lingzi_page(items, texts, intro, launch=False):
    rows = [[x['name_tw'], x['class'] or '', f"{x['stat']} {x['stat_1']} → {x['stat_100']}",
             f"{x['hp_100']} / {x['atk_100']} / {x['def_100']}",
             f"**{texts[x['name_tw']]['skill']}** 一星：{game_text(texts[x['name_tw']]['one'])} 滿星：{game_text(texts[x['name_tw']]['full'])}"] for x in items]
    sources = ([{'title': f"星原檔案室：靈子（國服公測 {LSRC['client']}，資源 {LSRC['package']}；{LSRC['read']} 讀取）",
                 'url': 'https://promilia.wiki/zh-Hant/soulessence'}] if launch else
               [{'title': 'BWIKI：靈子分類', 'url': BWIKI + quote('Category:灵子')}])
    sources.append({'title': '《藍色星原：旅謠》「恆序觀測」玩法機率公告（台港澳官方網站，2026-11-26）：靈子的台服名稱',
                    'url': 'https://azurpromilia.jimi-global.com/home/news/detail/912439441941991424'})
    applies = (f"公測 1.0 的遊戲資料：國服 PC 客戶端 {LSRC['client']}（資源 {LSRC['package']}），靈子名稱為台服客戶端（資源 {LSRC['tw_package']}）的原文，"
               f"由星原檔案室解出，{LSRC['read']} 讀取；共 {len(items)} 種靈子" if launch else
               f"BWIKI 整理的遊戲資料（三測），2026-11-22 讀取；共 {len(items)} 種靈子")
    head = front('靈子', intro['description'], applies, intro['caveat'], sources,
                 aliases=['灵子', '靈子 是什麼', '靈子列表', '靈子 專武'], verified=LSRC['read'] if launch else None)
    parts = [head, '\n## 數值與取得', '', intro['lead'], '']
    for r in ('SSR', 'SR', 'R'):
        group = [row for row, x in zip(rows, items) if x['rarity'] == r]
        if group:
            parts += [f'## {r} 靈子', '', f'共 {len(group)} 種。', '',
                      table(['靈子', '職業', '副屬性（等級 1 → 100）', '生命 / 攻擊 / 防禦（等級 100）', '技能（一星，滿星）'], group)]
    return '\n'.join(parts)


# ---------------------------------------------------------------- element advantage

def elements_page():
    e = load('elements.json')
    order = e['order']

    def rate(atk, enemy):
        return 25 if enemy in e['strong'][atk] else -25 if enemy in e['weak'][atk] else 0
    single = [[a, '、'.join(e['strong'][a]) or '—', '、'.join(e['weak'][a]) or '—'] for a in order + ['無']]
    pairs = [(x, y) for i, x in enumerate(order) for y in order[i + 1:]]
    dual = [[f'{x}、{y}'] + [f'{100 + rate(a, x) + rate(a, y)}%' for a in order] for x, y in pairs]
    head = front('屬性克制', '《藍色星原：旅謠》的屬性克制：七種屬性各克制兩種、被兩種克制，光與暗互相克制，無屬性不克制也不被克制。',
                 f"克制關係為公測 1.0 的遊戲內教學（國服 PC 客戶端 {LSRC['client']}，資源 {LSRC['package']}，由星原檔案室解出，{LSRC['read']} 讀取）；"
                 '傷害倍率為公測前測試版的資料，2026-11-25 讀取，BWIKI 與日服 wikiru 的表相同',
                 '克制時傷害 +25%、被克時 −25%；敵人有兩種屬性時兩者分別計算後相加，範圍是 50% 到 150%。',
                 [{'title': f"星原檔案室：教程「元素屬性」與其克制圖（國服公測 {LSRC['client']}，資源 {LSRC['package']}；{LSRC['read']} 讀取）",
                   'url': 'https://promilia.wiki/guide/5401'},
                  {'title': f"星原檔案室：教程「元素屬性·複數屬性」（國服公測 {LSRC['client']}，資源 {LSRC['package']}；{LSRC['read']} 讀取）",
                   'url': 'https://promilia.wiki/guide/5405'}, *e['sources']],
                 aliases=['屬性相剋', '元素克制', '属性相性表', 'element weakness'], verified=LSRC['read'])
    body = ['## 單一屬性', '', table(['攻擊屬性', '傷害 125% 的敵人屬性', '傷害 75% 的敵人屬性'], single),
            '## 雙屬性敵人', '', table(['敵人屬性'] + [f'{a}攻擊' for a in order], dual)]
    return head + '\n' + '\n'.join(body)


# ---------------------------------------------------------------- the home (家園)

VIDEO_XWH = {'title': '【蓝色星原】刷金装前必看！50级金装讲解/强化熔炼/刷取/微粒避坑干货攻略分享（Bilibili，小问号Official，2026-12-06）',
             'url': 'https://www.bilibili.com/video/BV1Q9CuzuEiH/'}
VIDEO_CD_GEAR = {'title': '【藍色星原：旅謠】先繼承再升星＝白虧1萬尤尼！50級金裝怎麼養、去哪刷一次講清楚（YouTube，CD喜德，2026-12-10）',
                 'url': 'https://www.youtube.com/watch?v=fmXSMwq1pls'}
VIDEO_CD_HOME = {'title': '【藍色星原：旅謠】加工設施別放奇波！飽食度、家園幣、罷工一次解決｜種田順序＋閃亮奇珍兌換順序（YouTube，CD喜德，2026-12-06）',
                 'url': 'https://www.youtube.com/watch?v=TMIjQOHJttg'}
FN_XWH = f"[小问号Official，刷金装前必看（Bilibili，簡體中文，2026-12-06）：5:24 起的熔煉、8:25 起的元素石爐]({VIDEO_XWH['url']})"
FN_CD_GEAR = f"[CD喜德，50級金裝怎麼養（YouTube，2026-12-10）：4:44 起的熔煉、7:06 起的元素微粒]({VIDEO_CD_GEAR['url']})"
FN_CD_HOME = f"[CD喜德，加工設施別放奇波（YouTube，2026-12-06）：5:13 起的料理星級、5:47 起的貨品出售]({VIDEO_CD_HOME['url']})"
NGA_HOME = {'title': '蓝原数据机制导论（NGA 玩家社區，666bj，2026-11-26）：PART 06 家园系统', 'url': 'https://bbs.nga.cn/read.php?tid=47985685'}
VIDEO_HOME = {'title': '【蓝色星原】一键毕业家园！最细最全萌新家园系统全解！（Bilibili，春風滿馬，2026-11-26）',
              'url': 'https://www.bilibili.com/video/BV1yky2zKEAu/'}


def housing_page(kibo):
    """The home. Gathering outputs and the pasture: the launch build (records/launch.json: home,
    and each Kibo's ranch). Which work a facility takes: the launch Kibo talents where their text
    names the facility (派駐於林果園時), else 666bj's table (footnote 1). Processing outputs:
    春風滿馬's chart (records/housing.json)."""
    h = load('housing.json')
    by_name = {f['name_tw']: f for f in h['facilities']}
    talk = {}  # work -> the text of its talents
    for k in kibo:
        for t in k['L']['talents']:
            talk[t['work']] = talk.get(t['work'], '') + ''.join(t['levels']).replace('臺', '台')  # s2tw writes 臺

    def work(name, f):
        named = all((name.endswith('礦場') and '礦場' in talk.get(w, '')) or name in talk.get(w, '') for w in f['work'])
        return '、'.join(f'[{w}](/kibo/work/#{w})' for w in f['work']) + ('' if named else '[^1]')

    def made(f):
        out = '、'.join(o['name_tw'] for o in f.get('outputs', [])) or f.get('text', '')
        return out + (f"；{f['note']}" if f.get('note') else '')
    gather = []
    for g in LAUNCH_DATA['home']['gathering']:
        f = by_name.get(g['name']) or (by_name['礦場'] if g['name'].endswith('礦場') else None)
        if not f:
            sys.exit(f"home: gathering facility {g['name']} has no work in records/housing.json")
        out = '、'.join(x['name'] for x in g['products'] if not x['rare'])
        rare = '、'.join(x['name'] for x in g['products'] if x['rare'])
        gather.append([g['name'], work(g['name'], f), out + (f'；偶爾產出{rare}' if rare else '')])
    gather.sort(key=lambda r: (0 if r[0] == '林果園' else 1 if r[0].endswith('礦場') else 2, r[0] == '星輝礦場'))
    gather += [[f['name_tw'], work(f['name_tw'], f), made(f)] for f in h['facilities']
               if f['group'] == '採集' and f['name_tw'] in ('牧場', '農場')]
    process = [[f['name_tw'], work(f['name_tw'], f), made(f)] for f in h['facilities'] if f['group'] == '加工']
    # The pasture: each Kibo's ranch products. Those every 12 or 18 minutes, one at a time, by 族;
    # the others by product.
    common = lambda x: x['count'] == 1 and x['minutes'] in (12, 18)
    if any(x['minutes'] not in (12, 18) and x['count'] == 1 and x['minutes'] != 120 for k in kibo for x in k['L']['ranch']):
        sys.exit('home: a ranch product at an interval the page does not describe')
    families = {}
    for k in kibo:
        if not any(common(x) for x in k['L']['ranch']):
            continue
        fam = families.setdefault(k['race'].split('·')[-1], {'n': 0, 'drops': {}})
        fam['n'] += 1
        for x in k['L']['ranch']:
            if common(x):
                fam['drops'][x['name']] = 1
    used = {}  # pasture product -> the gear pieces whose enhancement takes it
    for i in LAUNCH_DATA['gear']['items'].values():
        for c in gear_upgrade(i)['ranch']:
            used.setdefault(c['name'], set()).add(i['name'])
    fam_rows = [[name, '、'.join(f['drops']), f['n'], len(set().union(*(used.get(d, set()) for d in f['drops'])))]
                for name, f in sorted(families.items(), key=lambda x: -x[1]['n'])]
    unused = [r[0] for r in fam_rows if r[3] == 0]
    other = {}
    for k in kibo:
        for x in k['L']['ranch']:
            if not common(x):
                other.setdefault((x['name'], x['count'], x['minutes']), []).append(k)
    every = lambda m: f'每 {m // 60} 小時' if m % 60 == 0 else f'每 {m} 分鐘'
    other_rows = [[n, c, every(m), '、'.join(kibo_link(k) for k in ks)] for (n, c, m), ks in other.items()]
    # The totems: every element totem has one table of levels, the 活力 totem another value column;
    # stop when a totem differs from that shape.
    tot = LAUNCH_DATA['home']['totems']
    pct = [t for t in tot if t['ratio']]
    hp = [t for t in tot if not t['ratio']]
    if len(hp) != 1 or len(pct) != 9 or any(
            [(x['level'], x['to_next']) for x in t['levels']] != [(x['level'], x['to_next']) for x in tot[0]['levels']]
            or (t['ratio'] and t['levels'] != pct[0]['levels']) for t in tot):
        sys.exit('home: the totems no longer share one table of levels')
    num = lambda v: f'{v:g}'
    totem_rows = [[t['name'], t['effect']] for t in tot]
    level_rows = [[a['level'], f"{num(a['value'])}%", num(b['value']), a['to_next'] or '—']
                  for a, b in zip(pct[0]['levels'], hp[0]['levels'])]
    coins = sum(x['to_next'] or 0 for x in tot[0]['levels'])
    store, permit = LAUNCH_DATA['home']['element_storage'], LAUNCH_DATA['home']['permit']
    # The element stove (records/azurdata.json): the table below holds only while the recipes keep
    # these rates: 3 of another ordinary element, 1 of light or dark, 10 of an ordinary element for
    # light or dark, 3 of the other of light and dark.
    plain, ld = [str(i) for i in range(700, 707)], ['707', '708']
    for r in AZD['element_stove']:
        got = {f['id']: f['count'] for f in r['from']}
        want = ({i: 3 for i in plain if i != r['out_id']} | {i: 1 for i in ld}) if r['out_id'] in plain else \
               ({i: 10 for i in plain} | {i: 3 for i in ld if i != r['out_id']})
        if got != want:
            sys.exit(f"element stove {r['out']}: {got}")
    stove_seconds = {r['seconds'] for r in AZD['element_stove']}
    if len(stove_seconds) != 1:
        sys.exit(f'element stove: times {stove_seconds}')
    stove_seconds = stove_seconds.pop()
    body = [
        '## 採集設施', '', table(['設施', '奇波的工作', '產出'], gather),
        '- 採集設施只在派駐做該工作的奇波時產出。',
        f"- {store['name']}放在家園後，各屬性元素微粒的儲存上限各提高 {store['per_element']}。",
        '- 春風滿馬的影片說投食點也產蛋與奶，且要先在牧場配置奇波才會產出；公測的遊戲資料把新鮮的蛋與醇厚的奶列為部分奇波的牧場產物。', '',
        '## 加工設施', '', table(['設施', '奇波的工作', '產出[^2]'], process),
        '- 加工設施有較大的版本：熔煉鋪、製革鋪、紡織鋪、工作室與料理鋪，各只能建一座，做比熔爐、製革台、紡車、工作台與烹飪鍋更高級的產物。',
        '- 加工設施沒有派駐奇波時也會加工，只是很慢。[^2]',
        '- 孵化樁孵一顆奇波蛋要 5 小時，派駐的奇波照料評分越高越快。',
        '- 鍛造鋪隨機產出裝備；用織造圖譜可指定產出的裝備。',
        '- 奇波工作會消耗飽腹值，餓了會到奇波餐桌吃那裡的料理；料理由烹飪鍋做。', '',
        '## 牧場', '',
        '- 牧場有兩種奇波：做照料的奇波照顧牧場，放牧的奇波產出材料。',
        '- 放牧的奇波大多依族產出兩種材料，每 12 或 18 分鐘各產出 1 個，間隔依奇波而定：', '',
        table(['族', '產物', '奇波數', '用於強化的裝備數'], fam_rows),
        f"- 裝備強化消耗的牧場產物見[裝備的強化材料](/systems/gear/#強化材料)；{'與'.join(unused)}的產物不用於任何裝備的強化。",
        '- 部分奇波另外產出：', '',
        table(['產物', '數量', '間隔', '奇波'], other_rows),
        '## 農場', '',
        '- 農場的田地要搭配耕作小屋，奇波才會自動耕作：做耕作的奇波播種、收割，做澆水的奇波灌溉。',
        '- 一開始只有旱田；家園等級提高後有良田，產量較高，可種特殊果樹。',
        '- 因子果樹的種子要手動種植，耕作小屋不會自動播種。',
        '- 作物有做料理的麥子，以及加工成布料的月麻、棉花。', '',
        '## 圖騰', '',
        '- 圖騰放在家園後，全隊獲得它的效果：', '',
        table(['圖騰', '全隊效果'], totem_rows),
        f"- 每座圖騰都是 1 到 {len(tot[0]['levels'])} 級，用{permit['currency']}升級；九座屬性圖騰的數值相同：", '',
        table(['等級', '屬性傷害增幅', '最大生命值（活力圖騰）', f"升到下一級的{permit['currency']}"], level_rows),
        f"- 一座圖騰從 1 級升到 {len(tot[0]['levels'])} 級共 {coins} {permit['currency']}。", '',
        '## 家園等級', '',
        '- 家園等級提高後，作物的品質、可派駐奇波的數量上限、田地數量上限與奇波餐桌的食物上限都隨之提高；各級的經驗、上限與獎勵見[家園等級](/systems/home-level/)。',
        f"- 擴建家園要把{permit['name']}交給栗栗花；{permit['name']}在「{permit['shop']}」以 {permit['price']} {permit['currency']}購買，"
        f"星識等級 {permit['unlock_level']} 級起可買。", '',
        '## 大地圖的設施', '',
        '- 在大地圖上解鎖的設施永久提高家園對應原料的產能，不必派駐奇波。', '',
        '## 元素微粒兌換', '',
        f"- 元素石爐把一種元素微粒換成另一種，每換 1 個 {stove_seconds} 秒：", '',
        table(['消耗', '換得', '比例'], [
            ['地、水、火、風、冰、雷、木元素微粒之一', '這七種的另一種', '3 換 1'],
            ['光元素微粒或暗元素微粒', '另一種（光換暗、暗換光）', '3 換 1'],
            ['地、水、火、風、冰、雷、木元素微粒之一', '光元素微粒或暗元素微粒', '10 換 1'],
            ['光元素微粒或暗元素微粒', '地、水、火、風、冰、雷、木元素微粒之一', '1 換 1']]),
        '## 貨品出售', '',
        f"- 貨品出售每週的所得有上限 {AZD['home_sell_limit']}；出售介面寫作「本週獲得上限」。[^3]", '',
        '## 料理星級', '',
        '- 料理的星級由材料星級之和除以材料種類數算出：4 星、4 星、5 星三種材料除得 4.33，做出 4 星，有機率 5 星；'
        '3 星、3 星、4 星除得 3.33，做出 3 星，有機率 4 星；1 星、4 星、5 星除得 3.33，做出 3 星。[^3]', '',
        # Facts from one player's guide alone carry a footnote that links it (../AGENTS.md, Visible page).
        f"[^1]: [666bj，蓝原数据机制导论 PART 06 家园系统（NGA 玩家社區，簡體中文，2026-11-26）]({NGA_HOME['url']})",
        f"[^2]: [春風滿馬，家園系統全解影片]({VIDEO_HOME['url']})與[置頂的家園設施與奇波圖]({VIDEO_HOME['url']}#reply325160025184)（Bilibili，2026-11-26）",
        f"[^3]: {FN_CD_HOME}", '',
    ]
    head = front('家園', '《藍色星原：旅謠》的家園：奇波在採集、加工、牧場與農場設施工作，產出星結卡、靈子、裝備與料理的材料。',
                 f"公測 1.0 的遊戲資料：國服 PC 客戶端 {LSRC['client']}（資源 {LSRC['package']}），由星原檔案室解出，{LSRC['read']} 讀取；"
                 '設施的工作與加工產出另依公測首日的兩份玩家整理（NGA、Bilibili，2026-11-26）；因子果樹的播種依官方 2026-12-07 的項目組來信；'
                 f"元素微粒兌換與出售上限依{AZD_APPLIES}；料理星級與出售介面的文字依一支玩家影片（YouTube，2026-12-06）",
                 '採集設施只在派駐做該工作的奇波時產出；公測的礦場分成五座，各出不同的礦石。',
                 [{'title': f"星原檔案室：家園（國服公測 {LSRC['client']}，資源 {LSRC['package']}；{LSRC['read']} 讀取）",
                   'url': 'https://promilia.wiki/home'},
                  KIBO_LAUNCH_SOURCE, GEAR_LAUNCH_SOURCE,
                  {'title': '《藍色星原：旅謠》| 公測前瞻節目回顧（YouTube，藍色星原旅謠官方頻道，2026-11-20）：30:40 起的家園',
                   'url': 'https://www.youtube.com/watch?v=1mlQZJMWxOo&t=1840s'},
                  NGA_HOME, VIDEO_HOME, {'title': '春風滿馬置頂的家園設施與奇波圖（Bilibili，2026-11-26）',
                                         'url': 'https://www.bilibili.com/video/BV1yky2zKEAu/#reply325160025184'}, LETTER,
                  azd_source('apc/home_recipes.json', '元素石爐的配方'), azd_source('CN/tables/game.json', 'HOME_EXCHANGE_SELL_LIMIT'),
                  VIDEO_CD_HOME],
                 aliases=['家园', '家園系統', '家园系统', '家園設施', '家园设施', '蓝原家园', '奇波 牧場 產出', '家園 礦場',
                          '家園 圖騰', '家园 图腾', '圖騰 升級', '家園擴建許可', '家园扩建许可', '元素微粒 儲存上限',
                          '元素微粒 兌換', '元素微粒 兑换', '元素石爐', '元素石炉', '料理星級', '料理星级',
                          '貨品出售 上限', '家園幣 每週上限', '家园币 每周上限'],
                 verified=LSRC['read'])
    return head + '\n' + '\n'.join(body)


# ---------------------------------------------------------------- gear (裝備)

NGA_GEAR = {'title': '蓝原数据机制导论（NGA 玩家社區，666bj，2026-11-26）：7.5 装备品级成长体系、9.3 套装效果速查表',
            'url': 'https://bbs.nga.cn/read.php?tid=47985685'}
VIDEO_LAOER = {'title': '【蓝色星原：旅谣】公测入坑指南（Bilibili，打遊戲的老二，2026-11-27）：17:09 起的裝備系統',
               'url': 'https://www.bilibili.com/video/BV1Wey6z7E8p/?t=1029'}
VIDEO_MIANBEI = {'title': '【蓝色星原】涂山小玉攻略！（Bilibili，叫我棉被，2026-11-27）：2:30 的長空協奏 4 件套畫面',
                 'url': 'https://www.bilibili.com/video/BV1VQ1WzRER9/?t=150'}
VIDEO_OFFICIAL = {'title': '《藍色星原：旅謠》| 公測前瞻節目回顧（YouTube，藍色星原旅謠官方頻道，2026-11-20）：31:20 起的裝備製作',
                  'url': 'https://www.youtube.com/watch?v=1mlQZJMWxOo&t=1880s'}
STARS = {'5星': '五星', '4星': '四星', '3星': '三星', '2星': '二星', '1星': '一星'}


def link_item(name):
    """黃玉 comes from the home's mines; other returns are plain names."""
    return f'[{name}](/systems/housing/#採集設施)' if name == '黃玉' else name
GEAR_SLOTS = ['武器', '上裝', '下裝', '耳環', '戒指']
ROMAN = ['Ⅰ', 'Ⅱ', 'Ⅲ', 'Ⅳ', 'Ⅴ']


def gear_page():
    """systems/gear from the launch build (records/launch.json `gear`, pipeline/build_launch.py).
    The rules of 繼承 and of affix levels summed across gear rest on players' guides (footnotes)."""
    G = LAUNCH_DATA['gear']
    items, sets = list(G['items'].values()), G['sets']
    rarities = sorted({i['rarity'] for i in items}, reverse=True)
    diffs = {}
    for r in rarities:
        lv = {o[-1] for i in items if i['rarity'] == r for o in i['obtain'] if o.startswith('委託') and o[-1] in ROMAN}
        if lv:
            diffs[r] = lv
    stat = lambda i: '；'.join(f"{s['stat']} {s['lv0']} → {s['max']}" for s in i['main'])
    obtain = lambda i: '、'.join(x.replace('委託-', '委託 ') for x in i['obtain'])
    affixes = lambda i: '、'.join(f"{a['name']} {a['level']}" for a in i['entries'])
    slot_rows = [[s] + [sum(1 for i in items if i['slot'] == s and i['rarity'] == r) or '—' for r in rarities] for s in GEAR_SLOTS]
    cap_rows = [[STARS.get(r, r), '、'.join(str(c) for c in sorted({i['max_level'] for i in items if i['rarity'] == r})),
                 '、'.join(str(c) for c in sorted({i['max_star'] for i in items if i['rarity'] == r})),
                 '、'.join(sorted({'、'.join(map(str, i['copies'])) for i in items if i['rarity'] == r}))] for r in rarities]
    # Enhancement: 靈粹 and 尤尼 per rarity (the same for every piece of it), the rest per piece.
    up = {id(i): gear_upgrade(i) for i in items}
    cost_rows = []
    for r in rarities:
        common = {tuple((c['name'], c['quantity']) for c in sorted(up[id(i)]['common'], key=lambda c: c['name'] == '尤尼'))
                  for i in items if i['rarity'] == r}
        if len(common) != 1:
            sys.exit(f'gear {r}: pieces of one rarity with other 靈粹 or 尤尼')
        common = next(iter(common))
        cost_rows.append([STARS.get(r, r), '、'.join(f'{n} {q}' for n, q in common if n != '尤尼'),
                          next(q for n, q in common if n == '尤尼')])
    nranch = {r: {len(up[id(i)]['ranch']) for i in items if i['rarity'] == r} for r in rarities}
    if any(len(v) != 1 or len(up[id(i)]['element']) != 1 for v in nranch.values() for i in items):
        sys.exit('gear: a rarity with pieces of other counts of pasture products, or a piece without one particle')
    two = [STARS[r] for r in rarities if nranch[r] == {2}]
    one = [STARS[r] for r in rarities if nranch[r] == {1}]
    qty = lambda cs: '、'.join(f"{c['name']} {c['quantity']}" for c in cs)
    upgrade_rows = [[i['name'], i['slot'], STARS.get(i['rarity'], i['rarity']), qty(up[id(i)]['ranch']), qty(up[id(i)]['element'])]
                    for r in rarities for slot in GEAR_SLOTS for i in items if i['rarity'] == r and i['slot'] == slot]
    set_rows = []
    for s in sets:
        pieces = [i for i in items if i['set'] == s['name']]
        by_slot = '；'.join(f"{slot}：{'、'.join(i['name'] for i in pieces if i['slot'] == slot)}"
                           for slot in GEAR_SLOTS if any(i['slot'] == slot for i in pieces))
        set_rows.append([s['name'], game_text(s['two']), game_text(s['four']), by_slot])
    seen, affix_rows = set(), []
    for i in items:
        for a in i['entries']:
            if (a['name'], a['level']) not in seen:
                seen.add((a['name'], a['level']))
                affix_rows.append([a['name'], a['level'], game_text(a['text'])])
    affix_rows.sort(key=lambda r: (r[0], r[1]))

    def slot_table(slots):
        rows = [[i['name'], i['slot'], STARS.get(i['rarity'], i['rarity']), i['set'] or '—', stat(i), affixes(i), obtain(i)]
                for r in rarities for i in items if i['slot'] in slots and i['rarity'] == r]
        return table(['裝備', '部位', '稀有度', '套裝', '主屬性（強化 0 → 滿級）', '詞條與等級', '取得'], rows)
    weapons = [[i['name'], STARS.get(i['rarity'], i['rarity']), stat(i), affixes(i), obtain(i)]
               for r in rarities for i in items if i['slot'] == '武器' and i['rarity'] == r]
    quality = '、'.join(f"{q['name']} {q['multiplier']:g} 倍" for q in G['quality'])
    body = [
        '## 部位', '',
        table(['部位'] + [STARS.get(r, r) for r in rarities], slot_rows),
        '- 上裝、下裝、耳環、戒指屬於套裝，穿同一套的 2 件或 4 件有套裝效果；武器不屬於任何套裝。',
        '- 每件裝備都是全職業通用。', '',
        '## 品級', '',
        f'- 同名裝備有五種品級，主屬性依品級乘上倍率：{quality}。下方表中的主屬性是乘上倍率前的數值。', '',
        '## 強化與升星', '',
        table(['稀有度', '強化上限', '升星上限', '每升 1 星消耗的同名裝備'], cap_rows),
        '- 強化到上限共消耗的靈粹與尤尼，同一稀有度的每件裝備相同：', '',
        table(['稀有度', '靈粹', '尤尼'], cost_rows),
        f"- 強化另外消耗一種元素微粒與牧場產物：{'、'.join(two)}裝備用兩種牧場產物，{'、'.join(one)}裝備用一種；各件用哪些見[強化材料](#強化材料)。",
        '- 升星依序解鎖詞條，或提高詞條等級；表中「詞條與等級」依解鎖順序排列，五星裝備的第一個詞條不需升星。',
        '- 繼承：低品級裝備的強化與升星可以轉到高品級的同名裝備上。[^1][^2]',
        '- 同名詞條的等級在全身的裝備間相加。[^1]', '',
        '## 套裝', '',
        table(['套裝', '2 件', '4 件', '裝備'], set_rows),
        '## 武器', '',
        table(['武器', '稀有度', '主屬性（強化 0 → 滿級）', '詞條與等級', '取得'], weapons),
        '## 上裝與下裝', '', slot_table({'上裝', '下裝'}),
        '## 耳環與戒指', '', slot_table({'耳環', '戒指'}),
        '## 強化材料', '',
        '- 每件裝備從強化 0 到上限共消耗的牧場產物與元素微粒；牧場產物由放牧的奇波產出（[家園的牧場](/systems/housing/#牧場)）。', '',
        table(['裝備', '部位', '稀有度', '牧場產物', '元素微粒'], upgrade_rows),
        '## 詞條', '',
        table(['詞條', '等級', '效果'], affix_rows),
        '## 製作', '',
        '- 通關某一難度的裝備副本（委託，例如烈炎之佑、蒼雷之衛）後，就能在家園的鍛造鋪製作這個副本可能掉落的裝備；武器與防具在同一處製作。',
        '- ' + '；'.join(f"{STARS[r]}裝備出自{'、'.join(sorted(lv, key=ROMAN.index))}難度的委託" for r, lv in diffs.items()) + '。', '',
        '## 熔煉', '',
        '- 熔煉把裝備分解成材料，每件依稀有度返還：', '',
        table(['稀有度', '每件返還'], [[STARS[x['rarity']], f"{link_item(x['item'])} ×{x['count']}"] for x in AZD['gear_smelt']]),
        '- 強化過的裝備熔煉時，強化消耗的靈粹、元素微粒、牧場產物與尤尼全數退還。',
        '- 熔煉清單預設不列出強化過或升星過的裝備，勾選「強化過」「升星過」後才列出。[^3][^4]',
        '- 升星消耗的尤尼[^3]與升星材料[^4]不退還。',
        '- 升過星的裝備，返還按本體加升星時消耗的裝備件數計算，例如升 1 星的五星裝備算 2 件，退 10 個黃玉。[^3][^4]', '',
        # Facts from one player's guide alone carry a footnote that links it (../AGENTS.md, Visible page).
        f"[^1]: [666bj，蓝原数据机制导论 7.5 装备品级成长体系（NGA 玩家社區，簡體中文，2026-11-26）]({NGA_GEAR['url']})",
        f"[^2]: [打遊戲的老二，公测入坑指南，17:09 起的裝備系統（Bilibili，2026-11-27）]({VIDEO_LAOER['url']})",
        f"[^3]: {FN_XWH}", f"[^4]: {FN_CD_GEAR}", '',
    ]
    head = front('裝備', '裝備是角色的武器、上裝、下裝、耳環與戒指五個部位，上裝到戒指四個部位可湊成套裝。',
                 f"公測 1.0 的遊戲資料：國服 PC 客戶端 {LSRC['client']}（資源 {LSRC['package']}），由星原檔案室解出，{LSRC['read']} 讀取；"
                 f"共 {len(items)} 件；繼承與詞條等級相加讀自 NGA 與 Bilibili 的玩家整理（2026-11-26、27），熔煉的返還依{AZD_APPLIES}，熔煉清單與升星讀自 Bilibili 與 YouTube 的兩支玩家影片（2026-12-06、10）",
                 '表中的主屬性是乘上品級倍率前的數值；同名裝備的品級越高，主屬性越高，傳奇品級是 2 倍。',
                 [GEAR_LAUNCH_SOURCE, VIDEO_OFFICIAL, NGA_GEAR, VIDEO_LAOER,
                  azd_source('CN/tables/accessory.json', '熔煉返還 smeltReturn'),
                  azd_source('CN/tables/accessory_level.json', '各強化等級的熔煉返還 return_item'),
                  VIDEO_XWH, VIDEO_CD_GEAR],
                 aliases=['装备', '裝備系統', '装备系统', '套裝', '套装', '裝備套裝', '武器', '詞條', '词条', '升星', '裝備 升星 幾件',
                          '长空协奏', '蓝原 装备', '裝備 品級', '裝備 強化材料', '装备 强化材料', '裝備 牧場材料',
                          '裝備熔煉', '装备熔炼', '熔煉 退還', '熔炼 返还', '裝備分解'],
                 verified=LSRC['read'])
    return head + '\n' + '\n'.join(body)


def entrust_page():
    """委託 and stamina purchases (records/azurdata.json `entrust`)."""
    E = AZD['entrust']

    def reward(x):
        parts = ['、'.join(f"{i['name']} ×{i['count']}" if i['count'] else i['name'] for i in x['items'])]
        if x['gear_sets']:
            parts.append('套裝：' + '、'.join(x['gear_sets']))
        if x['gear_pieces']:
            parts.append('裝備：' + '、'.join(x['gear_pieces']))
        return '；'.join(p for p in parts if p)
    body = ['## 體力購買', '',
            table(['當天第幾次', '獲得原初之流', '價格'],
                  [[b['n'], b['stamina'], f"{b['price']['name']} ×{b['price']['count']}"] for b in E['stamina_buy']])]
    tags = list(dict.fromkeys(m['tag'] for m in E['material']))
    for t in tags:
        rows = [[m['name'], x['diff'], x['level'], x['stamina'], reward(x)] for m in E['material'] if m['tag'] == t for x in m['stages']]
        body += [f'## {t}', '', table(['委託', '難度', '推薦等級', '消耗原初之流', '委託展示的獎勵'], rows)]
        daily = [m['name'] for m in E['material'] if m['tag'] == t and m['daily']]
        if daily:
            body += [f"- {'、'.join(daily)}屬於日常委託。", '']
    body += ['## 往厄殘影', '', table(['委託', '難度', '推薦等級', '消耗原初之流', '委託展示的獎勵'],
                                    [[w['name'], x['diff'], x['level'], x['stamina'], reward(x)] for w in E['weekly'] for x in w['stages']])]
    body += ['## 危機討伐', '', table(['委託', '委託人', '類型', '難度', '開放的星識等級', '推薦隊伍等級', '推薦屬性', '消耗', '委託展示的獎勵'],
                                    [[c['name'], c['npc'], '驚喜' if c['surprise'] else '常規', c['diff'], c['unlock_level'], c['level'], '、'.join(c['elements']),
                                      f"{c['cost']['name']} ×{c['cost']['count']}", reward(c)] for c in E['crisis']])]
    for k in E['keys']:
        n = sum(1 for c in E['crisis'] if c['surprise'] == k['surprise'])
        body += [f"- {k['name']}用於{'類型為驚喜的突發危機討伐（' + str(n) + ' 個）' if k['surprise'] else '常規的危機討伐（' + str(n) + ' 個）'}，"
                 f"領取擊敗首領後掉落的寶物；每週一恢復 {k['weekly']} 枚"
                 + (f"，每週另可從週常活躍寶箱得到 {k['weekly_extra']} 枚" if k['weekly_extra'] else '') + '。']
    body += ['']
    n_mat = len(E['material'])
    keys = list(dict.fromkeys(c['cost']['name'] for c in E['crisis']))
    desc = (f"委託是遊戲中的關卡：{n_mat} 種材料與武備委託、{len(E['weekly'])} 種往厄殘影、{len(E['crisis'])} 個危機討伐，"
            f"各消耗原初之流（體力）或{'、'.join(keys)}。")
    sources = [azd_source('CN/tables/stamina.json', '每天購買體力'),
               azd_source('CN/tables/dungeon_material.json', '基礎材料、首領挑戰、武備獲取'),
               azd_source('CN/tables/dungeon_material_tag.json', '委託分頁'),
               azd_source('CN/tables/dungeon_material_type.json', '委託類別'),
               azd_source('CN/tables/dungeon_material_diff.json', '難度名'),
               azd_source('CN/tables/dungeon_weekly.json', '往厄殘影'),
               azd_source('CN/tables/dungeon_crisiscrusade.json', '危機討伐'),
               azd_source('CN/tables/common_condition.json', '開放條件 2004 星識等級'),
               azd_source('CN/tables/accessory_customed.json', '獎勵中的裝備'),
               azd_source('CN/tables/common_item.json', '道具名稱'),
               azd_source('CN/tables/currency.json', '貨幣名稱'),
               {'title': f"星原檔案室：道具（台服客戶端資源 {LSRC['tw_package']} 的名稱；{LSRC['read']} 讀取）", 'url': 'https://promilia.wiki/zh-Hant/items'},
               GEAR_LAUNCH_SOURCE]
    head = front('委託', desc,
                 f"{AZD_APPLIES}；道具名稱為台服客戶端（資源 {LSRC['tw_package']}）的原文，台服沒有的名稱與委託、貨幣名稱為國服文字轉為繁體字；"
                 f"裝備的套裝名依公測 1.0 的遊戲資料（國服 PC 客戶端 {LSRC['client']}），由星原檔案室解出，{LSRC['read']} 讀取",
                 f"危機討伐消耗{'或'.join(keys)}，不消耗原初之流；每天買原初之流，"
                 f"第 {next(b['n'] for b in E['stamina_buy'] if b['price']['count'] > E['stamina_buy'][0]['price']['count'])} 次起價格提高。",
                 sources,
                 aliases=['委托', '副本', '體力', '体力', '原初之流', '買體力', '买体力', '危機討伐', '危机讨伐', '往厄殘影', '往厄残影',
                          '基礎材料', '首領挑戰', '武備獲取', '日常委託', '日常委托', '突發危機討伐', '突发危机讨伐', '晶鑰石', '晶钥石', '異輝晶鑰石', '刷材料', '週本', '周本'],
                 verified='2026-12-11')
    return head + '\n' + '\n'.join(body)


def abyss_page(by_id):
    """日渡塵影 (records/azurdata.json `abyss`). `by_id`: the launch Kibo by id, for the bosses that are Kibo."""
    A = AZD['abyss']
    fixed = [m for m in A['modes'] if not m['rotating']]
    rot = next(m for m in A['modes'] if m['rotating'])

    def items(xs):
        return '、'.join(f"{i['name']} ×{i['count']}" for i in xs)

    def boss(b):
        k = by_id.get(str(b['pet'])) or by_id.get(b['pet'])
        return kibo_link(k) if k else b['name']

    def elements(l):
        if len(l['elements']) == 1:
            return '、'.join(l['elements'][0])
        return '；'.join(f"第 {i} 隊 {'、'.join(g)}" for i, g in enumerate(l['elements'], 1))
    hero = OWNERS[A['three_star_hero']][1]
    body = ['## 模式', '',
            table(['模式', '關卡數', '出戰隊伍數', '開啟條件'],
                  [[m['name'], len(m['levels']), '、'.join(str(t) for t in sorted({l['teams'] for l in m['levels']})),
                    f"通關{m['after']}" if m.get('after') else f"通關主線{A['chapter'].split()[0]}「{A['chapter'].split()[1]}」"] for m in fixed]),
            f"- 每一關在前一關通關後開啟。",
            f"- 三星通關{fixed[0]['levels'][-1]['name']}後，可領取四星角色{hero}。", '']
    for m in fixed:
        tasks = {tuple(l['tasks']) for l in m['levels']}
        if len(tasks) != 1:
            raise SystemExit(f"abyss {m['name']}: star tasks differ by level")
        body += [f"## {m['name']}", '',
                 table(['關卡', '首領', '推薦屬性', '環境效果', '首次通關獎勵'],
                       [[l['name'], '、'.join(boss(b) for b in l['bosses']), elements(l), f"{l['buff']['name']}：{l['buff']['text']}", items(l['first'])]
                        for l in m['levels']]),
                 f"- 每關三顆星的條件：{'、'.join(next(iter(tasks)))}。", '']
    stars = sorted({s_['stars'] for m in fixed for s_ in m['stars']})
    body += ['## 星級累計獎勵', '',
             table(['累計星數'] + [m['name'] for m in fixed],
                   [[n] + [items(next((x['rewards'] for x in m['stars'] if x['stars'] == n), [])) for m in fixed] for n in stars])]
    body += [f"## {rot['name']}", '',
             f"- {rot['name']}不定時開啟，通關{rot['after']}後可以進入；每一期的關卡要在該期的時間內挑戰。"]
    body += [f"- 以往{rot['name']}三星通關的關數最高達 {d['best']} 關時，新一期有 {d['skip']} 關直接三星通關。" for d in A['direct_pass']]
    body += ['']
    total = sum(len(m['levels']) for m in fixed)
    desc = (f"日渡塵影是挑戰首領的關卡：{'、'.join(m['name'] for m in fixed)}各 {len(fixed[0]['levels'])} 關，"
            f"另有不定時開啟的{rot['name']}，每關最多 3 顆星。")
    sources = [azd_source('CN/tables/abbys_mode.json', '模式與開啟條件'),
               azd_source('CN/tables/abbys_level.json', '關卡'),
               azd_source('CN/tables/abbys_reward.json', '星級累計獎勵'),
               azd_source('CN/tables/abbys_buff.json', '環境效果'),
               azd_source('CN/tables/abbys_direct_pass.json', '汐變圜影直接三星通關的關數'),
               azd_source('CN/tables/enemy.json', '首領'),
               azd_source('CN/tables/common_condition.json', '開啟條件 13111 AbbysLevelPass'),
               azd_source('CN/tables/introduction.json', '玩法說明與三星通關的角色'),
               azd_source('CN/tables/common_item.json', '道具名稱'),
               azd_source('CN/tables/currency.json', '貨幣名稱'),
               {'title': f"AzurPromiliaData：JP/tables/abbys_mode.json、JP/tables/introduction.json，日文名稱（日服 PC {ASRC['jp_client']}，資源 {ASRC['jp_package']}；commit {ASRC['commit'][:10]}）",
                'url': f"{ASRC['repo']}/blob/{ASRC['commit']}/JP/tables/abbys_mode.json"},
               {'title': f"星原檔案室：道具（台服客戶端資源 {LSRC['tw_package']} 的名稱；{LSRC['read']} 讀取）", 'url': 'https://promilia.wiki/zh-Hant/items'}]
    head = front('日渡塵影', desc,
                 f"{AZD_APPLIES}；道具名稱為台服客戶端（資源 {LSRC['tw_package']}）的原文，台服沒有的道具名與關卡、首領、效果的文字為國服文字轉為繁體字",
                 f"{rot['name']}每一期都有期限，期滿後就領不到該期的通關獎勵與星級累計獎勵。",
                 sources,
                 aliases=['日渡尘影', '深淵', '深渊', '圜影'] + [n for m in A['modes'] for n in (m['name'], tw2s.convert(m['name']))]
                         + [A['ja']] + [m['ja'] for m in A['modes']],
                 verified='2026-12-11')
    return head + '\n' + '\n'.join(body)


def player_level_page():
    """星識等級 (records/azurdata.json `player_level`)."""
    P = AZD['player_level']
    L = P['levels']
    caps = {x['stamina'] for x in L}
    if len(caps) != 1:
        raise SystemExit(f'player level: stamina caps {caps}')
    cap = caps.pop()
    total = sum(x['exp'] for x in L[:-1])
    reward_names = list(dict.fromkeys(i['name'] for x in L for i in x['reward']))
    rew_total = {n: sum(i['count'] for x in L for i in x['reward'] if i['name'] == n) for n in reward_names}
    body = ['## 各級經驗與獎勵', '',
            table(['星識等級', '升到下一級所需經驗', '升到這一級的獎勵'],
                  [[x['lv'], x['exp'] if x is not L[-1] else '—', '、'.join(f"{i['name']} ×{i['count']}" for i in x['reward']) or '—'] for x in L]),
            f"- 從 1 級升到 {L[-1]['lv']} 級共需 {total} 經驗，沿途共得" + '、'.join(f"{n} {c}" for n, c in rew_total.items()) + '。', '',
            '## 依星識等級開放的功能', '',
            table(['功能', '所屬', '星識等級', '另需的任務進度'],
                  [[u['name'], u['parent'] or '—', u['level'],
                    '、'.join(f"完成任務「{t['name']}」" if t['whole'] else f"任務「{t['name']}」進行到指定步驟" for t in u['tasks']) or '—']
                   for u in P['unlocks']]),
            '## 主線劇情任務順序與星識經驗', '',
            '主線任務依序接取，從第二項起都要先完成上一項。星識等級一欄的「—」表示該任務沒有額外的等級條件。', '',
            table(['任務編號', '主線任務', '星識等級', '獎勵預覽的星識經驗'],
                  [[t['id'], t['name'], t['level'], t['exp'] if t['exp'] is not None else '未列出']
                   for t in P['main_story']])]
    desc = f"星識等級是玩家本身的等級：從 1 級升到 {L[-1]['lv']} 級共需 {total} 經驗，原初之流上限每一級都是 {cap}。"
    sources = [azd_source('CN/tables/player_level.json', '星識等級、升級經驗、體力上限、獎勵'),
               azd_source('CN/tables/system_unlock.json', '功能開放條件'),
               azd_source('CN/tables/common_condition.json', '條件 2004 星識等級、12045 與 2007 完成任務'),
               azd_source('CN/tables/task.json', '主線任務名稱、接取條件與獎勵'),
               azd_source('CN/tables/currency.json', '貨幣名稱')]
    head = front('星識等級', desc,
                 f"{AZD_APPLIES}；功能、任務與貨幣的名稱為國服文字轉為繁體字",
                 f"開放功能的條件除了星識等級，多數還要求任務進度，兩者都達到才開放。",
                 sources,
                 aliases=['星识等级', '玩家等級', '玩家等级', '帳號等級', '账号等级', '升級經驗', '体力上限', '體力上限', '連結力', '连结力', '主線任務', '主线任务', '主線劇情', '主线剧情'],
                 verified='2026-12-11')
    return head + '\n' + '\n'.join(body)


def favorability_page():
    """角色好感度 (records/azurdata.json `favorability`)."""
    from fractions import Fraction
    F = AZD['favorability']
    L, H, G = F['levels'], F['heroes'], F['gifts']
    ratios = {Fraction(g['liked'], g['normal']) for g in G}
    if len(ratios) != 1:
        raise SystemExit(f'favorability: liked/normal ratios {ratios}')
    ratio = ratios.pop()
    total = sum(x['exp'] for x in L)
    top = L[-1]['lv']

    def opens(x):
        out = []
        if x['letters']:
            out.append(f"郵局信件 {x['letters']} 封")
        if x['stories']:
            out.append(f"故事 {x['stories']} 篇")
        return '、'.join(out)

    likes = {len(H[h]['likes']) for h in H}
    if len(likes) != 1:
        raise SystemExit(f'favorability: liked gifts per character {likes}')
    likes = likes.pop()
    rows, run = [], 0
    for x in L:
        run += x['exp']
        rw = [f"{i['name']} ×{i['count']}" for i in x['reward']] + (['各角色不同的道具 ×1'] if x['own_item'] else [])
        rows.append([x['lv'], x['exp'], run, '、'.join(f"{a['name']} +{a['value']}" for a in x['attrs']), '、'.join(rw), opens(x)])
    order = [h for h in OWNERS if h in H]
    plots = [h for h in order if H[h]['plots']]
    body = ['## 各級所需經驗與獎勵', '',
            table(['好感度等級', '從上一級升到這一級所需經驗', '從 0 級起累計', '屬性加成', '獎勵', '解鎖'], rows),
            '## 個人劇情與解鎖條件', '',
            table(['角色', *PLOT_HEAD], [[OWNERS[h][1], *row] for h in plots for row in plot_rows(h)]),
            '## 禮物', '',
            table(['禮物', '好感度', '送給喜愛它的角色時的好感度'], [[g['name'], g['normal'], g['liked']] for g in G]),
            '## 各角色喜愛的禮物', '',
            table(['角色', '喜愛的禮物', f'好感度 {top} 級得到的道具'],
                  [[OWNERS[h][1], '、'.join(H[h]['likes']), H[h]['item']] for h in order]),
            '']
    desc = f"好感度是每位角色各自的等級，從 0 級升到 {top} 級共需 {total} 經驗，贈送禮物可提升。"
    sources = [PLOT_SOURCE, azd_source('CN/tables/hero_favorability_exp.json', '好感度等級與升級經驗'),
               azd_source('CN/tables/hero_favorability_info.json', '各角色各級的屬性加成、獎勵與解鎖'),
               azd_source('CN/tables/hero_favorability_gift.json', '禮物的好感度與喜愛的角色'),
               azd_source('CN/tables/pet_attributeinheritance.json', '屬性名稱'),
               azd_source('CN/tables/currency.json', '貨幣名稱'),
               azd_source('CN/tables/common_item.json', '道具名稱')]
    head = front('好感度', desc,
                 f"{AZD_APPLIES}；道具名稱採台服名稱，無台服名稱的道具與個人劇情名稱為國服文字轉為繁體字",
                 f"每位角色喜愛 {likes} 種禮物，送喜愛的禮物得到的好感度是一般的 {float(ratio):g} 倍。",
                 sources,
                 aliases=['角色好感度', '好感度等級', '好感度等级', '牽絆', '牵绊', '牽絆等級', '牵绊等级', '牽絆禮物', '牵绊礼物',
                          '好感度禮物', '好感度礼物', '送禮', '送礼', '喜愛的禮物', '喜欢的礼物', '郵局信件', '邮局信件'],
                 verified='2026-12-11')
    return head + '\n' + '\n'.join(body)


def home_level_page():
    """家園等級 (records/azurdata.json `home_level`)."""
    L = AZD['home_level']
    total = sum(x['exp'] for x in L[:-1])
    names = list(dict.fromkeys(i['name'] for x in L for i in x['reward']))
    sums = {n: sum(i['count'] for x in L for i in x['reward'] if i['name'] == n) for n in names}
    body = ['## 各級經驗、上限與獎勵', '',
            table(['家園等級', '升到下一級所需經驗', '家園打工奇波上限', '家園牧場奇波上限', '奇波餐桌食物上限', '升到這一級的獎勵'],
                  [[x['lv'], x['exp'] if x is not L[-1] else '—', x['worker'], x['pasture'], x['food'],
                    '、'.join(f"{i['name']} ×{i['count']}" for i in x['reward']) or '—'] for x in L]),
            f"- 從 1 級升到 {L[-1]['lv']} 級沿途共得" + '、'.join(f"{n} {c}" for n, c in sums.items()) + '。', '']
    first, last = L[0], L[-1]
    desc = (f"家園等級從 1 級升到 {last['lv']} 級共需 {total} 經驗；家園打工奇波上限由 {first['worker']} 隻增至 "
            f"{max(x['worker'] for x in L)} 隻。")
    cap_at = next(x['lv'] for x in L if x['worker'] == max(y['worker'] for y in L))
    for k in ('pasture', 'food'):
        if L[-2][k] >= L[-1][k]:
            raise SystemExit(f'home level: {k} does not rise at the last level')
    sources = [azd_source('CN/tables/home_level.json', '家園等級、升級經驗、各項上限、等級獎勵'),
               azd_source('CN/tables/currency.json', '貨幣名稱'),
               azd_source('CN/tables/common_item.json', '道具名稱')]
    head = front('家園等級', desc,
                 f"{AZD_APPLIES}；道具名稱為台服客戶端的名稱，無台服名稱者為國服文字轉為繁體字",
                 f"家園打工奇波上限到 {cap_at} 級就到頂；家園牧場奇波上限與奇波餐桌食物上限要到 {last['lv']} 級才到頂。",
                 sources,
                 aliases=['家园等级', '家園升級', '家园升级', '家園經驗', '家园经验', '家園打工奇波上限', '家园打工奇波上限', '家園牧場奇波上限', '家园牧场奇波上限',
                          '奇波餐桌食物上限', 'Home level'],
                 verified='2026-12-11')
    return head + '\n' + '\n'.join(body)


def world_difficulty_page(by_id):
    """世界難度 (records/azurdata.json `world_difficulty`)."""
    W = AZD['world_difficulty']
    maps = list(dict.fromkeys(c['map'] for c in W['city']))
    at = {(c['map'], c['lv']): c for c in W['city']}
    rows = []
    for x in W['levels']:
        cs = [at[(m, x['lv'])] for m in maps if (m, x['lv']) in at]
        conds = {json.dumps(c['cond'], ensure_ascii=False) for c in cs}
        tops = {c['pet_top'] for c in cs}
        if len(conds) != 1 or len(tops) != 1:
            raise SystemExit(f"world difficulty {x['lv']}: maps differ in condition or Kibo rank")
        c = cs[0]['cond']
        cond = f"完成任務「{c['task']}」" if c['whole'] else f"任務「{c['task']}」進行到指定步驟"
        rows.append([x['lv'], x['name'], x['title'], x['state'], cond,
                     *[f"{at[(m, x['lv'])]['low']}–{at[(m, x['lv'])]['high']}" if (m, x['lv']) in at else '—' for m in maps],
                     tops.pop()])
    added = {}
    for c in W['city']:
        if c['kibo']:
            added.setdefault(c['map'], []).append(c)
    T = W['trials']
    if T[0]['prev'] or any(t['prev'] != p['task'] for p, t in zip(T, T[1:])):
        raise SystemExit('world difficulty: the trials do not form one chain')
    body = ['## 各級難度', '',
            table(['等級', '難度', '名稱', '星脈', '開放條件', *[f'{m}怪物強度區間' for m in maps], '奇波潛能最高評級'], rows),
            f"- 任務「{T[0]['task']}」的開放條件是星識等級 {T[0]['level']} 級；之後各段的開放條件列出前一段試煉與星識等級："
            + '、'.join(f"{t['task'].rsplit('·', 1)[-1]} {t['level']} 級" for t in T[1:]) + '。',
            "- 世界難度表的難度簡述給的是不分地圖的怪物等級區間，與上表的怪物強度區間不同：" + '、'.join(f"{x['lv']} 級 {x['note'][0]}–{x['note'][1]}" for x in W['levels']) + '。']
    for m, cs in added.items():
        lists = {tuple(c['kibo']) for c in cs}
        if len(lists) != 1:
            raise SystemExit(f'world difficulty: {m} adds different Kibo by level')
        ks = []
        for k in lists.pop():
            kb = by_id.get(k) or by_id.get(int(k))
            if not kb:
                raise SystemExit(f'world difficulty: Kibo {k} outside the catalogue')
            ks.append(kibo_link(kb))
        first = min(cs, key=lambda c: c['lv'])
        title = next(x['title'] for x in W['levels'] if x['lv'] == first['lv'])
        body.append(f"- {m}從第 {first['lv']} 級（{title}）起新增 {len(ks)} 種奇波：" + '、'.join(ks) + '。')
    body.append('')
    lo, hi = W['levels'][0], W['levels'][-1]
    desc = f"世界難度共 {len(W['levels'])} 級，從{lo['name']}的{lo['title']}到{hi['name']}的{hi['title']}，難度越高怪物強度區間越高。"
    sources = [azd_source('CN/tables/world_difficulty.json', '難度名稱與星脈'),
               azd_source('CN/tables/world_difficulty_city.json', '各地圖的怪物強度區間、開放條件、新增奇波、奇波潛能最高評級'),
               azd_source('CN/tables/world_area.json', '地圖名稱'),
               azd_source('CN/tables/task.json', '任務名稱與開放條件'),
               azd_source('CN/tables/common_condition.json', '條件 2004 星識等級、12045 與 2007 完成任務')]
    head = front('世界難度', desc,
                 f"{AZD_APPLIES}；難度、地圖、任務與奇波以外的名稱為國服文字轉為繁體字",
                 f"第 2 級起，每一級要先完成對應的一段「群星的試煉」任務；新芽山谷與弗利斯城邦的怪物強度區間不同。",
                 sources,
                 aliases=['世界难度', '世界等級', '世界等级', '星脈', '星脉', '群星的試煉', '群星的试炼', '難度等級', '难度等级',
                          '初之星溯', '恆之星淵', '恒之星渊', 'World difficulty'],
                 verified='2026-12-11')
    return head + '\n' + '\n'.join(body)


def achievements_page():
    """成就 (records/azurdata.json `achievements`)."""
    A = AZD['achievements']
    esc = lambda t: t.replace('~', '\\~')  # GFM reads ~~ as strikethrough
    items = [i for t in A['tabs'] for g in t['groups'] for i in g['items']]
    total = sum(i['points'] for i in items)
    W = A['awards']
    steps = {b['points'] - a['points'] for a, b in zip(W, W[1:])} | {W[0]['points']}
    if len(steps) != 1:
        raise SystemExit('achievements: award tiers are not evenly spaced')
    body = ['## 分類', '',
            table(['分類', '小組', '成就數', '成就點數'],
                  [[t['name'], '、'.join(g['name'] for g in t['groups']), sum(len(g['items']) for g in t['groups']),
                    sum(i['points'] for g in t['groups'] for i in g['items'])] for t in A['tabs']]),
            '', '## 成就點數獎勵', '',
            table(['累積成就點數', '獎勵'], [[w['points'], '、'.join(f"{i['name']} ×{i['count']}" for i in w['reward'])] for w in W]),
            '']
    for t in A['tabs']:
        body += [f"## {t['name']}", '']
        for g in t['groups']:
            body += [f"### {g['name']}", '',
                     table(['成就', '達成條件', '成就點數'], [[esc(i['name']), esc(i['desc']), i['points']] for i in g['items']]), '']
    pts = sorted({i['points'] for i in items})
    desc = f"成就共 {len(items)} 項，分為 {len(A['tabs'])} 類，每項給 {'、'.join(map(str, pts))} 成就點數，合計 {total} 點。"
    sources = [azd_source('CN/tables/achievement.json', '成就名稱、達成條件、成就點數、所屬小組'),
               azd_source('CN/tables/achievement_group.json', '分類與小組'),
               azd_source('CN/tables/achievement_award.json', '成就點數獎勵'),
               azd_source('CN/tables/currency.json', '貨幣名稱')]
    head = front('成就', desc,
                 f"{AZD_APPLIES}；成就名稱與達成條件為國服文字轉為繁體字",
                 f"單項成就不發獎勵；獎勵依累積的成就點數發放，每 {W[0]['points']} 點一級，最高一級要 {W[-1]['points']} 點，"
                 f"而全部成就合計 {total} 點。",
                 sources,
                 aliases=['成就列表', '成就一覽', '成就一览', '成就點數', '成就点数', '成就獎勵', '成就奖励', 'Achievements'],
                 verified='2026-12-11')
    return head + '\n' + '\n'.join(body)


def level_rows(L):
    """Level rows of hero_level or pet_level, and the ranges of levels that share one 升级条件."""
    rows = [[x['lv'], x['exp'] if x is not L[-1] else '—', f"星識等級 {x['player_level']} 級"] for x in L]
    ranges = []
    for x in L:
        if ranges and ranges[-1][2] == x['player_level']:
            ranges[-1][1] = x['lv']
        else:
            ranges.append([x['lv'], x['lv'], x['player_level']])
    return rows, ranges, sum(x['exp'] for x in L[:-1])


def character_level_page():
    """角色等級與突破 (records/azurdata.json `unit_levels`)."""
    U = AZD['unit_levels']
    rows, ranges, total = level_rows(U['hero'])
    R = U['ranks']
    names = {x['lv']: x['name'] for x in AZD['world_difficulty']['levels']}
    body = ['## 突破', '',
            table(['突破階級', '等級上限', '向上突破消耗尤尼', '向上突破需要的世界難度'],
                  [[r['rank'], r['cap'], r['coin'] or '—', f"[{r['difficulty']} 級（{names[r['difficulty']]}）](/systems/world-difficulty/)" if r['difficulty'] else '—'] for r in R]),
            '## 各級經驗與升級條件', '',
            table(['角色等級', '升到下一級所需經驗', '升級條件'], rows),
            f"- 從 1 級升到 {U['hero'][-1]['lv']} 級共需 {total} 經驗。", '']
    desc = (f"角色等級最高 {R[-1]['cap']} 級，未突破時上限 {R[0]['cap']} 級，每突破一階上限加 {R[1]['cap'] - R[0]['cap']} 級，共 {R[-1]['rank']} 階。")
    sources = [azd_source('CN/tables/hero_level.json', '角色等級、升級經驗、升級條件'),
               azd_source('CN/tables/hero_rank.json', '突破階級、等級上限、突破消耗與條件'),
               azd_source('CN/tables/common_condition.json', '條件 2004 星識等級、2009 世界難度'),
               azd_source('CN/tables/world_difficulty.json', '世界難度名稱'),
               azd_source('CN/tables/currency.json', '貨幣名稱')]
    head = front('角色等級與突破', desc,
                 f"{AZD_APPLIES}；全部 {U['heroes_checked']} 名可用角色的突破表相同",
                 f"角色突破除了尤尼，還要世界難度達到 {R[0]['difficulty']} 到 {R[-2]['difficulty']} 級；角色升級除了經驗，還要星識等級達到升級條件。",
                 sources,
                 aliases=['角色等级与突破', '角色突破', '角色升級', '角色升级', '角色等級上限', '角色等级上限', '突破材料', '升級經驗', '升级经验', 'Character level'],
                 verified='2026-12-12')
    return head + '\n' + '\n'.join(body)


def kibo_level_page():
    """奇波等級 (records/azurdata.json `unit_levels`)."""
    U = AZD['unit_levels']
    rows, ranges, total = level_rows(U['pet'])
    body = ['## 各級經驗與升級條件', '',
            table(['奇波等級', '升到下一級所需經驗', '升級條件'], rows), '']
    desc = f"奇波等級從 1 級到 {U['pet'][-1]['lv']} 級，共需 {total} 經驗，升級條件是星識等級。"
    gate = '、'.join(f"{a}–{b} 級要星識等級 {n} 級" for a, b, n in ranges if n > 1)
    sources = [azd_source('CN/tables/pet_level.json', '奇波等級、升級經驗、升級條件'),
               azd_source('CN/tables/common_condition.json', '條件 2004 星識等級')]
    head = front('奇波等級', desc, AZD_APPLIES,
                 f"奇波升級要星識等級達到升級條件：{gate}。",
                 sources,
                 aliases=['奇波等级', '奇波升級', '奇波升级', '奇波經驗', '奇波经验', 'Kibo level'],
                 verified='2026-12-12')
    return head + '\n' + '\n'.join(body)


def lingzi_level_page():
    """靈子等級與突破 (records/azurdata.json `lingzi_levels`)."""
    Z = AZD['lingzi_levels']
    L, R = Z['levels'], Z['ranks']
    rar = ['R', 'SR', 'SSR']
    top = R[-1]['cap']
    if any(len(L[r]) != top for r in rar):
        raise SystemExit('lingzi levels: not one row per level up to the last cap')
    total = {r: L[r][-1]['total'] for r in rar}
    rows = [[n + 1] + [L[r][n]['exp'] if n + 1 < top else '—' for r in rar] for n in range(top)]
    caps = [[x['cap']] + [L[r][x['cap'] - 1]['total'] for r in rar] for x in R]
    body = ['## 突破', '',
            table(['突破階級', '等級上限', '突破消耗尤尼', '突破所需的星識等級'],
                  [[x['rank'], x['cap'], x['coin'] or '—',
                    f"[{x['player_level']} 級](/systems/player-level/)" if x['player_level'] else '—'] for x in R]),
            '## 升到各等級上限的總經驗', '',
            table(['等級上限', 'R 靈子', 'SR 靈子', 'SSR 靈子'], caps),
            '## 升到下一級所需的經驗', '',
            table(['靈子等級', 'R 靈子', 'SR 靈子', 'SSR 靈子'], rows)]
    desc = f"靈子等級最高 {top} 級，有 {len(R)} 個突破階級；從 1 級升到 {top} 級，SSR 靈子共需 {total['SSR']} 經驗。"
    lv = [x['player_level'] for x in R if x['player_level']]
    sources = [azd_source('CN/tables/soulessence_level.json', '靈子等級、稀有度、升級經驗與總經驗'),
               azd_source('CN/tables/soulessence_rank.json', '突破階級、等級上限、突破消耗與條件'),
               azd_source('CN/tables/soulessence.json', '靈子的稀有度'),
               azd_source('CN/tables/common_condition.json', '條件 2004 星識等級'),
               azd_source('CN/tables/currency.json', '貨幣名稱')]
    head = front('靈子等級與突破', desc,
                 f"{AZD_APPLIES}；全部 {Z['checked']} 種靈子的突破表相同",
                 f"靈子突破除了尤尼，還要星識等級達到 {min(lv)} 到 {max(lv)} 級；升級所需經驗依稀有度 R、SR、SSR 而不同。",
                 sources,
                 aliases=['灵子等级与突破', '靈子突破', '灵子突破', '靈子升級', '灵子升级', '靈子經驗', '灵子经验', '靈子等級上限', '灵子等级上限', 'Lingzi level'],
                 verified='2026-12-12')
    return head + '\n' + '\n'.join(body)


def stargift_page():
    """星賜臨階 (records/azurdata.json `talent`)."""
    T = AZD['talent']
    S = T['stages']
    items = lambda xs: '、'.join(f"{i['name']} ×{i['count']}" for i in xs) or '—'
    stats = lambda xs: '、'.join(f"{a['name']} +{a['value']}" for a in xs) or '—'
    by_mat = {}
    for m in T['materials']:
        by_mat.setdefault(m['material'], []).append(OWNERS.get(m['id'], (None, m['name']))[1])
    first_mat = next(x['rank'] for x in S if x['material_count'])
    last_mat = max(x['rank'] for x in S if x['material_count'])
    body = ['## 各階', '',
            table(['臨階等級', '角色等級下限', '臨階消耗', '臨階材料數量', '臨階獲得的屬性'],
                  [[x['rank'], x['level_min'], items(x['cost']), x['material_count'] or '—', stats(x['attrs'])] for x in S]),
            '',
            '## 臨階材料', '',
            table(['臨階材料', '角色'], [[m, '、'.join(cs)] for m, cs in by_mat.items()]),
            '',
            '## 各階的星賜', '']
    for L in T['layouts']:
        body += ['### ' + '、'.join(OWNERS[h][0] for h in L['heroes']), '',
                 table(['臨階等級', '星賜'], [[n, '、'.join(rs)] for n, rs in enumerate(L['stages'], 1)]), '']
    body += ['## 臨階度提升獎勵', '',
            table(['臨階度', '獎勵'], [[r['level'], items(r['reward'])] for r in T['rewards']]),
            '',
            '## 星賜', '',
            table(['星賜', '類型', '屬性', '提升的技能等級', '賦予消耗', '合成材料', '可直接獲得'],
                  [[r['name'], r['type'], stats(r['attrs']), f"+{r['skill_up']}" if r.get('skill_up') else '—', items(r['equip']),
                    items(r['compose']) if r['compose'] else '—', '是' if r['drop'] else '否'] for r in T['runes']]),
            '']
    paid = [x['rank'] for x in S if x['cost']]
    desc = (f"星賜臨階是角色的 {len(S)} 階養成，每階有 5 個星賜；第 {paid[0]}–{paid[-1]} 階臨階消耗尤尼，第 {first_mat}–{last_mat} 階另需臨階材料。")
    sources = [azd_source('CN/tables/talent_rank.json', '各階的星賜數、消耗、材料、角色等級下限、屬性'),
               azd_source('CN/tables/talent_rune.json', '星賜的類型、屬性、提升的技能等級、賦予消耗、可否直接獲得'),
               azd_source('CN/tables/talent_rune_compose.json', '星賜的合成材料'),
               azd_source('CN/tables/talent_rank_reward.json', '臨階度提升獎勵'),
               azd_source('CN/tables/battle_info.json', '屬性名稱'),
               azd_source('CN/tables/words.json', '星賜、臨階、臨階度提升獎勵與星賜賦予後無法取下的介面文字'),
               azd_source('CN/tables/currency.json', '貨幣名稱'),
               azd_source('CN/tables/common_item.json', '道具名稱')]
    head = front('星賜臨階', desc,
                 f"{AZD_APPLIES}；星賜與道具名稱為台服客戶端的名稱，其餘為國服文字轉為繁體字；全部 {len(T['materials'])} 名可用角色各階的消耗、等級下限與屬性相同，臨階材料與各階的星賜依角色不同",
                 "星賜賦予角色後無法取下。",
                 sources,
                 aliases=['星赐临阶', '星賜', '星赐', '臨階', '临阶', '臨階度', '临阶度', '星賜合成', '星赐合成', 'Star gift'],
                 verified='2026-12-12')
    return head + '\n' + '\n'.join(body)


def home_tech_page():
    """家園心得 (records/azurdata.json `home_tech`)."""
    H = AZD['home_tech']
    u = next(x for x in AZD['player_level']['unlocks'] if x['name'] == '家園心得')
    if len(u['tasks']) != 1:
        raise SystemExit('home tech: the unlock no longer names one task')
    task = u['tasks'][0]
    nodes = [n for c in H['categories'] for n in c['nodes']]
    pts = sorted({n['point'] for n in nodes if n['level']})
    if pts != [1]:
        raise SystemExit(f'home tech: points {pts}')
    body = ['## 類別', '',
            table(['類別', '心得數', '每日可獲得經驗上限'], [[c['name'], len(c['nodes']), c['daily_exp']] for c in H['categories']]), '']
    for c in H['categories']:
        body += [f"## {c['name']}", '',
                 table(['心得', '星識等級', '前置心得', '心得點', '自動解鎖', '效果', '新增的生產物'],
                       [[n['name'], n['level'] or '—', '、'.join(n['pre']) or '—', n['point'], '是' if n['auto'] else '否',
                         n['effect'] or '—', '、'.join(n['products']) or '—'] for n in c['nodes']]), '']
    desc = f"家園心得是家園的技能樹，分{'、'.join(c['name'] for c in H['categories'])}三類，共 {len(nodes)} 個心得。"
    when = f"完成任務「{task['name']}」" if task['whole'] else f"任務「{task['name']}」進行到指定步驟"
    sources = [azd_source('CN/tables/home_technology.json', '心得名稱、心得點、開放條件、效果、新增的生產物'),
               azd_source('CN/tables/home_technology_tree.json', '類別、前置心得、自動解鎖'),
               azd_source('CN/tables/home_technology_type.json', '類別名稱與每日可獲得經驗上限'),
               azd_source('CN/tables/products.json', '生產物的配方與產出'),
               azd_source('CN/tables/home_building.json', '家園設施名稱'),
               azd_source('CN/tables/system_unlock.json', '家園心得的開放條件'),
               azd_source('CN/tables/common_condition.json', '條件 2004 星識等級'),
               azd_source('CN/tables/words.json', '心得、心得點、學習的介面文字'),
               azd_source('CN/tables/common_item.json', '道具名稱'),
               azd_source('CN/tables/currency.json', '貨幣名稱')]
    head = front('家園心得', desc,
                 f"{AZD_APPLIES}；道具與鞍具名稱為台服客戶端的名稱，其餘為國服文字轉為繁體字",
                 f"家園心得要星識等級 {u['level']} 級且{when}才開放；各心得另有自己的星識等級條件與前置心得。",
                 sources,
                 aliases=['家园心得', '家園科技', '家园科技', '心得點', '心得点', '家園技能樹', '家园技能树', 'Home technology'],
                 verified='2026-12-12')
    return head + '\n' + '\n'.join(body)


BANNER_TYPES = {'弦定觀測': '弦定观测', '羈點觀測': '羁点观测'}


def banners_page():
    """卡池列表 (records/banners.json), checked against the client's pools (records/azurdata.json `gacha`), the
    character records and the launch 靈子."""
    chars = {c['id']: c for c in load('characters.json')}
    lingzi = LAUNCH_DATA['lingzi']

    def who(u):
        if not u.get('id'):
            name = u['name']
        elif u['kind'] == 'character':
            c = chars.get(u['id'])
            if not c or c['name_tw'] != u['name']:
                sys.exit(f"banners: character {u['id']} is {c and c['name_tw']}, the notice {u['name']}")
            name = OWNERS[u['id']][1]
        else:
            x = lingzi.get(u['id'])
            if not x or x['name'] != u['name']:
                sys.exit(f"banners: 靈子 {u['id']} is {x and x['name']}, the notice {u['name']}")
            name = u['name']
        return name + ('（限定）' if u.get('limited') else '')
    rows, sources, checked = [], [], 0
    for b in sorted(BANNERS, key=lambda b: (b['opens'], list(BANNER_TYPES).index(b['type']))):
        if b['type'] not in BANNER_TYPES:
            sys.exit(f"banners: type {b['type']}")
        g = AZD['gacha'].get(b.get('client') or '')
        if b.get('client'):
            if not g or g['type_cn'] != BANNER_TYPES[b['type']] or g['name_cn'] != tw2s.convert(b['name']):
                sys.exit(f"banners: {b['name']} is not client pool {b['client']} ({g})")
            for k in ('up5', 'up4'):
                if [(u['kind'], u['id']) for u in g[k]] != [(u['kind'], u.get('id')) for u in b[k]]:
                    sys.exit(f"banners: {b['name']} {k} differs from client pool {b['client']}")
            checked += 1
        url = NOTICE + b['notice']
        rows.append([b['name'], f"[{b['type']}](/systems/gacha/)", '、'.join(map(who, b['up5'])), '、'.join(map(who, b['up4'])),
                     b['opens'], b['closes'], f"[{b['notice_date']}]({url})"])
        sources.append({'title': f"{b['notice_title']}（台港澳官方網站，{b['notice_date']}）", 'url': url})
    sources += [azd_source('CN/tables/gacha.json', '卡池名稱與類型，用於核對'),
                azd_source('CN/tables/gacha_pool.json', '各卡池的機率提升角色與靈子，用於核對'),
                azd_source('CN/tables/gacha_type.json', '卡池類型名稱，用於核對')]
    count = {t: sum(b['type'] == t for b in BANNERS) for t in BANNER_TYPES}
    first = min(b['opens'][:10] for b in BANNERS)
    desc = (f"《藍色星原：旅謠》的限定卡池共 {len(BANNERS)} 期：弦定觀測（限定角色）{count['弦定觀測']} 期、"
            f"羈點觀測（限定靈子）{count['羈點觀測']} 期，{first} 起。")
    body = ['## 限定卡池', '',
            table(['卡池', '類型', '機率提升的五星', '機率提升的四星', '開始', '結束', '公告'], rows)]
    head = front('卡池列表', desc,
                 f"台港澳服；名稱、機率提升的角色與靈子、期間取自台港澳官網的卡池公告，"
                 f"{checked} 期的機率提升名單另對照{AZD_APPLIES}",
                 '每期在結束日的 03:59（UTC+8）關閉；還沒抽到限定五星的保底抽數，會繼承到之後的同類限定卡池。',
                 sources,
                 aliases=['歷次觀測', '历次观测', '卡池歷史', '卡池历史', '限定卡池', 'UP 卡池', '弦定觀測', '羈點觀測',
                          *(b['name'] for b in BANNERS), 'Azur Promilia banners'],
                 verified='2026-12-12')
    return head + '\n' + '\n'.join(body)


def main():
    chars = load('characters.json')
    kibo = load('kibo.json')
    text_dir = RECORDS / 'text' / 'characters'
    written = set()
    kibo_by_cn = {k['name_cn']: k for k in kibo}
    for c in filter(released, chars):
        f = text_dir / f"{c['slug']}.json"
        if f.exists():
            write(f"characters/{c['slug']}.md", character_page(c, json.loads(f.read_text(encoding='utf-8')), kibo_by_cn))
            written.add(c['slug'])
    write('characters/index.md', characters_index(chars, written))
    for c in chars:
        OWNERS[c['id']] = (c['name_tw'], f"[{c['name_tw']}](/characters/{c['slug']}/)" if c['slug'] in written else c['name_tw'], c['name_cn'])
    # 奇波: the launch build (records/launch.json), joined to records/kibo.json (launch_kibo).
    # Every Kibo of the launch build has its skill and trait text, so each has a page.
    records_kibo = kibo
    kibo = launch_kibo(records_kibo)
    by_id = {k['id']: k for k in kibo}
    KIBO_PAGES.update(k['slug'] for k in kibo)
    pages = 0
    for k in kibo:
        write(f"kibo/{k['slug']}.md", kibo_page(k, by_id))
        pages += 1
    write('kibo/index.md', kibo_index(kibo))
    write('kibo/work.md', kibo_work(kibo))
    write('kibo/elements.md', kibo_elements(kibo))
    for e, ks in kibo_by_element(kibo).items():
        write(f'kibo/elements/{ELEMENT_SLUG[e]}.md', kibo_element_page(e, ks))
    write('kibo/riding.md', kibo_riding(kibo))
    # 靈子: one page, written only once every 靈子 of the records has text.
    lz_path = RECORDS / 'lingzi.json'
    if lz_path.exists():
        items, texts = load('lingzi.json'), GAMETEXT['lingzi']
        intro = json.loads((RECORDS / 'text' / 'lingzi.json').read_text(encoding='utf-8'))
        if LAUNCH_DATA.get('lingzi'):
            # The launch build: its 靈子 and their text (records/launch.json) replace the test's.
            items = [{**x, 'name_tw': x['name']} for x in LAUNCH_DATA['lingzi'].values()]
            texts = {x['name_tw']: x for x in items}
            write('systems/lingzi.md', lingzi_page(items, texts, intro, launch=True))
        elif all(x['name_tw'] in texts for x in items):
            write('systems/lingzi.md', lingzi_page(items, texts, intro))
    write('systems/elements.md', elements_page())
    # The home page rests on the third test's records (its appliesTo says so), not on the launch build.
    # Its Kibo carry the launch build's names, and a Kibo absent from the launch build is left out.
    write('systems/housing.md', housing_page(kibo))
    if LAUNCH_DATA.get('gear'):
        write('systems/gear.md', gear_page())
    write('systems/entrust.md', entrust_page())
    write('systems/abyss.md', abyss_page(by_id))
    write('systems/player-level.md', player_level_page())
    write('systems/favorability.md', favorability_page())
    write('systems/home-level.md', home_level_page())
    write('systems/world-difficulty.md', world_difficulty_page(by_id))
    write('systems/achievements.md', achievements_page())
    write('systems/character-level.md', character_level_page())
    write('systems/kibo-level.md', kibo_level_page())
    write('systems/stargift.md', stargift_page())
    write('systems/lingzi-level.md', lingzi_level_page())
    write('systems/home-tech.md', home_tech_page())
    write('systems/banners.md', banners_page())
    print('characters with pages:', len(written), 'kibo pages:', pages)
    build_community.main()


if __name__ == '__main__':
    main()

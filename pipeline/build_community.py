"""Write the community section (社群攻略, /community/) from records/community/.

Pages: community/index, community/tier-list, community/teams, community/damage, community/housing, community/builds. Every rating, team
and damage figure names its creator; each section links each source once (once_per_section): the
video, or the creator's comment under it (a chart posted as a picture, an answer to a viewer). The site never merges ratings: each
source keeps its own tiers, and rows follow the order of the character list, not a rank.
A comparison is written only where at least two sources say the same thing.
Called from pipeline/build_pages.py; Simplified Chinese is written by scripts/to-zh-cn.py.
"""

import json
import re
from pathlib import Path

from opencc import OpenCC

tw2s = OpenCC('tw2s')

ROOT = Path(__file__).resolve().parent.parent
RECORDS = ROOT / 'records'
DOCS = ROOT / 'src' / 'content' / 'docs'


def spaced(text):
    """A claim's text after 建議: a space before a leading digit or Latin letter, as between CJK and Latin elsewhere."""
    return (' ' + text) if re.match(r'[0-9A-Za-z]', text) else text

def load(rel):
    return json.loads((RECORDS / rel).read_text(encoding='utf-8'))


def yaml_str(s):
    return json.dumps(s, ensure_ascii=False)


def page_front(title, description, applies, caveat, sources, *, verified, aliases=(), art=None):
    lines = ['---', f'title: {yaml_str(title)}', f'description: {yaml_str(description)}', f'appliesTo: {yaml_str(applies)}',
             f'caveat: {yaml_str(caveat)}', f'lastVerified: {verified}']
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


def source_title(s):
    return f"{s['title']}（{s['platform']}，{s['creator']}，{s['published']}）"


def front(title, description, applies, caveat, srcs, aliases, more=()):
    """page_front() of a page that rests on guides: their titles, and the newest day one was read."""
    sources = [{'title': source_title(s), 'url': s['url']} for s in srcs] + [{'title': t, 'url': u} for t, u in more]
    return page_front(title, description, applies, caveat, sources, verified=max(s['read'] for s in srcs), aliases=aliases)


def cell(s):
    return str(s if s not in (None, '') else '—').replace('|', '／').replace('\n', ' ')


def table(head, rows):
    out = ['| ' + ' | '.join(head) + ' |', '| ' + ' | '.join('---' for _ in head) + ' |']
    out += ['| ' + ' | '.join(cell(c) for c in r) + ' |' for r in rows]
    return '\n'.join(out) + '\n'


def at(s, claim):
    """Where a claim is shown: the video at the second (Bilibili and youtu.be take `?t=` in seconds),
    or the creator's comment under the video (Bilibili opens `#reply<id>` at that comment, youtu.be
    `?lc=<id>`)."""
    if 'reply' in claim:
        return f"{s['url']}?lc={claim['reply']}" if s['platform'] == 'YouTube' else f"{s['url']}#reply{claim['reply']}"
    return f"{s['url']}?t={claim['at']}"


def cite(s, claim, text=None):
    return f"[{text or s['creator']}]({at(s, claim)})"


def cite_all(s, claims):
    """The link of a whole table: to the one place all its claims share, else to the video."""
    places = {at(s, c) for c in claims}
    return f"[{s['creator']}]({places.pop() if len(places) == 1 else s['url']})"


ELEMENTS = ['火', '水', '風', '雷', '冰', '木', '地', '光', '暗', '無']
# Claims about the home (家園) and the works of its Kibo, in the order of the source's chart.
HOME = ('facility', 'job', 'post', 'advice')
# Claims about how a character is built: gear, the order of raising its slots, 定弦 to pull for.
BUILD = ('gear', 'gear_order', 'dingxian', 'play')
# Claims of the damage page: whole teams, and a main's damage compared by 靈子, teammates, Kibo or 定弦.
DAMAGE = ('damage', 'lingzi', 'compare')
PLAY = ['操作', '循環', '抽取', '靈子', '奇波', '裝備', '隊伍']
# Topics of advice about running the home rather than one facility, in the order of play.
RUNNING = ['心得', '設施擺放', '奇波派駐', '訂單看板', '貨品出售', '閃亮奇珍']
GEAR_SLOTS = ['上裝', '下裝', '耳環', '戒指', '武器']
# What a source compares for one main by its share of a base (kind `compare`), in the order of the page.
COMPARE = ['隊友', '奇波', '定弦']
JOBS = ['伐木', '採礦', '元素', '照料', '燃火', '手工', '澆水', '耕作', '鍛造']


def character_order(chars):
    """The order of the character list (pipeline/build_pages.py, characters_index)."""
    return sorted(chars, key=lambda c: (-int((c['rarity'] or '0')[0]), ELEMENTS.index(c['element']) if c['element'] in ELEMENTS else 99, c['name_tw']))


def main():
    sources = {s['id']: s for s in load('community/sources.json')['sources']}
    claims = load('community/claims.json')['claims']
    chars = {c['slug']: c for c in load('characters.json')}
    kibo = {k['slug']: k for k in load('kibo.json')}
    # Kibo, 靈子 and gear bear the launch build's names (records/launch.json), as their pages do.
    launch = load('launch.json')
    for slug, L in launch['kibo'].items():
        kibo[slug] = {**kibo.get(slug, {}), 'slug': slug, 'name_tw': L['name']}
    # A 靈子 keeps the slug of records/lingzi.json, joined to the launch build by id.
    lingzi = {l['slug']: {**l, 'name_tw': launch['lingzi'][l['id']]['name'], 'rarity': launch['lingzi'][l['id']]['rarity']}
              for l in load('lingzi.json') if l['id'] in launch['lingzi']}
    pages = {p.stem for p in (DOCS / 'characters').glob('*.md')}
    kibo_pages = {p.stem for p in (DOCS / 'kibo').glob('*.md')}
    facilities = {f['id']: f for f in load('housing.json')['facilities']}
    gear_items = launch['gear']['items']
    gear = {(i['name'], i['slot']) for i in (gear_items.values() if isinstance(gear_items, dict) else gear_items)}
    gear_sets = {x['name'] for x in launch['gear']['sets']}
    for c in claims:  # every name resolves against the site's name records
        if c['kind'] == 'play' and c['topic'] not in PLAY:
            raise SystemExit(f"records/community/claims.json: unknown topic {c['topic']}")
        if c['kind'] == 'compare' and c['what'] not in COMPARE:
            raise SystemExit(f"records/community/claims.json: unknown comparison {c['what']}")
        for slug in [*([c['subject']] if c['kind'] not in HOME else []), *([c['team_of']] if c.get('team_of') else []), *c.get('second', []), *c.get('third', []), *c.get('team', [])]:
            if slug not in chars:
                raise SystemExit(f'records/community/claims.json: unknown character {slug}')
        if c.get('facility') and c['facility'] not in facilities:
            raise SystemExit(f"records/community/claims.json: unknown home facility {c['facility']}")
        if c.get('job') and c['job'] not in JOBS:
            raise SystemExit(f"records/community/claims.json: unknown work {c['job']}")
        for slug in [*c.get('kibo', []), *c.get('alt', []), *c.get('early', []), *c.get('late', []), *(k for ks in c.get('member_kibo', []) for k in ks)]:
            if slug not in kibo:
                raise SystemExit(f'records/community/claims.json: unknown Kibo {slug}')
        for slot, piece in c.get('pieces', {}).items():
            if (piece, slot) not in gear:
                raise SystemExit(f'records/community/claims.json: unknown gear {piece} ({slot})')
        if c.get('set') and c['set'] not in gear_sets:
            raise SystemExit(f"records/community/claims.json: unknown gear set {c['set']}")
        if c.get('lingzi') and c['lingzi'] not in lingzi:
            raise SystemExit(f"records/community/claims.json: unknown 靈子 {c['lingzi']}")
        if c['source'] not in sources:
            raise SystemExit(f"records/community/claims.json: unknown source {c['source']}")
        if ('at' in c) == ('reply' in c):
            raise SystemExit(f'records/community/claims.json: a claim needs one of at, reply: {c}')

    def name(slug):
        c = chars[slug]
        return f"[{c['name_tw']}](/characters/{slug}/)" if slug in pages else c['name_tw']

    def kibo_name(slug):
        k = kibo[slug]
        return f"[{k['name_tw']}](/kibo/{slug}/)" if slug in kibo_pages else k['name_tw']

    tier_sources = [s for s in sources.values() if any(c['source'] == s['id'] and c['kind'] == 'tier' for c in claims)]
    team_sources = [s for s in sources.values() if any(c['source'] == s['id'] and c['kind'] == 'team' for c in claims)]
    damage_sources = [s for s in sources.values() if any(c['source'] == s['id'] and c['kind'] in DAMAGE for c in claims)]
    write('community/tier-list.md', tier_page(tier_sources, claims, chars, name))
    write('community/teams.md', teams_page(team_sources, claims, chars, name, kibo_name))
    home_sources = [s for s in sources.values() if any(c['source'] == s['id'] and c['kind'] in HOME for c in claims)]
    write('community/damage.md', damage_page(damage_sources, claims, chars, lingzi, name, kibo_name))
    write('community/housing.md', housing_page(home_sources, claims, facilities, kibo_name))
    build_sources = [s for s in sources.values() if any(c['source'] == s['id'] and c['kind'] in BUILD for c in claims)]
    # A pinned chart can specify a different rotation from the spoken one.
    charts = {(f"## {chars[c['subject']]['name_tw']}", at(sources[c['source']], c))
              for c in claims if c.get('pinned_chart') and 'reply' in c}
    write('community/builds.md', builds_page(build_sources, claims, chars, name), charts)
    write('community/index.md', index_page(sources, tier_sources, team_sources, damage_sources, home_sources, build_sources, claims, chars))


def once_per_section(text, charts=()):
    """Each h2 section links each of its sources once, at its first mention (COMMUNITY.md): to the
    second or the creator's comment when every link of the section to that video goes there, else
    to the pinned chart if cited, otherwise to the video. Later mentions keep the creator's name without a link; the records keep each
    claim's second or comment."""
    head, sep, body = text.partition('\n---\n')
    link = re.compile(r'\[([^\]]+)\]\((https?://[^)\s]+)\)')
    base = lambda u: u.split('#')[0].split('?')[0]
    out = []
    for part in re.split(r'(?m)^(?=## )', body):
        targets = {}
        for _, u in link.findall(part):
            targets.setdefault(base(u), set()).add(u)
        done = set()

        def one(m):
            b = base(m.group(2))
            if b in done:
                return m.group(1)
            done.add(b)
            us = targets[b]
            preferred = {url for url in us if (part.partition('\n')[0], url) in charts}
            u = us.pop() if len(us) == 1 else (preferred.pop() if len(preferred) == 1 else b)
            return f'[{m.group(1)}]({u})'
        out.append(link.sub(one, part))
    return head + sep + ''.join(out)


def write(path, text, charts=()):
    text = once_per_section(text, charts)
    out = DOCS / path
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding='utf-8')


def server(s):
    """The server a source's creator plays on; empty where the source shows none (未載明 in the record),
    since page text does not say what a source leaves out (../AGENTS.md)."""
    return '' if s.get('server') in (None, '未載明') else s['server']


def terms(s):
    """A source's conditions, opened by the server its creator plays on."""
    return f"{server(s)}；{s['conditions']}" if server(s) else s['conditions']


def played(s):
    """The version a source is about and the server its creator plays on."""
    return f"{s['version']}（{server(s)}）" if server(s) else s['version']


def creators(srcs):
    return '、'.join(dict.fromkeys(s['creator'] for s in srcs))


def by_creators(srcs, sentence):
    """A description that names the creators, or counts them where the names would pass the 70
    characters a description may have in Chinese (../AGENTS.md)."""
    text = sentence(creators(srcs))
    return text if len(text) <= 70 else sentence(f"{len(dict.fromkeys(s['creator'] for s in srcs))} 位創作者")


def platforms(srcs):
    return list(dict.fromkeys(s['platform'] for s in srcs))


def applies(srcs):
    versions = sorted({s['version'] for s in srcs})
    dates = sorted({s['published'] for s in srcs})
    videos = '、'.join(f"{sum(s['platform'] == p for s in srcs)} 部 {p} 影片" for p in platforms(srcs))
    return f"{'、'.join(versions)}；{videos}（{dates[0]}{' 至 ' + dates[-1] if len(dates) > 1 else ''} 發布，{'、'.join(sorted({s['read'] for s in srcs}))} 讀取）"


# ---------------------------------------------------------------- tier lists

def tier_page(srcs, claims, chars, name):
    tier = {(c['source'], c['subject']): c for c in claims if c['kind'] == 'tier'}
    subjects = [c for c in character_order(chars.values()) if any((s['id'], c['slug']) in tier for s in srcs)]
    whole = {s['id']: cite_all(s, [c for (sid, _), c in tier.items() if sid == s['id']]) for s in srcs}
    lists = [[whole[s['id']], terms(s), '、'.join(s['scale'])] for s in srcs]
    rows = []
    for c in subjects:
        row = [name(c['slug']), c['class']]
        for s in srcs:
            t = tier.get((s['id'], c['slug']))
            row.append(t['value'] if t else '—')
        rows.append(row)
    # Comparisons: the same end of the scale on two lists or more, whatever the tiers are called.
    agree = []
    for end, label in ((0, '最高一級'), (-1, '最低一級')):
        for c in subjects:
            on = [s for s in srcs if (s['id'], c['slug']) in tier and tier[(s['id'], c['slug'])]['value'] == s['scale'][end]]
            if len(on) >= 2:
                where = '、'.join(f"{cite(s, tier[(s['id'], c['slug'])])} {tier[(s['id'], c['slug'])]['value']}" for s in on)
                others = [s for s in srcs if s not in on and (s['id'], c['slug']) in tier]
                rest = ''.join(f"；{cite(s, tier[(s['id'], c['slug'])])}排在 {tier[(s['id'], c['slug'])]['value']}" for s in others)
                agree.append(f"- {name(c['slug'])}：{len(on)} 份榜排在{label}（{where}）{rest}。")
    n = len(srcs)
    head = front('強度榜', by_creators(srcs, lambda who: f"《藍色星原：旅謠》公測 1.0 的 {n} 份玩家強度榜：{who}為 {len(subjects)} 名角色排的梯度。"),
                 applies(srcs),
                 '梯度只在各自的榜內有意義：' + '；'.join(f"{s['creator']}分 {len(s['scale'])} 級（{s['scale'][0]} 到 {s['scale'][-1]}）" for s in srcs) + '。各榜的評估條件也不同。',
                 srcs, ['强度榜', '角色強度榜', '節奏榜', 'tier list', 'Azur Promilia tier list'])
    body = ['## 各角色的梯度', '', table(['角色', '職業', *[whole[s['id']] for s in srcs]], rows),
            '## 幾份榜的共同處', '', *agree, '',
            '## 各榜的評估條件', '', table(['創作者', '評估條件', '梯度（高到低）'], lists)]
    return head + '\n' + '\n'.join(body)


# ---------------------------------------------------------------- teams

def lineups(c):
    return {frozenset((a, b)) for a in c['second'] for b in c['third']}


def teams_page(srcs, claims, chars, name, kibo_name):
    teams = [c for c in claims if c['kind'] == 'team' and any(c['source'] == s['id'] for s in srcs)]
    mains = [c for c in character_order(chars.values()) if any(t['subject'] == c['slug'] for t in teams)]
    # A lineup two sources or more both list, main damage dealer and both teammates the same.
    both = []
    for m in mains:
        by_source = {}  # by creator: two videos of one creator count as one source
        creator_of = {s['id']: s['creator'] for s in srcs}
        for t in teams:
            if t['subject'] == m['slug']:
                by_source.setdefault(creator_of[t['source']], set()).update(lineups(t))
        common = {pair for pair in set().union(*by_source.values()) if sum(pair in v for v in by_source.values()) >= 2}
        for pair in sorted(common, key=lambda p: sorted(chars[x]['name_tw'] for x in p)):
            # Second teammate first, as the first source to list the pair has them.
            first = next(t for t in teams if t['subject'] == m['slug'] and pair in lineups(t))
            a = next(x for x in pair if x in first['second'])
            b = next(x for x in pair if x != a)
            both.append([name(m['slug']), f"{name(a)}、{name(b)}", '、'.join(sources_of(srcs, teams, m['slug'], pair))])
    body = ['## 兩份以上都列出的隊伍', '', table(['主力', '隊友', '列出的創作者'], both)]
    for m in mains:
        rows = []
        mine = [t for t in teams if t['subject'] == m['slug']]
        with_kibo = any(t.get('member_kibo') for t in mine)
        for s in srcs:
            for t in (t for t in mine if t['source'] == s['id']):
                who = cite(s, t) + (f"（{t['label']}）" if t.get('label') else '')
                row = [who, '、'.join(name(x) for x in t['second']), '、'.join(name(x) for x in t['third'])]
                if with_kibo:
                    row.append('；'.join('或'.join(kibo_name(k) for k in ks) for ks in t['member_kibo']) if t.get('member_kibo') else '—')
                rows.append(row)
        head_row = ['創作者', '2 號隊友', '3 號隊友（擇一）'] + (['奇波（主力；2 號；3 號）'] if with_kibo else [])
        body += [f"## {m['name_tw']}", '', table(head_row, rows)]
    body += ['## 各來源的條件', '', table(['創作者', '評估條件'],
                                    [[f"[{s['creator']}]({s['url']})", terms(s)] for s in srcs])]
    head = front('配隊', by_creators(srcs, lambda who: f"《藍色星原：旅謠》公測 1.0 的玩家配隊：{who}為 {len(mains)} 名主力排的三人隊伍。"),
                 applies(srcs),
                 '一列的 3 號隊友是擇一，不是同時上場；各創作者的評估條件不同，從新手開荒到畢業練度都有。',
                 srcs, ['配队', '隊伍搭配', '配隊推薦', 'team comp', 'Azur Promilia teams'])
    return head + '\n' + '\n'.join(body)


def sources_of(srcs, teams, main, pair):
    out, seen = [], set()
    for s in srcs:
        hit = next((t for t in teams if t['source'] == s['id'] and t['subject'] == main and pair in lineups(t)), None)
        if hit and s['creator'] not in seen:
            seen.add(s['creator'])
            out.append(cite(s, hit))
    return out


# ---------------------------------------------------------------- damage calculations

def damage_page(srcs, claims, chars, lingzi, name, kibo_name):
    ours = [c for c in claims if any(c['source'] == s['id'] for s in srcs)]
    dmg = [c for c in ours if c['kind'] == 'damage']
    mains = [c for c in character_order(chars.values()) if any(d['subject'] == c['slug'] for d in ours if d['kind'] in DAMAGE)]
    by_id = {s['id']: s for s in srcs}
    rows = []
    for m in mains:
        for d in (d for d in dmg if d['subject'] == m['slug']):
            team = '、'.join(f"{name(x)}（{kibo_name(k)}）" for x, k in zip(d['team'], d['kibo'])) if d['kibo'] else '、'.join(name(x) for x in d['team'])
            who = cite(by_id[d['source']], d) + (f"（{d['note']}）" if d.get('note') else '')
            rows.append([team, d['seconds'], d['total'], d['dps'], who])
    ratio = lambda c: c['ratio'] + (f"（{c['note']}）" if c.get('note') else '')
    notes = [f"- {name(k['subject'])}：{cite(by_id[k['source']], k)}寫明{k['note']}可把奇波換成{'、'.join(kibo_name(x) for x in k['kibo'])}。"
             for k in ours if k['kind'] == 'kibo']
    body = ['## 隊伍傷害', '', table(['隊伍與奇波（主力在前）', '軸長（秒）', '總傷害', '軸內 DPS', '來源'], rows)]
    if notes:
        body += [*notes, '']
    for m in mains:
        lz_all = [c for c in ours if c['kind'] == 'lingzi' and c['subject'] == m['slug']]
        if lz_all:
            body += [f"## {m['name_tw']}的靈子", '']
        for s in (s for s in srcs if any(c['source'] == s['id'] for c in lz_all)):
            lz = [c for c in lz_all if c['source'] == s['id']]
            base = next((c for c in lz if c['ratio'] in ('100%', '100.0%', '100.00%')), lz[0])
            base_name = f"{lingzi[base['lingzi']]['name_tw']} {base['step']} 階"
            if base.get('team'):
                team = '、'.join(name(x) for x in base['team'])
                body += [f"- {cite_all(s, lz)}在{team}的隊伍中比較主力的靈子，以{base_name}的隊伍傷害為 100%。", '',
                         table(['靈子', '稀有度', '階', f"隊伍傷害比（{cite_all(s, lz)}）", '軸內 DPS'],
                               [[lingzi[c['lingzi']]['name_tw'], lingzi[c['lingzi']]['rarity'], c['step'], c['ratio'], c['dps']] for c in lz])]
            else:
                body += [f"- {cite_all(s, lz)}比較{m['name_tw']}帶各靈子的傷害，以{base_name}為 100%。", '',
                         table(['靈子', '稀有度', '階', f"傷害比（{cite_all(s, lz)}）"],
                               [[lingzi[c['lingzi']]['name_tw'], lingzi[c['lingzi']]['rarity'], c['step'], ratio(c)] for c in lz])]
        for what in COMPARE:
            cs = [c for c in ours if c['kind'] == 'compare' and c['subject'] == m['slug'] and c['what'] == what]
            if not cs:
                continue
            body += [f"## {m['name_tw']}的{what}", '']
            for s in (s for s in srcs if any(c['source'] == s['id'] for c in cs)):
                mine = [c for c in cs if c['source'] == s['id']]
                base = next(c for c in mine if c['ratio'] in ('100%', '100.00%'))
                share = f"傷害比（{cite_all(s, mine)}）"
                if what == '隊友':
                    basis = f"{'、'.join(name(x) for x in base['team'][1:])}的隊伍"
                    head_row, rows = ['分組', '隊友', share], [[c.get('group', '—'), '、'.join(name(x) for x in c['team'][1:]), ratio(c)] for c in mine]
                elif what == '奇波':
                    basis = f"{base['slot']}帶{kibo_name(base['kibo'][0])}"
                    head_row, rows = [f"{base['slot']}的奇波", share, '個人傷害'], [[kibo_name(c['kibo'][0]), ratio(c), c.get('personal', '—')] for c in mine]
                else:
                    basis = f"{base['dingxian']} 定弦"
                    head_row, rows = ['定弦', share, '較前一定弦'], [[c['dingxian'], ratio(c), c.get('gain', '—')] for c in mine]
                body += [f"- {cite_all(s, mine)}比較{base['measure']}，以{spaced(basis)}為 100%。", '', table(head_row, rows)]
    body += ['## 各來源的條件', '', table(['創作者', '評估條件'], [[f"[{s['creator']}]({s['url']})", terms(s)] for s in srcs])]
    head = front('傷害計算', by_creators(srcs, lambda who: f"《藍色星原：旅謠》公測 1.0 的玩家傷害計算：{who}為 {len(mains)} 名主力算的隊伍傷害與靈子、隊友、奇波、定弦的傷害比。"),
                 applies(srcs),
                 'DPS 只在同一來源的條件內可比：' + '；'.join(f"{s['creator']}算的是{s['focus']}，{s['damage_note']}" for s in srcs) + '。',
                 srcs, ['伤害计算', '配隊傷害', 'DPS', '靈子對比', '灵子对比', 'Azur Promilia damage calculation'])
    return head + '\n' + '\n'.join(body)


def housing_page(srcs, claims, facilities, kibo_name):
    ours = [c for c in claims if c['kind'] in HOME and any(c['source'] == s['id'] for s in srcs)]
    by_id = {s['id']: s for s in srcs}
    # Advice in the order of the fact page: gathering, then processing, then the rest.
    order = ['採集設施', *[k for k, f in facilities.items() if f['group'] == '採集'],
             '加工設施', *[k for k, f in facilities.items() if f['group'] == '加工'], '大地圖的設施']
    section = {'muchang': '牧場', 'nongchang': '農場'}

    def kibos(c, when):
        return '、'.join(kibo_name(k) + ('及其進化型' if k in c.get('evolutions', []) else '') for k in c[when])

    def fac(fid, text=None):
        f = facilities[fid]
        return f"[{text or f['name_tw']}](/systems/housing/#{section.get(fid) or f['group'] + '設施'})"
    body = []
    for s in srcs:
        mine = [c for c in ours if c['source'] == s['id']]
        tiers = [c for c in mine if c['kind'] == 'facility']
        if tiers:
            body += ['## 設施的建設先後', '',
                     f"- {cite_all(s, tiers)}把家園設施分 {len(s['scale'])} 級（{'、'.join(s['scale'])}），排的是建設先後，不是重要程度。", '',
                     table(['類別', '設施', f"建設先後（{cite_all(s, tiers)}）", '圖上的建議'],
                           [[c['group'], fac(c['facility']), c['tier'], c.get('note', '—')] for c in tiers])]
    # Each source's Kibo for each work, under one heading: the source's own note says what its early and late mean.
    for kind, heading in (('job', '各工作的奇波'), ('post', '各設施派駐的奇波')):
        if any(c['kind'] == kind for c in ours):
            body += [f'## {heading}', '']
        for s in srcs:
            mine = [c for c in ours if c['source'] == s['id'] and c['kind'] == kind]
            if not mine:
                continue
            body += [f"- {cite_all(s, mine)}的{s[kind + '_note']}。", '']
            if kind == 'job':
                late = any(c['late'] for c in mine)  # a source on the early game alone has no late column
                body.append(table(['工作', f"前期（{s['creator']}）", *(['後期'] if late else [])],
                                  [[f"[{c['job']}](/kibo/work/#{c['job']})", kibos(c, 'early') or '—', *([kibos(c, 'late')] if late else [])]
                                   for c in sorted(mine, key=lambda c: JOBS.index(c['job']))]))
            else:
                body.append(table(['類別', '設施', f"主推奇波（{s['creator']}）", '平替'],
                                  [[c['group'], fac(c['facility'], c.get('label')), f"{kibo_name(c['kibo'][0])} ×{c['count']}",
                                    '、'.join(kibo_name(k) for k in c.get('alt', [])) or '—'] for c in mine]))
    advice = [c for c in ours if c['kind'] == 'advice']
    for heading, keys in (('各設施的建議', order), ('經營的建議', RUNNING)):
        mine = sorted((c for c in advice if (c.get('facility') or c['topic']) in keys),
                      key=lambda c: (keys.index(c.get('facility') or c['topic']), c.get('at', 0)))
        if mine:
            body += [f'## {heading}', '']
            body += [f"- {fac(c['facility']) if c.get('facility') else c['topic']}：{cite(by_id[c['source']], c)}建議{spaced(c['text'])}。" for c in mine]
            body.append('')
    stray = [c for c in advice if (c.get('facility') or c['topic']) not in [*order, *RUNNING]]
    if stray:
        raise SystemExit(f'records/community/claims.json: advice on an unknown topic: {stray[0]}')
    body += ['## 來源的條件', '', table(['創作者', '條件'], [[f"[{s['creator']}]({s['url']})", terms(s)] for s in srcs])]
    head = front('家園配置', "《藍色星原：旅謠》公測 1.0 的玩家家園攻略：設施建設先後、各工作與設施的奇波、經營建議。",
                 applies(srcs),
                 '設施的 T0 到 T2 是建設先後，不是重要程度；奇波推薦只看家園工作的評分與效率，與戰鬥強度無關。',
                 srcs, ['家园配置', '家園攻略', '家园攻略', '家園 優先級', '家园设施优先级', '家園 奇波推薦', '家园奇波推荐'])
    return head + '\n' + '\n'.join(body)


# The default keys that open the page of builds and play order, so that one page is enough to go from an
# order of skills to the keys. The facts are those of systems/controls.md, where every key and its
# sources are; a change there is made here too.
KEY_SOURCES = [  # their titles are read from the controls page's source list
    'https://github.com/X-Zero-L/AzurPromiliaData/blob/9af959edb37ddbd432402ade149afcbf05c15963/CN/tables/optionData.json',
    'https://github.com/X-Zero-L/AzurPromiliaData/blob/9af959edb37ddbd432402ade149afcbf05c15963/CN/tables/guide_pic.json',
    'https://volx.jp/azur-promilia-control/', 'https://gamerch.com/azur-promilia/1036342']


def key_section():
    return ['## 預設按鍵', '',
            table(['動作', 'PC 鍵盤滑鼠', 'PlayStation 手把', 'Xbox 手把'],
                  [['普攻', '滑鼠左鍵', '□', 'X'], ['重擊', '按住滑鼠左鍵', '按住 □', '按住 X'],
                   ['星鳴技（E、常規技）', 'E', '△', 'Y'], ['星決技（R、大招）', 'R', 'R2', 'RT'],
                   ['奇波技能（Q、特技）', 'Q', '方向鍵左', '方向鍵左'], ['反制技（格擋）', '滑鼠右鍵', 'L1', 'LB'],
                   ['閃避', '移動時按 Shift', '○', 'B'], ['合擊', 'F', 'R1', 'RB'],
                   ['切換角色', '1、2、3', '方向鍵左以外的三個方向', '方向鍵左以外的三個方向']]),
            '- 縮寫由左到右依序按：QEZ 是奇波技能、星鳴技、重擊；Z 是重擊，不是 Z 鍵；連招字母裡的 A 是打完一套普攻，「平 A」是普攻。',
            '- 敵人閃黃光時按滑鼠右鍵反制，閃紅光時按 Shift 閃避；合擊要等敵人的架勢槽削減到合擊點才能按。',
            '- 冷卻完畢的星攜技在戰鬥中切換角色時自動施放：入場型由切進來的角色施放，離場型由切走的角色施放（[操作方法](/systems/controls/)）。',
            '- 星決技要星決蓄能滿 100 點才能按。', '']


def key_sources():
    """[(title, url)] of KEY_SOURCES as the controls page lists them."""
    text = (DOCS / 'systems' / 'controls.md').read_text(encoding='utf-8')
    found = {u: json.loads(t) for t, u in re.findall(r'^  - title: (".+")\n    url: (\S+)$', text, re.M)}
    return [(found[u], u) for u in KEY_SOURCES]


def builds_page(srcs, claims, chars, name):
    ours = [c for c in claims if c['kind'] in BUILD and any(c['source'] == s['id'] for s in srcs)]
    by_id = {s['id']: s for s in srcs}
    body = key_section()
    for c in character_order(chars.values()):
        mine = [x for x in ours if x['subject'] == c['slug']]
        if not mine:
            continue
        body += [f"## {c['name_tw']}", '']
        gear = [x for x in mine if x['kind'] == 'gear']
        if gear:
            body.append(table(['來源', '套裝', *GEAR_SLOTS],
                              [[cite(by_id[x['source']], x, f"{by_id[x['source']]['creator']}（{x['stage']}）"),
                                f"[{x['set']}](/systems/gear/#套裝) 4 件" + (f"（{x['quality']}）" if x.get('quality') else ''), *[x['pieces'].get(slot, '—') for slot in GEAR_SLOTS]] for x in gear]))
        for x in mine:
            s = by_id[x['source']]
            if x['kind'] == 'gear_order':
                word = lambda slot: f"{slot}（{x['words'][slot]}）" if slot in x.get('words', {}) else slot
                body.append(f"- {cite(s, x)}的培養順序：{' > '.join(' = '.join(word(slot) for slot in group) for group in x['order'])}。")
            elif x['kind'] == 'dingxian':
                body.append(f"- {cite(s, x)}推薦抽的定弦：{'、'.join(str(n) for n in x['picks'])}。")
        for x in sorted((x for x in mine if x['kind'] == 'play'), key=lambda x: (PLAY.index(x['topic']), list(by_id).index(x['source']), x.get('at', float('inf')))):
            team = f"（{chars[x['team_of']]['name_tw']}的隊伍）" if x.get('team_of') else ''
            body.append(f"- {x['topic']}{team}：{cite(by_id[x['source']], x)}建議{spaced(x['text'])}。")
        body.append('')
    body += ['## 來源的條件', '', table(['創作者', '條件'], [[f"[{s['creator']}]({s['url']})", terms(s)] for s in srcs])]
    head = front('角色養成', by_creators(srcs, lambda who: f"《藍色星原：旅謠》公測 1.0 的玩家養成攻略：{who}為角色選的裝備、靈子、奇波、定弦與操作循環。"),
                 applies(srcs),
                 '裝備、套裝與靈子的名稱依公測 1.0 的遊戲資料；部分攻略的畫面取自第三次測試。',
                 srcs, ['角色养成', '裝備推薦', '装备推荐', '配裝', '配装', '定弦推薦', '定弦推荐', '畢業裝備', '毕业装备'], key_sources())
    return head + '\n' + '\n'.join(body)


def index_page(sources, tier_sources, team_sources, damage_sources, home_sources, build_sources, claims, chars):
    srcs = list(sources.values())
    n_tier = len({c['subject'] for c in claims if c['kind'] == 'tier'})
    n_team = len({c['subject'] for c in claims if c['kind'] == 'team'})
    n_damage = len({c['subject'] for c in claims if c['kind'] in DAMAGE})
    topics = table(['主題', '內容'], [
        ['[強度榜](/community/tier-list/)', f"{creators(tier_sources)}的 {len(tier_sources)} 份公測 1.0 強度榜，{n_tier} 名角色在各榜的梯度"],
        ['[配隊](/community/teams/)', f"{creators(team_sources)}為 {n_team} 名主力排的三人隊伍"],
        ['[傷害計算](/community/damage/)', f"{creators(damage_sources)}為 {n_damage} 名主力算出的隊伍傷害，與靈子、隊友、奇波、定弦的傷害比"],
        ['[家園配置](/community/housing/)', f"{creators(home_sources)}的家園設施建設先後、各工作與設施的奇波、經營建議"],
        ['[角色養成](/community/builds/)', f"{creators(build_sources)}為角色選的裝備、靈子、奇波、定弦與操作循環"],
    ])
    rows = [[s['creator'], s['platform'], f"[{s['title']}]({s['url']})", s['published'], played(s)] for s in srcs]
    head = front('社群攻略', f"《藍色星原：旅謠》公測 1.0 攻略：強度榜、配隊、傷害計算、家園配置與角色養成，出自 {len({s['creator'] for s in srcs})} 位 {'、'.join(platforms(srcs))} 創作者。",
                 applies(srcs),
                 '每項評價都是具名創作者的看法，各有自己的梯度與評估條件，不是遊戲資料。',
                 srcs, ['攻略', 'Azur Promilia guides'])
    body = ['## 主題', '', topics, '## 來源', '', table(['創作者', '平台', '影片', '發布日期', '遊戲版本'], rows)]
    return head + '\n' + '\n'.join(body)


if __name__ == '__main__':
    main()

"""Write records/azurdata.json: facts that 星原檔案室 lacks, from AzurPromiliaData's tables (cache/azurdata/,
pipeline/fetch_azurdata.py) at the commit pinned there: the mainland Android client 1.0.1 (resources 3292500).

Usage (in the site folder), after fetch_azurdata.py and build_launch.py:
  uv run -q --with opencc-python-reimplemented python3 -I pipeline/build_azurdata.py
  uv run -q --with opencc-python-reimplemented python3 -I pipeline/build_azurdata.py --only lingzi_levels   # one key, no Taiwan tables

The repository has no Taiwan text: names are the Taiwan client's where 星原檔案室's Taiwan tables
(cache/promilia/i18n/zh-Hant/) give one for the same item id, else the mainland name by OpenCC s2tw.
The script stops when a table is not what it expects. What it reads:
  gear smelting    CN/tables/accessory.json `smeltReturn` (what one piece returns, by rarity; the rarity
                   index 0-4 is joined to records/launch.json gear by id), accessory_level.json
                   `return_item` (checked for every piece of the gear table: at every level it is the sum of the
                   enhancement costs below it)
  element stove    apc/home_recipes.json, the recipes whose output is one element particle (currency 700-708)
  weekly sale cap  CN/tables/game.json HOME_EXCHANGE_SELL_LIMIT (the value, without a currency)
  Kibo eggs        CN/tables/pet_egg.json (hatch time, affix count and kind weights, special-individual weights
                   0 普通 1 異色 2 閃光 3 異色閃光 as its column comment numbers them), egg_affix.json (kind from
                   `affixname`, type 1 機率 / 2 必定, mutex group), egg_poolitem.json + egg_pooltype.json
                   (pools and weights), egg_prob_list.json (rarity rule ‱: which pool a hatch draws from;
                   kipopool1 神獸 SSR, 2 準神 SR, 3 凡骨 R4-R5, 4 凡骨 R1-R3 by their column comments),
                   egg_guarantee.json (hatches to the designated Kibo)
  special forms    CN/tables/pet.json petDailyRefreshProb (the 04:00 refresh) and petOnceRefreshProb (other
                   refreshes), weights out of 1000000 over 0 普通 1 異色 2 閃光 3 異色閃光 4 星彩 5 星彩閃光 (1-3 as
                   pet_egg's comment, 4-5 as kibo_area_prob's `kiboSpecialType` comment), and petSpecialWeight
                   (which 異色 of several)
  Kibo             JP/tables/pet.json `name` (Japanese name), CN pet `exploreNotice` (the codex's place for a
                   Kibo not yet found), and per Kibo the eggs that hatch it, from the egg tables above
  靈子 levels      CN/tables/soulessence_level.json, soulessence_rank.json (build_lingzi_levels)
  profiles        CN/tables/char_data.json (birthdays), char_plot.json (titles and unlock requirements)
"""
import json
import subprocess
import sys
from collections import Counter
from datetime import date
from pathlib import Path

from opencc import OpenCC

ROOT = Path(__file__).resolve().parent.parent
AZD = ROOT / 'cache' / 'azurdata'
TW = ROOT / 'cache' / 'promilia' / 'i18n' / 'zh-Hant'
RECORDS = ROOT / 'records'
s2tw = OpenCC('s2tw')
PARTICLES = [str(i) for i in range(700, 709)]  # 地 水 火 風 冰 雷 木 光 暗


def load(p):
    return json.loads(Path(p).read_text(encoding='utf-8'))


def table(name):
    return load(AZD / 'CN' / 'tables' / f'{name}.json')


ONLY = {'lingzi_levels': lambda: build_lingzi_levels()}


def only(key):
    """Rebuild one key of records/azurdata.json from the cache at the commit it was built from, without the rest
    (which needs 星原檔案室's Taiwan tables): `--only lingzi_levels`. A full run writes the same value."""
    commit = subprocess.run(['git', '-C', str(AZD), 'rev-parse', 'HEAD'], check=True, capture_output=True, text=True).stdout.strip()
    out = load(RECORDS / 'azurdata.json')
    if out['source']['commit'] != commit:
        sys.exit(f"--only: records/azurdata.json is from {out['source']['commit'][:10]}, the cache at {commit[:10]}: run in full")
    out.pop(key, None)
    out[key] = ONLY[key]()
    (RECORDS / 'azurdata.json').write_text(json.dumps(out, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    print('azurdata', commit[:10], '| only', key)


def main():
    if len(sys.argv) == 3 and sys.argv[1] == '--only' and sys.argv[2] in ONLY:
        return only(sys.argv[2])
    commit = subprocess.run(['git', '-C', str(AZD), 'rev-parse', 'HEAD'], check=True, capture_output=True, text=True).stdout.strip()
    version = load(AZD / 'CN' / 'version.json')
    jp_version = load(AZD / 'JP' / 'version.json')
    items = load(AZD / 'apc' / 'items.json')
    items = items if isinstance(items, list) else items['items']
    cn_name = {str(i['id']).split(':')[-1]: i['name']['zh-CN'] for i in items if isinstance(i.get('name'), dict) and i['name'].get('zh-CN')}
    tw_items = load(TW / 'catalogs' / 'items.json')['items']

    def name(id_):
        f = tw_items.get(id_, {}).get('title')
        if f and f.get('status') == 'official':
            return f['value']
        if id_ not in cn_name:
            sys.exit(f'item {id_}: no name')
        return s2tw.convert(cn_name[id_])

    def parse(s):
        """`3#<item>#<n>|10#<currency>#<n>` -> [(id, n)]"""
        out = []
        for part in filter(None, (s or '').split('|')):
            kind, id_, n = part.split('#')
            if kind not in ('3', '10'):
                sys.exit(f'cost {part}: kind {kind}')
            out.append((id_, int(n)))
        return out

    # Gear smelting.
    gear = load(RECORDS / 'launch.json')['gear']['items']
    acc = table('accessory')['rows']
    star = {}
    for a in acc:
        g = gear.get(str(a['id']))
        if not g:
            sys.exit(f"gear {a['id']}: not in records/launch.json")
        star.setdefault(a['rarity'], set()).add(g['rarity'])
    if any(len(v) != 1 for v in star.values()):
        sys.exit(f'gear rarity index -> stars: {star}')
    star = {k: next(iter(v)) for k, v in star.items()}
    smelt = {}
    for a in acc:
        ret = parse(a['smeltReturn'])
        if len(ret) != 1:
            sys.exit(f"gear {a['id']}: smeltReturn {a['smeltReturn']}")
        kind = a['smeltReturn'].split('#')[0]
        smelt.setdefault(star[a['rarity']], set()).add((kind, *ret[0]))
    if any(len(v) != 1 for v in smelt.values()):
        sys.exit(f'gear: one rarity with several smelt returns {smelt}')
    # kind 3 is an item, kind 10 a currency (尤尼 is currency 2).
    smelt = [{'rarity': r, 'item': name_currency(i, cn_name) if k == '10' else name(i), 'count': n}
             for r, (k, i, n) in sorted(((r, next(iter(v))) for r, v in smelt.items()), reverse=True)]
    # Level rows of ids outside the gear table (older pieces) are not checked.
    levels = {a['id']: [] for a in acc}
    for row in table('accessory_level')['rows']:
        if row['accessoryId'] in levels:
            levels[row['accessoryId']].append(row)
    if any(not rows for rows in levels.values()):
        sys.exit('gear: a piece without level rows')
    checked = 0
    for gid, rows in levels.items():
        rows.sort(key=lambda r: r['level'])
        spent = Counter()
        for row in rows:
            if Counter(dict(parse(row['return_item']))) != spent:
                sys.exit(f"gear {gid} level {row['level']}: return {row['return_item']} is not the cost so far {dict(spent)}")
            spent.update(dict(parse(row['item'])))
            checked += 1

    # Element stove: one recipe per particle; each input set is one choice.
    recipes = [r for r in load(AZD / 'apc' / 'home_recipes.json')
               if len(r['output']) == 1 and r['output'][0]['id'] in PARTICLES]
    if sorted(r['output'][0]['id'] for r in recipes) != PARTICLES:
        sys.exit(f"element stove: outputs {sorted(r['output'][0]['id'] for r in recipes)}")
    stove = []
    for r in sorted(recipes, key=lambda r: r['output'][0]['id']):
        if r['materials'] or len(r['material_choices']) != 1 or r['output'][0]['amount'] != '1':
            sys.exit(f"element stove recipe {r['id']}: materials {r['materials']} choices {list(r['material_choices'])}")
        choices = next(iter(r['material_choices'].values()))
        if any(c['id'] not in PARTICLES or c['type'] != 10 for c in choices):
            sys.exit(f"element stove recipe {r['id']}: a choice that is no particle")
        out = r['output'][0]['id']
        stove.append({'out': name_currency(out, cn_name), 'out_id': out, 'seconds': r['time_seconds'],
                      'from': [{'id': c['id'], 'count': int(c['amount'])} for c in choices]})

    eggs = build_eggs()
    special = build_special()
    kibo_more = build_kibo_more()
    entrust = build_entrust()
    abyss = build_abyss()
    player = build_player_level()
    favor = build_favorability()
    home_level = build_home_level()
    world = build_world_difficulty()
    achievements = build_achievements()
    unit_levels = build_unit_levels()
    talent = build_talent()
    home_tech = build_home_tech()
    gacha = build_gacha()

    game = {r['title']: r['value'] for r in table('game')['rows']}
    out = {
        '_about': 'Written by pipeline/build_azurdata.py from cache/azurdata/ (AzurPromiliaData); do not edit by hand.',
        'source': {'repo': 'https://github.com/X-Zero-L/AzurPromiliaData', 'commit': commit,
                   'client': version['client_version'], 'package': version['resource_versions']['default_package'],
                   'jp_client': jp_version['client_version'].removeprefix('jp-pc-'),
                   'jp_package': jp_version['resource_versions']['default_package']},
        'gear_smelt': smelt, 'gear_refund_levels_checked': checked,
        'element_stove': stove,
        'home_sell_limit': int(game['HOME_EXCHANGE_SELL_LIMIT']),
        'eggs': eggs, 'special_forms': special, 'kibo': kibo_more, 'entrust': entrust, 'abyss': abyss, 'player_level': player,
        'favorability': favor, 'home_level': home_level,
        'world_difficulty': world, 'achievements': achievements, 'unit_levels': unit_levels, 'talent': talent, 'home_tech': home_tech,
        'gacha': gacha, 'lingzi_levels': build_lingzi_levels(), 'profiles': build_profiles(favor),
    }
    (RECORDS / 'azurdata.json').write_text(json.dumps(out, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    print('azurdata', commit[:10], version['resource_versions']['default_package'], '| smelt', len(smelt),
          '| refund levels checked', checked, '| stove', len(stove), '| sell limit', out['home_sell_limit'],
          '| egg pools', len(eggs['pools']), '| affix groups', len(eggs['affix_groups']), '| alt checked', eggs['affix_alt_checked'],
          '| special forms', len(special), '| hatched by eggs', len(eggs['hatched_by']),
          '| codex places', sum(1 for k in kibo_more.values() if k['place']),
          '| home levels', len(home_level), '| gacha', len(gacha), '| home tech nodes', sum(len(c['nodes']) for c in home_tech['categories']), '| talent stages', len(talent['stages']), 'runes', len(talent['runes']), '| hero ranks checked', unit_levels['heroes_checked'], '| achievements', sum(len(g['items']) for t in achievements['tabs'] for g in t['groups']), '| world difficulties', len(world['levels']),
          '| favorability heroes', len(favor['heroes']), 'gifts', len(favor['gifts']),
          '| entrusts', len(entrust['material']), len(entrust['weekly']), len(entrust['crisis']),
          '| abyss levels', sum(len(m['levels']) for m in abyss['modes']), '| player levels', len(player['levels']), 'unlocks', len(player['unlocks']))


TYPES = ['普通', '異色', '閃光', '異色閃光', '星彩', '星彩閃光']


def weights(s, total=None):
    """`k#w|k#w` -> [(k, w)]; with total, the weights must add up to it."""
    out = [(int(k), int(w)) for k, w in (p.split('#') for p in filter(None, (s or '').split('|')))]
    if total is not None and sum(w for _, w in out) != total:
        sys.exit(f'weights {s}: sum {sum(w for _, w in out)}, not {total}')
    return out


def kibo_names():
    pets = load(TW / 'catalogs' / 'pet.json')['items']
    slug = {k['id']: s for s, k in load(RECORDS / 'launch.json')['kibo'].items()}
    def kibo(id_):
        t = (pets.get(str(id_)) or {}).get('title')
        if not t or t.get('status') != 'official':
            sys.exit(f'kibo {id_}: no Taiwan name')
        return {'id': str(id_), 'name': t['value'], 'slug': slug.get(str(id_))}
    return kibo


def build_eggs():
    kibo = kibo_names()
    items = load(TW / 'catalogs' / 'items.json')['items']
    eggs_t = table('pet_egg')
    cn = eggs_t['texts']['zh-CN']
    def egg_name(id_):
        t = (items.get(f'egg-{id_}') or {}).get('title') or {}
        if t.get('status') == 'official':
            return t['value']
        return s2tw.convert(cn[str(next(r['name'] for r in eggs_t['rows'] if r['id'] == id_))])
    rows = eggs_t['rows']
    hatch = {r['eggTime'] for r in rows}
    special = {r['petProb'] for r in rows}
    if len(hatch) != 1 or len(special) != 1:
        sys.exit(f'eggs: hatch times {hatch}, special weights {special}')
    special = [{'type': TYPES[k], 'weight': w} for k, w in weights(special.pop(), 10000)]

    aff = table('egg_affix')
    at = aff['texts']['zh-CN']
    import re
    affix = {}
    for r in aff['rows']:
        if r['type'] not in (1, 2):
            sys.exit(f"egg affix {r['id']}: type {r['type']}")
        affix[r['id']] = {'kind': s2tw.convert(re.sub(r'<[^>]+>', '', at[str(r['affixname'])])),
                          'sure': r['type'] == 2, 'mutex': r['mutexgroup']}
    groups = {}
    for r in rows:
        key = (r['affixquantityweight'], r['affixweight'])
        g = groups.setdefault(key, {'count': [{'n': k, 'weight': w} for k, w in weights(r['affixquantityweight'], 10000)],
                                    'kinds': [], 'eggs': []})
        if not g['kinds'] and any(c['n'] for c in g['count']):
            for k, w in weights(r['affixweight'], 10000):
                if k not in affix:
                    sys.exit(f'egg {r["id"]}: affix {k} not in egg_affix')
                g['kinds'].append({**affix[k], 'weight': w})
        name = egg_name(r['id'])
        if name not in g['eggs']:
            g['eggs'].append(name)
    # An egg named after a Kibo can draw the 異色 affix only when that Kibo has a 異色.
    pt = {r['id']: r['poolTypeProb'] for r in table('egg_pooltype')['rows']}
    pi = {r['id']: r for r in table('egg_poolitem')['rows']}
    has_alt = {r['id']: bool(r.get('petSpecial')) for r in table('pet')['rows']}
    alt_checked = 0
    for r in rows:
        q = pi.get(r['id'])
        pools = [q[k] for k in ('kipopool1', 'kipopool2', 'kipopool3', 'kipopool4') if q and q[k]]
        one = weights(pt[pools[0]]) if len(pools) == 1 else []
        if len(one) != 1 or r['affixquantityweight'] == '0#10000':
            continue
        if ('3#' in r['affixweight'] or '|3#' in r['affixweight']) != has_alt[one[0][0]]:
            sys.exit(f"egg {r['id']}: 異色 affix {r['affixweight']} but Kibo {one[0][0]} 異色 {has_alt[one[0][0]]}")
        alt_checked += 1

    prob = {r['probList']: r for r in table('egg_prob_list')['rows']}
    guar = {r['guaranteeId']: r for r in table('egg_guarantee')['rows']}
    tiers = [('probability_SSR', 'kipopool1'), ('probability_SR', 'kipopool2'),
             ('probability_R5', 'kipopool3'), ('probability_R4', 'kipopool3'),
             ('probability_R3', 'kipopool4'), ('probability_R2', 'kipopool4'), ('probability_R1', 'kipopool4')]
    pooled = []
    for r in rows:
        q = pi.get(r['id'])
        p = prob[r['probList']]
        draws = [(col, pool, p[col]) for col, pool in tiers if p[col]]
        if not q or len(draws) < 2 and not any(len(weights(pt[q[pl]])) > 1 for _, pl, _ in draws if q[pl]):
            continue
        tiers_out = []
        for col, pl, chance in draws:
            if not q[pl]:
                sys.exit(f"egg {r['id']}: rule {r['probList']} draws {col} but {pl} is empty")
            ws = weights(pt[q[pl]])
            tot = sum(w for _, w in ws)
            tiers_out.append({'chance': chance, 'kibo': [{**kibo(k), 'weight': w, 'of': tot} for k, w in ws]})
        g = None
        if q['guaranteegrouprule']:
            gid = int(q['guaranteegrouprule'])
            target = weights(q['guaranteegroup4'])
            if len(target) != 1 or guar[gid]['isRepeatable'] != 1:
                sys.exit(f"egg {r['id']}: guarantee {q['guaranteegrouprule']} {q['guaranteegroup4']}")
            g = {'id': gid, 'hatches': guar[gid]['guaranteeCount'], 'kibo': kibo(target[0][0])}
        pooled.append({'egg': egg_name(r['id']), 'egg_id': str(r['id']), 'tiers': tiers_out, 'guarantee': g})

    # Every egg that hatches each Kibo of the catalogue, single-Kibo eggs included, under the name of the
    # launch build (1.0.0.30): the Taiwan text where it has one, else the 1.0.0.30 mainland name by s2tw.
    # The chance of one hatch is num / den (sum over the rarity rules of rule ‱ × weight / pool total).
    def launch_name(id_):
        t = (items.get(f'egg-{id_}') or {}).get('title') or {}
        if not t:
            return egg_name(id_)
        return t['value'] if t['status'] == 'official' else s2tw.convert(t['value'])
    listed = {k['id'] for k in load(RECORDS / 'launch.json')['kibo'].values()}
    from fractions import Fraction
    hatched_by = {}
    for r in rows:
        q = pi.get(r['id'])
        if not q:
            continue
        p = prob[r['probList']]
        share = {}
        for col, pl in tiers:
            if not p[col]:
                continue
            if not q[pl]:
                sys.exit(f"egg {r['id']}: rule {r['probList']} draws {col} but {pl} is empty")
            ws = weights(pt[q[pl]])
            tot = sum(w for _, w in ws)
            for k, w in ws:
                share[k] = share.get(k, 0) + Fraction(p[col], 10000) * Fraction(w, tot)
        if sum(share.values()) != 1:
            sys.exit(f"egg {r['id']}: chances add up to {sum(share.values())}")
        g = q['guaranteegrouprule'] and weights(q['guaranteegroup4'])[0][0]
        for k, f in share.items():
            if str(k) not in listed:
                sys.exit(f"egg {r['id']}: Kibo {k} outside the catalogue")
            hatched_by.setdefault(str(k), []).append({
                'egg': launch_name(r['id']), 'egg_id': str(r['id']), 'num': f.numerator, 'den': f.denominator,
                'guarantee': guar[int(q['guaranteegrouprule'])]['guaranteeCount'] if g == k else None})
    return {'hatch_seconds': hatch.pop(), 'special_weights': special,
            'affix_groups': list(groups.values()), 'affix_alt_checked': alt_checked, 'pools': pooled,
            'hatched_by': hatched_by}


def build_special():
    kibo = kibo_names()
    listed = {k['id'] for k in load(RECORDS / 'launch.json')['kibo'].values()}
    out = []
    for r in table('pet')['rows']:
        d, o = r.get('petDailyRefreshProb'), r.get('petOnceRefreshProb')
        if not d and not o or str(r['id']) not in listed:  # a Kibo outside the catalogue (土灵仔 500182)
            continue
        if not d or not o:
            sys.exit(f"pet {r['id']}: only one of the refresh weights")
        alt = weights(r.get('petSpecialWeight'))
        # The weights add up to about 1000000, not always exactly (1000001 occurs): keep each total.
        dw, ow = weights(d), weights(o)
        if [k for k, _ in dw] != list(range(6)) or [k for k, _ in ow] != list(range(6)):
            sys.exit(f"pet {r['id']}: refresh weights {d} / {o}")
        if any(abs(sum(w for _, w in x) - 1000000) > 10 for x in (dw, ow)):
            sys.exit(f"pet {r['id']}: refresh weights far from 1000000")
        out.append({**kibo(r['id']),
                    'daily': {TYPES[k]: w for k, w in dw if k}, 'daily_total': sum(w for _, w in dw),
                    'once': {TYPES[k]: w for k, w in ow if k}, 'once_total': sum(w for _, w in ow),
                    'alt_weights': [w for _, w in alt] if len(alt) > 1 else None})
    return out


def build_kibo_more():
    """Per Kibo of the catalogue: the Japanese name (JP/tables/pet.json `name`, the Japanese PC 1.0.2) and the
    place the codex names for a Kibo not yet found (CN pet `exploreNotice`, column comment 奇波获取途径), where
    the text names one: '可前往<地圖>-<地區>[-<方位>]寻找'; the parts are kept, by s2tw."""
    import re
    listed = {k['id'] for k in load(RECORDS / 'launch.json')['kibo'].values()}
    jp = load(AZD / 'JP' / 'tables' / 'pet.json')
    jt = jp['texts']['ja-JP']
    ja = {str(r['id']): jt.get(str(r['name'])) for r in jp['rows']}
    cn = table('pet')
    ct = cn['texts']['zh-CN']
    out = {}
    for r in cn['rows']:
        id_ = str(r['id'])
        if id_ not in listed:
            continue
        if not ja.get(id_):
            sys.exit(f'pet {id_}: no Japanese name')
        hint = ct.get(str(r.get('exploreNotice')), '')
        m = re.fullmatch(r'暂未发现该奇波，可前往(.+)寻找', hint)
        if hint and not m and not re.fullmatch(r'暂未发现该奇波，(去探索一下吧|可通过奇波蛋孵化获得|可通过提高.+好感度获取)', hint):
            sys.exit(f'pet {id_}: codex hint {hint}')
        out[id_] = {'ja': ja[id_], 'place': [s2tw.convert(x) for x in m.group(1).split('-')] if m else None}
    if set(out) != listed:
        sys.exit(f'kibo: not in the mainland pet table {sorted(listed - set(out))}')
    return out


ELEMENT_CODE = {1: '火', 2: '風', 3: '地', 4: '木', 5: '冰', 6: '水', 7: '雷', 8: '光', 9: '暗'}


def build_entrust():
    """委託 and stamina: stamina.json (each of the day's purchases: stamina gained, price), dungeon_material.json
    with its tags (dungeon_material_tag: 基礎材料, 首領挑戰, 武備獲取) and difficulty names, dungeon_weekly.json (往厄殘影,
    as common_item names its tokens: 往厄残影-暗焰兽 …) and dungeon_crisiscrusade.json (危機討伐): per difficulty the
    stamina (消耗体力) or key cost, the recommended level and the rewards the entrust shows (rewardShow; gear as the
    set of the piece, joined by accessory_customed.accessoryId to the launch gear). The element code of
    `recommendedelement` is the one of pet.element, checked against every Kibo of the launch build."""
    launch = load(RECORDS / 'launch.json')
    for r in table('pet')['rows']:
        k = next((v for v in launch['kibo'].values() if str(v['id']) == str(r['id'])), None)
        if k and '、'.join(ELEMENT_CODE[int(x)] for x in str(r['element']).split('|')) != k['element']:
            sys.exit(f"pet {r['id']}: element {r['element']} is not {k['element']}")
    ci = table('common_item')
    gear = launch['gear']['items']
    custom = {str(r['id']): str(r['accessoryId']) for r in table('accessory_customed')['rows']}
    item = item_name

    def rewards(s):
        out, sets, pieces = [], [], []
        for part in filter(None, s.split('|')):
            f = part.split('#')
            kind, id_ = f[0], f[1]
            if kind == '33':
                g = gear.get(custom[id_])
                if not g:
                    sys.exit(f'reward {part}: gear {custom[id_]} not in the launch gear')
                to, name = (sets, g['set']) if g['set'] else (pieces, g['name'])
                if name not in to:
                    to.append(name)
                continue
            name = name_currency(id_, None) if kind == '10' else item(id_) if kind == '3' else sys.exit(f'reward {part}: kind {kind}')
            out.append({'name': name, 'count': int(f[2]) if len(f) > 2 else None})
        return {'items': out, 'gear_sets': sets, 'gear_pieces': pieces}

    buy = [{'n': r['id'], 'stamina': r['stamina'], 'price': rewards(r['price'].replace('|', '#'))['items'][0]}
           for r in table('stamina')['rows']]
    if [b['n'] for b in buy] != list(range(1, len(buy) + 1)):
        sys.exit('stamina: purchase numbers are not 1..n')

    m = table('dungeon_material')
    mt = m['texts']['zh-CN']
    tag_t = table('dungeon_material_tag')
    tags = {r['id']: tag_t['texts']['zh-CN'][str(r['name'])] if 'texts' in tag_t and 'zh-CN' in tag_t['texts'] else r['name']
            for r in tag_t['rows']}
    tag_of = {r['id']: r['tagId'] for r in table('dungeon_material_type')['rows']}
    diff = {r['diff']: r['name'] for r in table('dungeon_material_diff')['rows']}
    material = {}
    for r in m['rows']:
        name = s2tw.convert(mt[str(r['name'])])
        e = material.setdefault(r['type'], {'tag': s2tw.convert(tags[tag_of[r['type']]]), 'name': name, 'stages': []})
        if e['name'] != name:
            sys.exit(f"material entrust type {r['type']}: names {e['name']} and {name}")
        e['stages'].append({'diff': diff[r['diff']], 'level': r['level'], 'stamina': r['stamina'], **rewards(r['rewardShow'])})
    material = sorted(material.values(), key=lambda e: list(tags).index(next(k for k, v in tags.items() if s2tw.convert(v) == e['tag'])))

    w = table('dungeon_weekly')
    wt = w['texts']['zh-CN']
    weekly = {}
    for r in w['rows']:
        cost = r['stamina'].split('#')
        if cost[:2] != ['10', '3']:
            sys.exit(f"weekly {r['id']}: cost {r['stamina']} is not stamina")
        name = s2tw.convert(wt[str(r['name'])])
        weekly.setdefault(name, []).append({'diff': r['difficulty'], 'level': int(wt[str(r['recommendedlevel'])]),
                                            'stamina': int(cost[2]), **rewards(r['rewardShow'])})
    tokens = {s2tw.convert(v) for v in ci['texts']['zh-CN'].values() if isinstance(v, str) and v.startswith('往厄残影-')}
    if {f'往厄殘影-{n}' for n in weekly} != tokens:
        sys.exit(f'weekly: {sorted(weekly)} against the tokens {sorted(tokens)}')

    import re
    c = table('dungeon_crisiscrusade')
    ct = c['texts']['zh-CN']
    crisis = []
    for r in c['rows']:
        key, n = r['stamina'].split('|')
        unlock = re.fullmatch(r'2004#(\d+)', str(r['taskUnlock']))
        if not unlock:
            sys.exit(f"crisis {r['id']}: unlock {r['taskUnlock']}")
        crisis.append({'name': s2tw.convert(ct[str(r['name'])]).strip(), 'npc': s2tw.convert(ct[str(r['entrustNpc'])]),
                       'surprise': {1: False, 2: True}[r['difftype']], 'diff': r['difficulty'], 'level': r['level'],
                       'unlock_level': int(unlock.group(1)),
                       'elements': [ELEMENT_CODE[int(x)] for x in str(r['recommendedelement']).split('|') if x],
                       'cost': {'name': name_currency(key, None), 'count': int(n)}, **rewards(r['rewardShow'])})
    # Which material entrusts are 日常委託: the item and currency names 日常委托-<name><difficulty>.
    import re
    texts = [v for t in (ci, table('currency')) for v in t['texts']['zh-CN'].values() if isinstance(v, str)]
    for e in material:
        e['daily'] = any(v.startswith('日常委托-') and s2tw.convert(v[5:]).rstrip('ⅠⅡⅢⅣⅤⅥ') == e['name'] for v in texts)
    # The keys of 危機討伐 (currency 411, 412): what their descriptions say of the weekly refill.
    cu = table('currency')
    keys = []
    for r in cu['rows']:
        if r['id'] not in (411, 412):
            continue
        d = cu['texts']['zh-CN'][str(r['desc'])]
        m = re.search(r'每周一(?:自动)?恢复(\d+)枚', d)
        x = re.search(r'每周可通过周常活跃宝箱额外获得(\d+)枚', d)
        if not m or not d.startswith(('危机讨伐中', '突发危机讨伐中')):
            sys.exit(f"currency {r['id']}: description {d}")
        keys.append({'name': name_currency(str(r['id']), None), 'surprise': d.startswith('突发'),
                     'weekly': int(m.group(1)), 'weekly_extra': int(x.group(1)) if x else None})
    for c_ in crisis:
        if c_['cost']['name'] != next(k['name'] for k in keys if k['surprise'] == c_['surprise']):
            sys.exit(f"crisis {c_['name']}: key {c_['cost']['name']} against its type")
    return {'stamina_buy': buy, 'material': material, 'keys': keys, 'weekly': [{'name': k, 'stages': v} for k, v in weekly.items()],
            'crisis': crisis}


def build_abyss():
    """日渡塵影 (abbys_*): the modes (abbys_mode: name, 开启条件, 关卡组, 星级奖励组; type 2 汐变圜影 has no fixed
    levels), each level of the fixed modes (abbys_level: 队伍数量, 星数上限, BOSS预览 joined to enemy.json (name,
    petId), 推荐属性 by pet.element's codes, one group per team ('|'; '#' joins a team's elements), 关卡环境buff
    (abbys_buff name and simpleDesc2, the text of the buff pop-up), the three 挑战任务 texts, 关卡首通奖励), the star rewards (abbys_reward), and
    abbys_direct_pass (汐变圜影: the levels a new period clears at three stars). Unlock conditions are
    common_condition 13111 AbbysLevelPass#<level>. The help text (introduction.json) gives the story unlock,
    the 汐变圜影 rules and the character for three stars on 塑流圜影 VII; it is checked, not paraphrased."""
    import re
    L, M = table('abbys_level'), table('abbys_mode')
    lt = L['texts']['zh-CN']
    en_t = table('enemy')
    enemy = {r['id']: r for r in en_t['rows']}
    bt = table('abbys_buff')
    buff = {r['id']: r for r in bt['rows']}
    strip = lambda s: re.sub(r'<[^>]+>', '', s)

    def rewards(s):
        out = []
        for part in filter(None, s.split('|')):
            kind, id_, n = part.split('#')
            out.append({'name': name_currency(id_, None) if kind == '10' else item_name(id_) if kind == '3' else sys.exit(f'abyss reward {part}'),
                        'count': int(n)})
        return out

    levels = {r['id']: r for r in L['rows']}
    modes = []
    for m in M['rows']:
        mode = {'name': s2tw.convert(M['texts']['zh-CN'][str(m['name'])]), 'rotating': m['type'] == 2, 'levels': [], 'stars': []}
        cond = m['condition']
        if cond:
            kind, lv = cond.split('#')
            if kind != '13111':
                sys.exit(f"abyss mode {m['id']}: condition {cond}")
            mode['after'] = s2tw.convert(lt[str(levels[int(lv)]['name'])])
        prev = None
        for lid in filter(None, m['level'].split('|')):
            r = levels[int(lid)]
            want = f'13111#{prev}' if prev else ''
            if r['condition'] != want or r['mode'] != m['id']:
                sys.exit(f'abyss level {lid}: condition {r["condition"]}, mode {r["mode"]}')
            prev = lid
            teams = [[ELEMENT_CODE[int(x)] for x in g.split('#')] for g in str(r['recommandAttr']).split('|')]
            if len(teams) != r['team']:
                sys.exit(f'abyss level {lid}: {len(teams)} element groups for {r["team"]} teams')
            bosses = []
            for b in str(r['boss']).split('|'):
                e = enemy[int(b)]
                bosses.append({'name': s2tw.convert(en_t['texts']['zh-CN'][str(e['name'])]), 'pet': e.get('petId') or None})
            b = buff[r['buffId']]
            task = [s2tw.convert(lt[x]) for x in r['challengeDes'].split('|')]
            if len(task) != r['star']:
                sys.exit(f'abyss level {lid}: {len(task)} tasks for {r["star"]} stars')
            mode['levels'].append({'name': s2tw.convert(lt[str(r['name'])]), 'teams': r['team'], 'elements': teams, 'bosses': bosses,
                                   'buff': {'name': s2tw.convert(bt['texts']['zh-CN'][str(b['name'])]),
                                            'text': s2tw.convert(strip(bt['texts']['zh-CN'][str(b['simpleDesc2'])]))},
                                   'tasks': task, 'first': rewards(r['levelReward'])})
        if m['reward']:
            mode['stars'] = [{'stars': x['num'], 'rewards': rewards(x['reward'])}
                             for x in table('abbys_reward')['rows'] if x['groupId'] == m['reward']]
        modes.append(mode)
    # The rotating mode's periods (abbys_time) carry dates and their own levels: time-limited, not read.
    skip = [{'best': r['highestLevel'], 'skip': r['skipLevel']} for r in table('abbys_direct_pass')['rows']]
    intro = [v for v in table('introduction')['texts']['zh-CN'].values() if '圜影' in v]
    help_ = next(v for v in intro if v.startswith('【参与条件】'))
    for phrase in ('通关主线【第一章·稚嫩的羽翼】后解锁日渡尘影', '恒溯圜影在通关塑流圜影后开启', '汐变圜影会不定时开启，当通关恒溯圜影后可以进入',
                   '当期的汐变圜影持续时间结束后，将无法再获得通关奖励和星级累计奖励'):
        if phrase not in help_:
            sys.exit(f'abyss help text lacks {phrase}')
    act = next(v for v in intro if '活动规则和奖励' in v)
    hm = re.search(r'三星通关「日渡尘影」塑流圜影VII后，可领取四星角色-(\S+?)<', act)
    if not hm or '永久开放' not in act:
        sys.exit('abyss: the activity text is not what is expected')
    hero = table('hero')
    hid = next(str(r['id']) for r in hero['rows'] if hero['texts']['zh-CN'].get(str(r['name'])) == hm.group(1))
    # Japanese names (JP 1.0.2): the modes by row, the system from its help text.
    jm = load(AZD / 'JP' / 'tables' / 'abbys_mode.json')
    for m, r in zip(modes, M['rows']):
        jr = next(x for x in jm['rows'] if x['id'] == r['id'])
        m['ja'] = jm['texts']['ja-JP'][str(jr['name'])]
    jt = load(AZD / 'JP' / 'tables' / 'introduction.json')['texts']['ja-JP'].values()
    ja = next((mm.group(1) for v in jt for mm in [re.search(r'をクリアすると、(.+?)が解放されます', v)] if mm and '円環' in v), None)
    if not ja:
        sys.exit('abyss: no Japanese name in the help text')
    return {'modes': modes, 'direct_pass': skip, 'chapter': '第一章 稚嫩的羽翼', 'three_star_hero': hid, 'ja': ja}


def main_story(task, names):
    """Follow CompleteTask links, not numeric order. Only list main-tab tasks in the
    release environment, excluding type 11 substeps and iOS review-only variants."""
    import re
    conditions = {r['id']: r['name'] for r in table('common_condition')['rows']}
    if conditions[2004] != 'Level' or conditions[2007] != 'CompleteTask' or name_currency('10', None) != '星識經驗':
        sys.exit('main story: condition or currency codes changed')
    after = {}
    for r in task['rows']:
        if r['tabType'] != 1 or r['isReviewMode_tishen'] == 2 or r['type'] == 11:
            continue
        if r['type'] != 1 or r['filter'] != 1 or r['isReviewMode_tishen'] not in (0, 1):
            sys.exit(f"main story: unexpected task {r['id']}")
        prev = level = None
        if r['unlockcondition']:
            m = re.fullmatch(r'2007#(\d+)(?:\|2004#(\d+))?', r['unlockcondition'])
            if not m:
                sys.exit(f"main story {r['id']}: unexpected condition")
            prev, level = int(m[1]), int(m[2]) if m[2] else None
        xp = [int(x.split('#')[2]) for x in r['taskReward'].split('|') if x.startswith('10#10#')]
        if prev in after or len(xp) > 1:
            sys.exit(f"main story {r['id']}: ambiguous prerequisite chain or experience")
        after[prev] = {'id': r['id'], 'name': names[r['id']], 'level': level, 'exp': xp[0] if xp else None}
    chain, prev = [], None
    while prev in after:
        chain.append(after.pop(prev))
        prev = chain[-1]['id']
    if after or not chain:
        sys.exit('main story: expected one connected task chain')
    return chain


def build_player_level():
    """星識等級 (player_level: 星识等级, 升级需要经验值, 体力上限, 奖励), and what it unlocks: system_unlock rows whose
    解锁且条件 joins conditions with && and names a level (common_condition 2004 Level, shown 星识等级需达到{playerlevel}级),
    with their tasks (12045 CompleteTaskStep and 2007 CompleteTask, task.json names). Levels 999 and 9999 lock a
    system, level 1 is every player's; both are left out, and so is a system whose locked text says 暂未开放."""
    import re
    pl = table('player_level')
    levels = []
    for r in pl['rows']:
        items = []
        for part in filter(None, r['reward'].split('|')):
            kind, id_, n = part.split('#')
            if kind != '10':
                sys.exit(f'player level {r["id"]}: reward {part}')
            items.append({'name': name_currency(id_, None), 'count': int(n)})
        levels.append({'lv': r['id'], 'exp': r['exp'], 'stamina': r['stamina'], 'reward': items})
    if [x['lv'] for x in levels] != list(range(1, len(levels) + 1)):
        sys.exit('player_level: levels are not 1..n')
    task = table('task')
    task_name = {r['id']: s2tw.convert(task['texts']['zh-CN'][str(r['name'])]) for r in task['rows']}
    su = table('system_unlock')
    st = su['texts']['zh-CN']
    names = {r['id']: st.get(str(r['name']), r['name']) for r in su['rows']}
    unlocks = []
    for r in su['rows']:
        cond = r['unlockCondi']
        if '2004#' not in cond:
            continue
        parts = [x.strip('()') for x in cond.split('&&')]
        if any('|' in x for x in parts):
            sys.exit(f'system_unlock {r["id"]}: {cond}')
        lv, tasks = None, []
        for x in parts:
            f = x.split('#')
            if f[0] == '2004':
                lv = int(f[1])
            elif f[0] in ('12045', '2007'):
                tasks.append({'name': task_name[int(f[1])], 'whole': f[0] == '2007'})
            else:
                sys.exit(f'system_unlock {r["id"]}: condition {x}')
        if lv in (1, 999, 9999) or '暂未开放' in st.get(str(r['lockTips']), ''):
            continue
        up = names.get(r['upOneLevel']) if r['upOneLevel'] else None
        unlocks.append({'name': s2tw.convert(names[r['id']]), 'parent': s2tw.convert(up) if up else None, 'level': lv,
                        'tasks': tasks})
    unlocks.sort(key=lambda u: u['level'])
    return {'levels': levels, 'unlocks': unlocks, 'main_story': main_story(task, task_name)}


def build_favorability():
    """角色好感度 (hero_favorability_exp: 好感度等级, 提升至下级所需好感度经验值; hero_favorability_info: per character
    and level 等级对应属性加值, 等级对应奖励 and 好感度等级描述; hero_favorability_gift: 一般好感度, 喜爱好感度, 喜爱角色).
    The attribute codes are named by pet_attributeinheritance (2001 攻击, 2005 生命). Each level's attribute, reward
    and unlocks are checked to be the same for every character, except the level-10 item and the 剧情 parts, which
    are kept per character. The describing text is parsed only to count letters and stories and to read the
    剧情's reward, and is checked against the attribute column."""
    import re
    ex = sorted(table('hero_favorability_exp')['rows'], key=lambda r: r['favorabilityLevel'])
    if [r['favorabilityLevel'] for r in ex] != list(range(len(ex))) or ex[-1]['favorabilityExp'] != 0:
        sys.exit('hero_favorability_exp: levels')
    to_level = {r['favorabilityLevel'] + 1: r['favorabilityExp'] for r in ex[:-1]}
    pai = table('pet_attributeinheritance')
    attr_name = {str(r['attrVal']): pai['texts']['zh-CN'][str(r['name'])] for r in pai['rows']}

    def reward(s):
        out = []
        for part in filter(None, s.split('|')):
            kind, id_, n = part.split('#')
            if kind == '10':
                out.append({'name': name_currency(id_, None), 'count': int(n), 'item': id_, 'kind': 'currency'})
            elif kind == '3':
                out.append({'name': item_name(id_), 'count': int(n), 'item': id_, 'kind': 'item'})
            else:
                sys.exit(f'favorability reward {part}')
        return out

    info = table('hero_favorability_info')
    it = info['texts']['zh-CN']
    common, heroes = {}, {}
    for r in sorted(info['rows'], key=lambda r: (r['heroId'], r['favorabilityLevel'])):
        h, lv = str(r['heroId']), r['favorabilityLevel']
        attrs = []
        for part in filter(None, r['levelUpAttribute'].split('|')):
            code, v = part.split('#')
            attrs.append({'name': s2tw.convert(attr_name[code]), 'value': int(v)})
        letters = stories = 0
        plots = []
        for line in (it[k] for k in r['info'].split('|')):
            m = re.fullmatch(r'<属性>角色(.+)\+(\d+)', line)
            if m:
                if {'name': s2tw.convert(m.group(1)), 'value': int(m.group(2))} not in attrs:
                    sys.exit(f'favorability {r["id"]}: text {line} vs {attrs}')
                continue
            m = re.fullmatch(r'<信件>解锁邮局信件\*(\d+)', line)
            if m:
                letters += int(m.group(1))
                continue
            m = re.fullmatch(r'<故事>解锁故事\*(\d+)', line)
            if m:
                stories += int(m.group(1))
                continue
            m = re.fullmatch(r'<剧情>解锁剧情\*1，完成可获得(.+)\*(\d+)', line)
            if m:
                plots.append({'level': lv, 'name': s2tw.convert(m.group(1)), 'count': int(m.group(2))})
                continue
            sys.exit(f'favorability {r["id"]}: text {line}')
        rw = reward(r['reward'])
        own = [x for x in rw if x['kind'] == 'item' and x['item'].startswith('112')]
        rest = [x for x in rw if x not in own]
        key = (lv, json.dumps(attrs, ensure_ascii=False), json.dumps(rest, ensure_ascii=False), letters, stories, len(own))
        if lv not in common:
            common[lv] = key
        elif common[lv] != key:
            sys.exit(f'favorability {r["id"]}: level {lv} differs between characters')
        e = heroes.setdefault(h, {'item': None, 'plots': [], 'likes': []})
        if own:
            e['item'] = own[0]['name']
        e['plots'] += plots
    levels = []
    for lv, (_, a, rw, letters, stories, own) in sorted(common.items()):
        levels.append({'lv': lv, 'exp': to_level[lv], 'attrs': json.loads(a), 'reward': json.loads(rw),
                       'own_item': bool(own), 'letters': letters, 'stories': stories})
    if [x['lv'] for x in levels] != sorted(to_level) or any(not e['item'] for e in heroes.values()):
        sys.exit('favorability: levels or level-10 items')
    g = table('hero_favorability_gift')
    gifts = []
    for r in g['rows']:
        likes = [x for x in str(r['favourHero']).split('|') if x]
        if not likes or any(x not in heroes for x in likes):
            sys.exit(f'favorability gift {r["id"]}: {r["favourHero"]}')
        name = item_name(str(r['id']))
        gifts.append({'name': name, 'normal': r['normalValue'], 'liked': r['favourValue']})
        for x in likes:
            heroes[x]['likes'].append(name)
    return {'levels': levels, 'heroes': heroes, 'gifts': gifts}


def build_profiles(favor):
    """Read birthdays and actual plot rows. Check plot conditions against their hints and favorability levels."""
    import re

    data = table('char_data')
    characters = {r['id']: r for r in data['rows']}
    expected = set(favor['heroes']) | {'199001', '199002'}
    if len(characters) != len(data['rows']) or {str(i) for i in characters} != expected:
        sys.exit('char_data: expected one row per favorability hero and Starborn form')

    profiles = {}
    for hero, row in sorted(characters.items()):
        birthday = data['texts']['zh-CN'][row['characterBirthday']]
        if birthday == '？月？日':
            birthday = None
        else:
            match = re.fullmatch(r'([1-9][0-9]?)月([1-9][0-9]?)日', birthday)
            if not match:
                sys.exit(f'char_data {hero}: unexpected birthday {birthday!r}')
            try:
                date(2000, *map(int, match.groups()))
            except ValueError:
                sys.exit(f'char_data {hero}: invalid birthday {birthday!r}')
        profiles[str(hero)] = {'birthday': birthday, 'plots': []}

    plot_data = table('char_plot')
    rows = plot_data['rows']
    texts = plot_data['texts']['zh-CN']
    if len({r['id'] for r in rows}) != len(rows) or len({r['taskId'] for r in rows}) != len(rows):
        sys.exit('char_plot: duplicate plot or task ID')
    last_plot = {}
    for row in sorted(rows, key=lambda r: (r['heroId'], r['order'])):
        hero, plot = row['heroId'], row['id']
        if hero not in characters:
            sys.exit(f'char_plot {plot}: unknown character {hero}')
        plots = profiles[str(hero)]['plots']
        previous = last_plot.get(hero)
        if row['order'] != len(plots) + 1 or row['exId'] != (previous['id'] if previous else 0):
            sys.exit(f"char_plot {plot}: unexpected order {row['order']} or exId {row['exId']}")

        condition = row['unlockCondition']
        match = re.fullmatch(r'13000#([1-9][0-9]*)#([1-9][0-9]*)\|(2004|2007)#([1-9][0-9]*)', condition)
        if not match or int(match[1]) != hero:
            sys.exit(f'char_plot {plot}: unexpected unlock condition {condition!r}')
        level, kind, value = int(match[2]), match[3], int(match[4])
        player_level = None
        if previous:
            if kind != '2007' or value != previous['taskId']:
                sys.exit(f'char_plot {plot}: unlock condition must reference the previous plot task')
            extra_hint = '完成前置剧情任务后解锁'
        else:
            if kind != '2004':
                sys.exit(f'char_plot {plot}: expected a player level condition for the first plot')
            player_level = value
            extra_hint = f'星识等级达到{value}级后解锁'

        name = data['texts']['zh-CN'][characters[hero]['characterName']]
        hints = [texts[k] for k in row['unlockConditionText'].split('|')]
        if texts[row['name']] != name or hints != [f'{name}牵绊{level}级解锁', extra_hint]:
            sys.exit(f'char_plot {plot}: unlock hints {hints!r} disagree with {condition!r}')
        title = s2tw.convert(texts[row['title']])
        if not title.strip() or any(p['title'] == title for p in plots):
            sys.exit(f'char_plot {plot}: missing or duplicate title {title!r}')
        plots.append({'title': title, 'level': level, 'player_level': player_level,
                      'previous': plots[-1]['title'] if previous else None})
        last_plot[hero] = row

    for hero, profile in profiles.items():
        levels = [p['level'] for p in profile['plots']]
        rewards = favor['heroes'].get(hero, {}).get('plots', [])
        if levels != [r['level'] for r in rewards]:
            sys.exit(f'char_plot {hero}: levels {levels} disagree with favorability plot rewards')
    return profiles


def build_home_tech():
    """家園心得 (UI 家园心得, 心得点, 熟练度; tables home_technology*). home_technology per node: 名称, 所需消耗科技点,
    解锁条件 (2004 星識等級), 建筑解锁/升级后新增的生产物品 (products recipe ids, named by their 产出道具: items and saddles
    by item_name, facilities by home_building's name), 升级效果描述
    (the <color> tags dropped); home_technology_tree: 科技类型 (category), 前置科技种类ID, 是否自动解锁; home_technology_type:
    类型名称, 每日可获得经验上限; home_technology_level (play_level, 奖励科技点) is
    kept in the records but not shown: whether play_level is the player's level or a category's 熟练度 is not stated. system_unlock 702 家园心得 gives when it opens. Left out: seven nodes named only by a
    number with no effect text (19050 … 29060), the effect text of 工业's root (it says 测试配置), the buff columns, and
    which pool the points go to (each category names its own currency, 201 202 204, whose names do not match it)."""
    import re
    ht, tree, typ = table('home_technology'), table('home_technology_tree'), table('home_technology_type')
    tx, tt = ht['texts']['zh-CN'], typ['texts']['zh-CN']
    tr = {r['id']: r for r in tree['rows']}
    prod = {str(r['id']): r['rewardId'] for r in table('products')['rows']}
    hb = table('home_building')
    building = {str(r['id']): s2tw.convert(hb['texts']['zh-CN'][str(r['name'])]) for r in hb['rows']}
    def named(spec):
        kind, id_, _ = spec.split('#')
        if kind == '10':
            return name_currency(id_, None)
        if kind in ('3', '25'):  # 25 is a saddle (reward_type: mount_saddle), an item in the Taiwan catalog
            return item_name(id_)
        if kind == '13':  # reward_type: home_building
            return building[id_]
        sys.exit(f'product {spec}')
    placeholder = {r['type'] for r in ht['rows'] if tx[str(r['objName'])].isdigit() and not tx.get(str(r['effectDescription']))}
    node_name = {r['type']: s2tw.convert(tx[str(r['objName'])]) for r in ht['rows']}
    if any(r['level'] != 1 for r in ht['rows']) or len({r['type'] for r in ht['rows']}) != len(ht['rows']):
        sys.exit('home_technology: a node has more than one level')
    cats = []
    for t in sorted(typ['rows'], key=lambda r: r['categroy']):
        nodes = []
        for r in sorted((r for r in ht['rows'] if tr[r['type']]['category'] == t['categroy']), key=lambda r: r['id']):
            if r['type'] in placeholder:
                continue
            node = tr[r['type']]
            pre = [int(x) for x in filter(None, str(node['pretechnologyTypeId']).split('|'))]
            if any(x in placeholder for x in pre):
                sys.exit(f'home_technology {r["id"]}: a placeholder prerequisite')
            cond = r['unlockCondi1']
            if cond and not cond.startswith('2004#'):
                sys.exit(f'home_technology {r["id"]}: condition {cond}')
            effect = re.sub(r'</?color[^>]*>', '', tx.get(str(r['effectDescription']), ''))
            if '测试' in effect:
                effect = ''
            if re.search(r'[<>]', effect):
                sys.exit(f'home_technology {r["id"]}: markup left in {effect}')
            products = list(dict.fromkeys(named(prod[x]) for x in filter(None, str(r['newTechnologyProduct']).split('|'))))
            nodes.append({'name': node_name[r['type']], 'level': int(cond.split('#')[1]) if cond else None,
                          'pre': [node_name[x] for x in pre], 'point': r['point'], 'auto': bool(node['isAutoUnlock']),
                          'effect': s2tw.convert(effect), 'products': products})
        cats.append({'name': s2tw.convert(tt[str(t['technologyName'])]), 'daily_exp': t['expUpperLimit'], 'nodes': nodes})
    pts = [{'level': r['id'], 'points': r['technologyCount']} for r in sorted(table('home_technology_level')['rows'], key=lambda r: r['id'])]
    return {'categories': cats, 'points': pts, 'left_out': len(placeholder)}


def build_talent():
    """星賜臨階 (talent_rank per character: 星赐临阶等级, RANK提升消耗符文 (five talent_rune ids), RANK提升消耗材料,
    星赐临阶的等级下限, RANK提升获得特殊属性, 向上突破需要条件; talent_rune: 对应符文道具id, 装配符文消耗金币, 装配符文消耗货币,
    符文提供的属性, 符文类型, 是否可以直接获得; talent_rune_compose: 材料; talent_rank_reward: 临阶度, 临阶奖励). UI words: 星赐,
    临阶, 临阶度提升奖励. Each stage's row is shown as the table gives it. The stages are checked to be the same for every
    released character but for the material item and the five runes of each stage, both kept per character
    (the runes as the distinct layouts with their characters). Attribute codes are named by battle_info
    (all flat: isRatio 0). 装配符文消耗金币 is read as 尤尼, as 星原檔案室 does. Of 符文升级的技能 (x技能，升y级) only y is kept: which
    skill the index x names is not given, the compose unlock conditions, and 2009|2 (the
    condition of every row)."""
    bi = table('battle_info')
    attr = {}
    for r in bi['rows']:
        attr[str(r['attrVal'])] = (s2tw.convert(bi['texts']['zh-CN'].get(str(r['name']), '')), r['isRatio'])
    def attrs(spec, where):
        out = []
        for part in filter(None, spec.split('|')):
            k, v = part.split('#')
            name, ratio = attr[k]
            if ratio or not name:
                sys.exit(f'{where}: attribute {k} is a ratio or has no name')
            out.append({'name': name, 'value': int(v)})
        return out
    def costs(spec, where):
        out = []
        for part in filter(None, spec.split('|')):
            f = part.split('#')
            if len(f) == 2:
                f = ['10', *f]
            kind, id_, n = f
            if kind == '10':
                out.append({'name': name_currency(id_, None), 'count': int(n)})
            elif kind == '3':
                out.append({'name': item_name(id_), 'count': int(n)})
            else:
                sys.exit(f'{where}: cost {part}')
        return out
    released = {str(c['id']): c for c in load(RECORDS / 'characters.json')}
    by_hero = {}
    for r in table('talent_rank')['rows']:
        if str(r['heroId']) in released:
            by_hero.setdefault(str(r['heroId']), []).append(r)
    sigs, material = set(), {}
    for h, rows in by_hero.items():
        rows.sort(key=lambda r: int(r['rank']))
        if [int(r['rank']) for r in rows] != list(range(1, len(rows) + 1)) or any(r['condition'] != '2009|2' for r in rows):
            sys.exit(f'talent_rank {h}: stages or condition')
        mats = set()
        stages = []
        for r in rows:
            parts = [x for x in filter(None, r['rankBreakthroughCoin'].split('|'))]
            for x in parts:
                if x.startswith('3#'):
                    mats.add(x.split('#')[1])
            stages.append((int(r['rank']), int(r['rankLevelLimit']), '|'.join(x if not x.startswith('3#') else '3#M#' + x.split('#')[2] for x in parts),
                           r['attribute'], len(r['rankBreakthroughItem'].split('|'))))
        if len(mats) != 1:
            sys.exit(f'talent_rank {h}: materials {mats}')
        material[h] = mats.pop()
        sigs.add(tuple(stages))
    if len(sigs) != 1:
        sys.exit(f'talent_rank: {len(sigs)} stage tables apart from the material')
    stages = []
    for rank, lv, cost, at, slots in sigs.pop():
        if slots != 5:
            sys.exit(f'talent_rank stage {rank}: {slots} runes')
        c = costs('|'.join(x for x in cost.split('|') if not x.startswith('3#')), f'talent_rank {rank}')
        m = next((int(x.split('#')[2]) for x in cost.split('|') if x.startswith('3#')), 0)
        stages.append({'rank': rank, 'level_min': lv, 'cost': c, 'material_count': m, 'attrs': attrs(at, f'talent_rank {rank}')})
    chars = sorted(released.values(), key=lambda c: c['id'])
    materials = [{'id': str(c['id']), 'name': c['name_tw'], 'material': item_name(material[str(c['id'])])}
                 for c in chars if str(c['id']) in material]
    rt = table('talent_rune')
    compose = {str(r['id']): r['items'] for r in table('talent_rune_compose')['rows']}
    runes = []
    for r in sorted(rt['rows'], key=lambda r: r['id']):
        item = str(r['runeItem'])
        if r['equipRuneCost']:
            sys.exit(f'talent_rune {r["id"]}: extra cost')
        runes.append({'id': r['id'], 'name': item_name(item), 'type': s2tw.convert(rt['texts']['zh-CN'][str(r['runeTypeName'])]),
                      'attrs': attrs(r['runeAttribute'], f'talent_rune {r["id"]}'),
                      'equip': [{'name': name_currency('2', None), 'count': int(r['equipRuneThroughCoin'])}] + costs(r['equipRuneCoin'], f'talent_rune {r["id"]}'),
                      'compose': costs(compose[item], f'compose {item}') if item in compose else None,
                      'skill_up': int(r['runeSkill'].split('#')[1]) if r['runeSkill'] else None,
                      'drop': bool(r['isDrop'])})
        if (r['runeTypeEngName'] == 'SKILLGIFT') != bool(r['runeSkill']):
            sys.exit(f'talent_rune {r["id"]}: skill runes and skill levels disagree')
    rune_name = {str(r['id']): item_name(str(r['runeItem'])) for r in rt['rows']}
    layouts = {}
    for c in chars:
        rows = by_hero.get(str(c['id']))
        if rows:
            key = tuple(tuple(rune_name[x] for x in r['rankBreakthroughItem'].split('|')) for r in rows)
            layouts.setdefault(key, []).append(str(c['id']))
    layouts = [{'heroes': hs, 'stages': [list(x) for x in key]} for key, hs in layouts.items()]
    rewards = [{'level': r['level'], 'reward': costs(r['item'], f'talent_rank_reward {r["id"]}')}
               for r in sorted(table('talent_rank_reward')['rows'], key=lambda r: r['level'])]
    return {'stages': stages, 'materials': materials, 'layouts': layouts, 'runes': runes, 'rewards': rewards}


def build_unit_levels():
    """角色與奇波等級. hero_level and pet_level (等级, 经验, 升级条件): a row's experience is what the next level needs,
    as in player_level (the last row's is not shown); 升级条件 is common_condition 2004 Level for every row and is kept
    as the table gives it, per row. hero_rank (突破阶级, 向上突破消耗金币, 向上突破需要条件, 等级上限) for the released
    characters (records/characters.json), checked to be the same for each: the condition is 2009 WorldDifficulty, and
    the cost is read as 尤尼 because 向上突破消耗道具 names currency 2 (尤尼, whose icon is the gold coin) in every row that
    costs. Left out: 突破获得特殊属性 and 突破解锁技能 (whether a row's values come with that breakthrough or the next is
    not stated)."""
    def levels(name):
        rows = sorted(table(name)['rows'], key=lambda r: int(r['lv']))
        if [int(r['lv']) for r in rows] != list(range(1, len(rows) + 1)):
            sys.exit(f'{name}: levels are not 1..n')
        out = []
        for r in rows:
            kind, _, n = r['condition'].partition('|')
            if kind != '2004':
                sys.exit(f'{name} {r["lv"]}: condition {r["condition"]}')
            out.append({'lv': int(r['lv']), 'exp': int(r['exp']), 'player_level': int(n)})
        return out
    released = {str(c['id']) for c in load(RECORDS / 'characters.json')}
    by_hero = {}
    for r in table('hero_rank')['rows']:
        if str(r['heroId']) in released:
            by_hero.setdefault(str(r['heroId']), []).append(r)
    sigs = set()
    for h, rows in by_hero.items():
        ranks = []
        for r in sorted(rows, key=lambda r: int(r['rank'])):
            coin = int(r['rankBreakthroughCoin'])
            if coin and r['rankBreakthroughItem'] != '10#2#1' or not coin and (r['rankBreakthroughItem'] or r['condition']):
                sys.exit(f'hero_rank {r["id"]}: item {r["rankBreakthroughItem"]} coin {coin}')
            kind, _, n = r['condition'].partition('|')
            if coin and kind != '2009':
                sys.exit(f'hero_rank {r["id"]}: condition {r["condition"]}')
            ranks.append((int(r['rank']), int(r['rankLevelLimit']), coin, int(n) if coin else None))
        sigs.add(tuple(ranks))
    if len(sigs) != 1:
        sys.exit(f'hero_rank: {len(sigs)} different breakthrough tables among the released characters')
    ranks = [{'rank': a, 'cap': b, 'coin': c, 'difficulty': d} for a, b, c, d in sigs.pop()]
    return {'hero': levels('hero_level'), 'pet': levels('pet_level'), 'ranks': ranks, 'heroes_checked': len(by_hero)}


LINGZI_RARITY = {2: 'R', 3: 'SR', 4: 'SSR'}


def build_lingzi_levels():
    """靈子等級與突破. soulessence_level (等级, 稀有度, 经验, 总经验) per rarity: a row's 经验 is what the next level
    needs, which 总经验 confirms (总经验 of level n+1 is that of n plus 经验 of n, checked for every row); the rarity
    codes 2/3/4 are read as R/SR/SSR by joining soulessence.rarity to records/launch.json `lingzi` for every 靈子.
    soulessence_rank (突破阶级, 等级上限, 突破消耗金币, 突破所需条件, 突破所需道具) for every 靈子, checked to be the same
    for all: 突破所需道具 is empty in every row, the condition is common_condition 2004 Level (星識等級) where the row
    costs and '0' where it does not, and the cost is read as 尤尼 like the other 金币 columns. Left out: soulessence
    reishiExp, decomposed and gradeItem (what each gives is not stated, or names items without Taiwan text here),
    soulessence_grade and soulessence_value."""
    launch = load(RECORDS / 'launch.json')['lingzi']
    souls = table('soulessence')['rows']
    if {str(r['id']) for r in souls} != set(launch):
        sys.exit('soulessence: not the 靈子 of records/launch.json')
    for r in souls:
        if LINGZI_RARITY.get(r['rarity']) != launch[str(r['id'])]['rarity']:
            sys.exit(f"soulessence {r['id']}: rarity {r['rarity']} is {launch[str(r['id'])]['rarity']} in the launch data")
    levels = {}
    for code, rarity in LINGZI_RARITY.items():
        rows = sorted((r for r in table('soulessence_level')['rows'] if r['rarity'] == code), key=lambda r: r['lv'])
        if [r['lv'] for r in rows] != list(range(1, len(rows) + 1)) or rows[0]['exp_all'] != 0 or rows[-1]['exp'] != 0:
            sys.exit(f'soulessence_level {rarity}: levels are not 1..n from 0, or the last row has experience')
        for a, b in zip(rows, rows[1:]):
            if b['exp_all'] != a['exp_all'] + a['exp']:
                sys.exit(f"soulessence_level {rarity} {b['lv']}: total {b['exp_all']} is not {a['exp_all']} + {a['exp']}")
        levels[rarity] = [{'lv': r['lv'], 'exp': r['exp'], 'total': r['exp_all']} for r in rows]
    by_soul = {}
    for r in table('soulessence_rank')['rows']:
        by_soul.setdefault(r['relatedId'], []).append(r)
    if set(by_soul) != {r['id'] for r in souls}:
        sys.exit('soulessence_rank: not one table per 靈子')
    sigs = set()
    for sid, rows in by_soul.items():
        ranks = []
        for r in sorted(rows, key=lambda r: r['rank']):
            coin = int(r['rankUpCoin'])
            if r['rankUpItem'] or r['rankUpAttribute'] or r['rankUpAttributeAll']:
                sys.exit(f"soulessence_rank {r['id']}: item or attribute {r['rankUpItem']!r} {r['rankUpAttribute']!r}")
            kind, _, n = r['condition'].partition('|')
            if coin and (kind != '2004' or not n.isdigit()) or not coin and r['condition'] != '0':
                sys.exit(f"soulessence_rank {r['id']}: condition {r['condition']} with cost {coin}")
            ranks.append((r['rank'], r['rankLevelLimit'], coin, int(n) if coin else None))
        sigs.add(tuple(ranks))
    if len(sigs) != 1:
        sys.exit(f'soulessence_rank: {len(sigs)} different breakthrough tables')
    ranks = [{'rank': a, 'cap': b, 'coin': c, 'player_level': d} for a, b, c, d in sigs.pop()]
    if ranks[-1]['cap'] != len(levels['SSR']):
        sys.exit(f"soulessence_rank: last cap {ranks[-1]['cap']}, levels {len(levels['SSR'])}")
    return {'levels': levels, 'ranks': ranks, 'checked': len(by_soul)}


def build_gacha():
    """The pools of the client (gacha: 卡池ID, 卡池类型, 卡池名字; gacha_type: 卡池类型中文名; gacha_pool: UP五星角色,
    UP五星灵子, UP四星角色, UP四星灵子), to check records/banners.json against: per gachaId the mainland names and the
    rate-up ids, kind 1 a character, 9 a 靈子. 开始结束时间 is an id into common_timelimit, which the repository lacks,
    so no date is read here."""
    g, gt, gp = table('gacha'), table('gacha_type'), table('gacha_pool')
    names, types = g['texts']['zh-CN'], {r['id']: gt['texts']['zh-CN'][r['name']] for r in gt['rows']}
    pool = {r['gachaId']: r for r in gp['rows']}
    kinds = {'1': 'character', '9': 'lingzi'}

    def ups(s):
        out = []
        for part in filter(None, s.split('|')):
            kind, id_, n = part.split('#')
            if kind not in kinds or n != '1':
                sys.exit(f'gacha_pool: rate-up {part}')
            out.append({'kind': kinds[kind], 'id': id_})
        return out
    out = {}
    for r in sorted(g['rows'], key=lambda r: r['gachaId']):
        p = pool.get(r['gachaId'])
        if not p or r['gachaType'] not in types:
            sys.exit(f"gacha {r['gachaId']}: no pool row or no type")
        out[str(r['gachaId'])] = {'name_cn': names[r['gachaName']], 'type_cn': types[r['gachaType']],
                                  'up5': ups(p['UP_hero_SSR']) + ups(p['UP_soulessence_SSR']),
                                  'up4': ups(p['UP_hero_SR']) + ups(p['UP_soulessence_SR'])}
    return out


def build_achievements():
    """成就 (achievement: 成就名称, 成就描述, 成就点数, 所属成就组; achievement_group: 大组 type 1 with 页签排序,
    小组 type 2 tied to its 大组 by 成就组关联; achievement_award: 所需成就点数 and 对应奖励). Names and descriptions are the
    mainland text by s2tw. Every achievement's own 发放奖励 is empty, which the page states. Left out: 成就奖杯等级
    (one-to-one with the points but for one row), 完成条件 and 计数参数 (the description states the condition), the
    group reward (marked 废弃), icons, and the GC and PS5 ids."""
    ach, grp, award = table('achievement'), table('achievement_group'), table('achievement_award')
    at, gt = ach['texts']['zh-CN'], grp['texts']['zh-CN']
    if any(r['reward'] for r in ach['rows']) or any(r['nextAchi'] for r in ach['rows']):
        sys.exit('achievement: an achievement now has its own reward or a next step')
    big = sorted((r for r in grp['rows'] if r['achiType'] == 1), key=lambda r: r['achiOrder'])
    small = [r for r in grp['rows'] if r['achiType'] == 2]
    if len(big) + len(small) != len(grp['rows']) or any(r['achiGroupId'] not in {b['id'] for b in big} for r in small):
        sys.exit('achievement_group: a group is neither a tab nor tied to one')
    by_group = {}
    for r in sorted(ach['rows'], key=lambda r: r['id']):
        by_group.setdefault(r['groupId'], []).append(
            {'id': r['id'], 'name': s2tw.convert(at[r['achiName']]), 'desc': s2tw.convert(at[r['achiDesc']]), 'points': r['achPoint']})
    if set(by_group) - {r['id'] for r in small}:
        sys.exit(f'achievement: groups {set(by_group) - {r["id"] for r in small}} are no 小组')
    tabs = [{'name': s2tw.convert(gt[b['achiName']]),
             'groups': [{'name': s2tw.convert(gt[g['achiName']]), 'items': by_group[g['id']]}
                        for g in sorted(small, key=lambda g: g['id']) if g['achiGroupId'] == b['id'] and g['id'] in by_group]}
            for b in big]
    awards = []
    for r in sorted(award['rows'], key=lambda r: r['achiPoint']):
        items = []
        for part in filter(None, r['reward'].split('|')):
            kind, id_, n = part.split('#')
            if kind == '10':
                items.append({'name': name_currency(id_, None), 'count': int(n)})
            elif kind == '3':
                items.append({'name': item_name(id_), 'count': int(n)})
            else:
                sys.exit(f'achievement_award {r["id"]}: reward {part}')
        awards.append({'points': r['achiPoint'], 'reward': items})
    return {'tabs': tabs, 'awards': awards}


def build_home_level():
    """家園等級 (home_level: 家园等级, 升级需要经验值, 等级奖励 level_reward, 打工齐波上限, 牧场放养齐波上限, 餐桌食物上限).
    Level 1 has no reward, so a row's reward is read as the reward for reaching that level, and its experience as
    what the next level needs, as in player_level. 野外派遣齐波上限 is 0 at every level and is left out; so are
    家园扩建任务 (one row, level 30, task 家园扩建·一, whose effect the table does not give), the display columns and
    显示作物解锁星级 (仅用于前端显示)."""
    rows = sorted(table('home_level')['rows'], key=lambda r: r['id'])
    if [r['id'] for r in rows] != list(range(1, len(rows) + 1)) or rows[0]['level_reward']:
        sys.exit('home_level: levels are not 1..n, or level 1 has a reward')
    if any(r['dispatch_worker_max'] for r in rows):
        sys.exit('home_level: 野外派遣齐波上限 is no longer 0')
    out = []
    for r in rows:
        items = []
        for part in filter(None, r['level_reward'].split('|')):
            kind, id_, n = part.split('#')
            if kind == '10':
                items.append({'name': name_currency(id_, None), 'count': int(n)})
            elif kind == '3':
                items.append({'name': item_name(id_), 'count': int(n)})
            else:
                sys.exit(f'home level {r["id"]}: reward {part}')
        out.append({'lv': r['id'], 'exp': r['exp'], 'worker': r['worker_max'], 'pasture': r['pasture_woker_max'],
                    'food': r['table_food_max'], 'reward': items})
    return out


def build_world_difficulty():
    """世界難度 (world_difficulty: 难度名, 包装名词, 包装标题; world_difficulty_city per map: 难度名称,
    难度对应的怪物强度区间, 解锁所需星识条件, 新增奇波, 奇波潜能最高外显). The maps are named by world_area's area <scene>000 (type 0)
    of the scene (100 新芽山谷, 101 弗利斯城邦). A city condition is one task condition (2007 a
    whole task, 12045 a step of it). world_difficulty's 难度简述 gives other level ranges than the city rows and is
    kept to show the difference. Left out: its taskId (not in task.json) and lock columns (0 everywhere), 因子库, and
    world_difficulty_obj_level (monster levels per area group, whose groups the page cannot tie to a player's state)."""
    import re
    wd = table('world_difficulty')
    wt = wd['texts']['zh-CN']
    levels = []
    for r in sorted(wd['rows'], key=lambda r: r['id']):
        if any(r[k] for k in ('lockstargift', 'lockskill', 'lockSoulEssence', 'lockpet')):
            sys.exit(f'world_difficulty {r["id"]}: a lock column is set')
        note = re.fullmatch(r'lv\.(\d+)-lv\.(\d+)', wt[str(r['note'])])
        if not note:
            sys.exit(f'world_difficulty {r["id"]}: 难度简述 {wt[str(r["note"])]}')
        levels.append({'lv': r['id'], 'name': s2tw.convert(wt[str(r['name'])]), 'title': s2tw.convert(wt[str(r['modifierName'])]),
                       'state': s2tw.convert(''.join(wt[x] for x in r['modifierTitle'].split('|'))),
                       'note': [int(note.group(1)), int(note.group(2))]})
    wa = table('world_area')
    maps = {r['sceneId']: s2tw.convert(wa['texts']['zh-CN'][str(r['name'])]) for r in wa['rows']
            if r['id'] == r['sceneId'] * 1000 and r['type'] == 0}
    task = table('task')
    tt = task['texts']['zh-CN']
    tasks = {r['id']: r for r in task['rows']}
    tname = lambda i: s2tw.convert(tt[str(tasks[i]['name'])])
    wc = table('world_difficulty_city')
    ct = wc['texts']['zh-CN']
    by_title = {x['title']: x for x in levels}
    city = []
    for r in sorted(wc['rows'], key=lambda r: (r['mapid'], r['difficultLv'])):
        if r['mapid'] not in maps:
            sys.exit(f'world_difficulty_city {r["id"]}: map {r["mapid"]} has no name')
        title = s2tw.convert(ct[str(r['name'])])
        if by_title.get(title, {}).get('lv') != r['difficultLv']:
            sys.exit(f'world_difficulty_city {r["id"]}: {title} is not level {r["difficultLv"]}')
        m = re.fullmatch(r'Lv\.(\d+) - Lv\.(\d+)', ct[str(r['desc'])])
        if not m:
            sys.exit(f'world_difficulty_city {r["id"]}: range {ct[str(r["desc"])]}')
        f = r['condition'].split('#')
        if f[0] == '2007' and len(f) == 2:
            cond = {'task': tname(int(f[1])), 'whole': True}
        elif f[0] == '12045' and len(f) == 3:
            cond = {'task': tname(int(f[1])), 'whole': False}
        else:
            sys.exit(f'world_difficulty_city {r["id"]}: condition {r["condition"]}')
        top = re.search(r'tex_icon_petscore_([A-Z]+)\.png$', r['petAbilityTop'])
        city.append({'map': maps[r['mapid']], 'lv': r['difficultLv'], 'low': int(m.group(1)), 'high': int(m.group(2)),
                     'cond': cond, 'kibo': [x for x in r['addPet'].split('|') if x], 'pet_top': top.group(1)})
    # Each trial task's own condition: the first names a level; the others the previous trial and a level, joined
    # by '|' (its meaning is not given), so the page lists what the condition names and says no more.
    trials = []
    for c in city:
        name = c['cond']['task']
        if not name.startswith('群星的試煉') or any(t['task'] == name for t in trials):
            continue
        r = next(r for r in task['rows'] if tname(r['id']) == name)
        parts = r['unlockcondition'].split('|')
        lv = [int(x.split('#')[1]) for x in parts if x.startswith('2004#')]
        prev = [tname(int(x.split('#')[1])) for x in parts if x.startswith('2007#')]
        if len(lv) != 1 or len(parts) != 1 + len(prev) or len(prev) > 1:
            sys.exit(f'{name}: condition {r["unlockcondition"]}')
        trials.append({'task': name, 'level': lv[0], 'prev': prev[0] if prev else None})
    return {'levels': levels, 'city': city, 'trials': trials}


_ITEMS = {}


def item_name(id_):
    """An item's name: the Taiwan client's (星原檔案室, status official), else common_item's mainland name by s2tw."""
    if not _ITEMS:
        ci = table('common_item')
        _ITEMS['tw'] = load(TW / 'catalogs' / 'items.json')['items']
        _ITEMS['cn'] = {str(r['id']): ci['texts']['zh-CN'].get(str(r['name'])) for r in ci['rows']}
    t = (_ITEMS['tw'].get(id_) or {}).get('title') or {}
    if t.get('status') == 'official':
        return t['value']
    if not _ITEMS['cn'].get(id_):
        sys.exit(f'common item {id_}: no name')
    return s2tw.convert(_ITEMS['cn'][id_])


def name_currency(id_, cn_name):
    """A currency's name (particles, 尤尼): the mainland name by s2tw (the Taiwan tables carry no currency)."""
    cur = {str(r['id']): r for r in table('currency')['rows']}
    t = table('currency')['texts']['zh-CN']
    if id_ not in cur:
        sys.exit(f'currency {id_}: not in the table')
    return s2tw.convert(t[cur[id_]['name']])


if __name__ == '__main__':
    main()

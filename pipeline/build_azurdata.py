"""Write records/azurdata.json: facts that 星原檔案室 lacks, from AzurPromiliaData's tables (cache/azurdata/,
pipeline/fetch_azurdata.py) at the commit pinned there: the mainland Android client 1.0.1 (resources 3292500).

Usage (in the site folder), after fetch_azurdata.py and build_launch.py:
  uv run -q --with opencc-python-reimplemented python3 -I pipeline/build_azurdata.py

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
"""
import json
import subprocess
import sys
from collections import Counter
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


def main():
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
        'eggs': eggs, 'special_forms': special, 'kibo': kibo_more,
    }
    (RECORDS / 'azurdata.json').write_text(json.dumps(out, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    print('azurdata', commit[:10], version['resource_versions']['default_package'], '| smelt', len(smelt),
          '| refund levels checked', checked, '| stove', len(stove), '| sell limit', out['home_sell_limit'],
          '| egg pools', len(eggs['pools']), '| affix groups', len(eggs['affix_groups']), '| alt checked', eggs['affix_alt_checked'],
          '| special forms', len(special), '| hatched by eggs', len(eggs['hatched_by']),
          '| codex places', sum(1 for k in kibo_more.values() if k['place']))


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


def name_currency(id_, cn_name):
    """A currency's name (particles, 尤尼): the mainland name by s2tw (the Taiwan tables carry no currency)."""
    cur = {str(r['id']): r for r in table('currency')['rows']}
    t = table('currency')['texts']['zh-CN']
    if id_ not in cur:
        sys.exit(f'currency {id_}: not in the table')
    return s2tw.convert(t[cur[id_]['name']])


if __name__ == '__main__':
    main()

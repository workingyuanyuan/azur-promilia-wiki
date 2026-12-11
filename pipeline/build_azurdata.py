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

    game = {r['title']: r['value'] for r in table('game')['rows']}
    out = {
        '_about': 'Written by pipeline/build_azurdata.py from cache/azurdata/ (AzurPromiliaData); do not edit by hand.',
        'source': {'repo': 'https://github.com/X-Zero-L/AzurPromiliaData', 'commit': commit,
                   'client': version['client_version'], 'package': version['resource_versions']['default_package']},
        'gear_smelt': smelt, 'gear_refund_levels_checked': checked,
        'element_stove': stove,
        'home_sell_limit': int(game['HOME_EXCHANGE_SELL_LIMIT']),
    }
    (RECORDS / 'azurdata.json').write_text(json.dumps(out, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    print('azurdata', commit[:10], version['resource_versions']['default_package'], '| smelt', len(smelt),
          '| refund levels checked', checked, '| stove', len(stove), '| sell limit', out['home_sell_limit'])


def name_currency(id_, cn_name):
    """A currency's name (particles, 尤尼): the mainland name by s2tw (the Taiwan tables carry no currency)."""
    cur = {str(r['id']): r for r in table('currency')['rows']}
    t = table('currency')['texts']['zh-CN']
    if id_ not in cur:
        sys.exit(f'currency {id_}: not in the table')
    return s2tw.convert(t[cur[id_]['name']])


if __name__ == '__main__':
    main()

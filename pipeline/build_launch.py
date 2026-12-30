"""Write records/launch.json: the launch-build (公測 1.0) game data and game text that the pages
take in place of the third test's, from cache/promilia/ (pipeline/fetch_promilia.py).

Usage (in the site folder), after build_records.py and gametext.py:
  uv run -q --with opencc-python-reimplemented --with pypinyin python3 -I pipeline/build_launch.py

Source (owner decision, 2026-12-08): 星原檔案室 (promilia.wiki), which extracted the mainland PC
client 1.0.0.30 (resources 3217420) and the Taiwan client's language tables (obt-tw 3221745).
Values come from the mainland client. Game text is the game's own expression, shown as given:
the Taiwan client's text where promilia marks it `official`, else the mainland text converted by
OpenCC s2tw and nothing else (`status: converted`); the mainland text is kept beside it for
/zh-cn/ (scripts/to-zh-cn.py shows it there in place of a conversion of the Taiwan text).

Only these fields are read, and the script stops when one of them is not what it expects:
  characters  skills[].levels[].description / cooldownSeconds / energyCost (promilia's
              skillBreakNotice dates the skill text to 3217420), attributes (稀有度, 职业,
              英文名, 主属性, 副属性, 阵营, 角色势力, 种族), the weapon tag of the catalog,
              heroProfile.grades (定弦), recommendations.fixedPet (the character's own Kibo,
              where the catalog shows it). The class is the Taiwan text of the subtitle where it
              is official.
  靈子        attributes (稀有度, 职业, 属性), numeric.attributes (values at levels 1 and 100),
              skills[0].levels (one star, full stars); promilia marks only their pictures 三测.
  奇波        attributes (图鉴编号, 元素, 种族, 阶段, 标签, 身高, 体型, 家园工种 checked against
              petEcology.labor, 掉落素材 checked against petEcology.ranch), petEcology.labor (score
              range), talentPools (home talents, mainland text: the Taiwan text has none),
              ranch (pasture products), petSkills.battle (level 1 of its one variant 当前原生配置;
              特技 = 固定技能, 技能, 合击 = 合擊技能), petTraits, petAcquisition.evolution (the line,
              levels and items; `exclusive` marks a character's own Kibo), petAcquisition.sources
              of a character's own Kibo (how it is received), the catalog's
              特殊 facet. Not read: the top-level `skills` (the third test's skills), petSkills.duel
              (the 奇波對決 card game), `relations` (dated 2302423, the third test). Joined to
              records/kibo.json by id: its slug is kept; a Kibo only in the launch data gets the slug
              rule of build_records.py (English name of records/kibo_en.json, else pinyin).
  家園        the home catalog's gathering facilities (采集建筑, collection-*): their one plan's
              products (dropType 1 = occasional); the facilities (家园设施): each totem's
              effect and levels, the element storage's amount from its text; the shop entry of
              家园扩建许可 (店铺, 标价, 解锁条件, materials, rewards).
Unnamed entries (`被动技能N`) are internal copies of the talent and are left out.
The Taiwan text and the mainland text of one string must carry the same numbers; a string where
they differ stops the script, because the two languages of a page must state the same facts.
"""
import hashlib
import json
import re
import sys
from pathlib import Path

from opencc import OpenCC

# The slug rule of the records (pipeline/build_records.py) and the fingerprints
# (pipeline/launch_signature.py); `-I` leaves this folder off sys.path.
sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_records
from launch_signature import launch_signature

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / 'cache' / 'promilia'
TW = CACHE / 'i18n' / 'zh-Hant'
RECORDS = ROOT / 'records'
s2tw = OpenCC('s2tw')
NUM = re.compile(r'\d+(?:\.\d+)?%?')
SLOT = {'普攻': 1, '星鸣技': 2, '星决技': 3, '星携技': 4, '天赋技': 5}
KIND_TW = {'普攻': '普攻', '星鸣技': '星鳴技', '星决技': '星決技', '星携技': '星攜技', '天赋技': '天賦技'}
READ = '2026-12-08'


def load(path):
    return json.loads(path.read_text(encoding='utf-8'))


def text_pair(cn, tw_field, where):
    """(Traditional text, mainland text, status) of one string."""
    if tw_field and tw_field.get('status') == 'official':
        tw = tw_field['value']
        if NUM.findall(tw) != NUM.findall(cn):
            sys.exit(f'{where}: the Taiwan and mainland text give different numbers')
        return tw, cn, 'official'
    return s2tw.convert(cn), cn, 'converted'


def level12(l1, l12):
    """The values that change from level 1 to level 12, grouped under the 【section】 of the text
    they stand in: '普攻 771%；重擊 126%、357%'. Empty when the text has one level."""
    if l1 == l12:
        return ''
    a, b = NUM.findall(l1), NUM.findall(l12)
    if len(a) != len(b):
        sys.exit(f'level 1 and level 12 text differ in shape: {l1[:40]}')
    groups, label = [], None
    pos = 0
    for m, new in zip(NUM.finditer(l1), b):
        tags = re.findall(r'【([^】]+)】', l1[pos:m.start()])
        if tags:
            label = tags[-1]
        pos = m.end()
        if m.group() == new:
            continue
        if groups and groups[-1][0] == label:
            groups[-1][1].append(new)
        else:
            groups.append([label, [new]])
    return '；'.join((f'{s2tw.convert(lab)} ' if lab else '') + '、'.join(v) for lab, v in groups)


def characters():
    cat = {x['id']: x for x in load(CACHE / 'catalogs' / 'hero.json')['items']}
    tw_cat = load(TW / 'catalogs' / 'hero.json')['items']
    out = {}
    for c in load(RECORDS / 'characters.json'):
        if c['id'] not in cat:
            continue
        d = load(CACHE / 'details' / 'hero' / f"{c['id']}.json")
        t = load(TW / 'details' / 'hero' / f"{c['id']}.json")
        if '3217420' not in d.get('skillBreakNotice', ''):
            sys.exit(f"{c['slug']}: promilia no longer dates the skill text to 3217420")
        attr = {a['label']: a['value'] for a in d['attributes']}
        facets = cat[c['id']]['facets']
        other = set(sum((facets.get(k, []) for k in ('稀有度', '职业', '元素', '种族')), []))
        weapon = [x for x in cat[c['id']]['tags'] if x not in other and '、' not in x]
        if len(weapon) != 1:
            sys.exit(f"{c['slug']}: weapon tag not found in {cat[c['id']]['tags']}")
        main, second = attr['主属性'], attr.get('副属性')
        element = s2tw.convert(main + ('、' + second if second and second != '无' else ''))
        camp_tw = tw_cat.get(c['id'], {}).get('faction', {})
        camp = camp_tw['value'] if camp_tw.get('status') == 'official' else s2tw.convert(attr['阵营'])
        power = s2tw.convert(attr['角色势力'])
        if attr['稀有度'] not in ('4星', '5星') or not re.fullmatch(r'[A-Z][A-Z ]*', attr['英文名']):
            sys.exit(f"{c['slug']}: 稀有度 {attr['稀有度']} 英文名 {attr['英文名']}")
        sub = tw_cat.get(c['id'], {}).get('subtitle', {})
        cls = sub['value'].split(' · ')[0] if sub.get('status') == 'official' else s2tw.convert(attr['职业'])
        if NUM.findall(cls) or s2tw.convert(cls) != s2tw.convert(attr['职业']):
            sys.exit(f"{c['slug']}: class {cls} and {attr['职业']} disagree")
        skills = []
        for s in d['skills']:
            if s['title'].startswith('被动技能'):
                continue
            n = SLOT[s['kind']]
            ts = t['skills'].get(s['id'], {})
            name, name_cn, name_st = text_pair(s['title'], ts.get('title'), f"{c['slug']} skill {n} name")
            l1 = s['levels'][0]
            text, text_cn, st = text_pair(l1['description'], ts.get('levels', {}).get('1', {}).get('description'), f"{c['slug']} skill {n}")
            skills.append({'n': n, 'id': s['id'], 'kind': KIND_TW[s['kind']], 'name': name, 'name_cn': name_cn,
                           'text': text, 'text_cn': text_cn, 'status': st if name_st == st else 'converted',
                           'level12': level12(l1['description'], s['levels'][-1]['description']) if len(s['levels']) > 1 else '',
                           'cooldown': l1.get('cooldownSeconds') or 0, 'energy': l1.get('energyCost') or 0})
        if sorted(x['n'] for x in skills) != [1, 2, 3, 4, 5]:
            sys.exit(f"{c['slug']}: skills {[x['n'] for x in skills]}")
        grades = []
        for g in d['heroProfile']['grades']:
            tg = t.get('grades', {}).get(g['id'], {})
            name, name_cn, _ = text_pair(g['title'], tg.get('title'), f"{c['slug']} 定弦 {g['grade']} name")
            text, text_cn, st = text_pair(g['description'], tg.get('description'), f"{c['slug']} 定弦 {g['grade']}")
            grades.append({'grade': g['grade'], 'name': name, 'name_cn': name_cn, 'text': text, 'text_cn': text_cn, 'status': st})
        # The character's own Kibo (專屬奇波); one the catalog does not show has no page and is left out.
        fp = (d.get('recommendations') or {}).get('fixedPet')
        own = fp['id'] if fp and fp.get('catalogVisible') else None
        out[c['slug']] = {'id': c['id'], 'kibo': own, 'rarity': attr['稀有度'], 'class': cls, 'name_en': attr['英文名'],
                          'element': element, 'weapon': s2tw.convert(weapon[0]),
                          'faction': camp if power in (camp, s2tw.convert(attr['阵营'])) else f'{power}-{camp}',
                          'race': s2tw.convert(attr['种族']), 'skills': sorted(skills, key=lambda x: x['n']), 'grades': grades}
    return out


RARITY = {'5星': 'SSR', '4星': 'SR', '3星': 'R'}


def fmt(v, ratio):
    return f'{v / 100:g}%' if ratio else str(v)


def lingzi():
    """靈子, in the catalog's order. The Taiwan client gives their names, not their skill text,
    so the skill text is the mainland text converted (status converted)."""
    tw = load(TW / 'details' / 'soulessence.json')['items']
    out = {}
    for it in load(CACHE / 'catalogs' / 'soulessence.json')['items']:
        d = load(CACHE / 'details' / 'soulessence' / f"{it['id']}.json")
        attr = {a['label']: a['value'] for a in d['attributes']}
        stats = {a['name']: a for a in d['numeric']['attributes']}
        sub = [a for n, a in stats.items() if n not in ('攻击', '防御', '生命')]
        if len(sub) != 1 or len(d['skills']) != 1 or attr['属性'] != sub[0]['name']:
            sys.exit(f"靈子 {it['id']}: unexpected attributes")
        sk = d['skills'][0]
        if len(sk['levels']) != d['numeric']['maxStar'] + 1:
            sys.exit(f"靈子 {it['id']}: {len(sk['levels'])} skill levels for {d['numeric']['maxStar']} stars")
        name, name_cn, _ = text_pair(d['title'], tw.get(it['id'], {}).get('fields', {}).get('title'), f"靈子 {it['id']} name")
        one, one_cn, _ = text_pair(sk['levels'][0]['description'], None, '')
        full, full_cn, _ = text_pair(sk['levels'][-1]['description'], None, '')
        out[it['id']] = {
            'name': name, 'name_cn': name_cn, 'rarity': RARITY[attr['稀有度']], 'class': s2tw.convert(attr['职业']),
            'stat': s2tw.convert(sub[0]['name']), 'stat_1': fmt(sub[0]['values'][0], sub[0]['isRatio']),
            'stat_100': fmt(sub[0]['values'][-1], sub[0]['isRatio']),
            'hp_100': stats['生命']['values'][-1], 'atk_100': stats['攻击']['values'][-1], 'def_100': stats['防御']['values'][-1],
            # A 靈子's skill bears its name; the Taiwan spelling of the name stands for both.
            'skill': name if sk['title'] == d['title'] else s2tw.convert(sk['title']), 'skill_cn': sk['title'],
            'one': one, 'one_cn': one_cn, 'full': full, 'full_cn': full_cn, 'status': 'converted'}
    return out


KIBO_KIND = {'特技': '固定技能', '技能': '技能', '合击': '合擊技能'}
KIBO_ATTRS = {'元素', '种族', '阶段', '标签', '身高', '体型', '家园工种', '掉落素材', '异色', '图鉴编号'}


# Only this catalog has been checked for a stage-only refresh (#34). A later catalog may
# change other facts too: don't acknowledge its fingerprint without a fresh comparison.
PREVIOUS_PET_CATALOG = '9449532b3244c98f0cf8f1a6808ed90266e129e64b05e17a4522f1f335c31f8c'
PET_CATALOG = '57224e61d285ef36a52c4de6ad79474e0da37f39c795d500eb2dad5c79fad199'


def kibo_stages(out, catalog, signature):
    """Refresh existing Kibo by id while the character hotfix still blocks a full build."""
    old = out['signature']
    if any(old[key] != signature[key] for key in ('cn_package', 'tw_package')):
        sys.exit('Kibo stages: package changed, run a full build')
    if old['cn/catalog_pet'] not in (PREVIOUS_PET_CATALOG, PET_CATALOG):
        sys.exit('Kibo stages: unexpected starting catalog')
    if signature['cn/catalog_pet'] != PET_CATALOG or hashlib.sha256(catalog).hexdigest() != PET_CATALOG:
        sys.exit('Kibo stages: expected the reviewed pet catalog and matching manifest')
    items = json.loads(catalog)['items']
    by_id = {c['id']: c for c in items}
    ids = {k['id'] for k in out['kibo'].values()}
    # 薄金鬼 is still awaiting Taiwan text (upstream/held.json).
    if len(items) != len(by_id) or len(ids) != len(out['kibo']) or set(by_id) - {'500639'} != ids:
        sys.exit('Kibo stages: unexpected or duplicate ids')
    for k in out['kibo'].values():
        c = by_id[k['id']]
        if c['title'] != k['name_cn'].removesuffix('（特殊）') or c['facets']['特殊'] != ['是' if k['special'] else '否']:
            sys.exit(f"Kibo {k['id']}: catalog name or story copy changed")
        [stage] = c['facets']['阶段']
        value = s2tw.convert(stage)
        if value != k['stage'] and (k['stage'], value) != ('超限體', '完全體'):
            sys.exit(f"Kibo {k['id']}: unexpected stage change to {value}")
        k['stage'] = value
    old['cn/catalog_pet'] = PET_CATALOG


def kibo():
    """奇波, keyed by the site's slug, in the site's order (element, then slug). A Kibo of
    records/kibo.json keeps its slug; the story copy whose name another Kibo bears keeps the site's
    （特殊） (AGENTS.md, Names), and only where the catalog marks it 特殊."""
    cat = load(CACHE / 'catalogs' / 'pet.json')['items']
    tw = load(TW / 'details' / 'pet.json')['items']
    old = {k['id']: k for k in load(RECORDS / 'kibo.json')}
    en = {k: v for k, v in load(RECORDS / 'kibo_en.json').items() if not k.startswith('_')}
    # Item names (drops): mainland name -> Taiwan name, through the item ids.
    tw_items = load(TW / 'catalogs' / 'items.json')['items']
    item_tw = {}
    for it in load(CACHE / 'catalogs' / 'items.json')['items']:
        f = tw_items.get(it['id'], {}).get('title')
        name = f['value'] if f and f.get('status') == 'official' else s2tw.convert(it['title'])
        item_tw.setdefault(it['title'], set()).add(name)

    def item_name(cn, where):
        names = item_tw.get(cn)
        if not names:
            sys.exit(f'{where}: item {cn} not in the item catalog')
        if len(names) > 1:
            sys.exit(f'{where}: item {cn} has Taiwan names {sorted(names)}')
        return next(iter(names))

    # Saddles (item category 奇波鞍具): a saddle's id is the id of the Kibo it is for, and its
    # text names that Kibo. Materials come from its recipe; a saddle with none has no materials.
    saddle = {}
    for it in load(CACHE / 'catalogs' / 'items.json')['items']:
        if it['category'] != '奇波鞍具':
            continue
        sd = load(CACHE / 'details' / 'items' / f"{it['id']}.json")
        where = f"saddle {it['id']} {it['title']}"
        recipes = {json.dumps([(x['name'], x['quantity']) for x in r['required']], ensure_ascii=False)
                   for r in sd.get('productRecipes', [])}
        if len(recipes) > 1 or any(r['choices'] or r['quantity'] != 1 for r in sd.get('productRecipes', [])):
            sys.exit(f'{where}: recipes {sorted(recipes)}')
        mats = json.loads(next(iter(recipes))) if recipes else []
        rarity = {x['label']: x['value'] for x in sd['attributes']}.get('稀有度')
        if rarity != it['subtitle']:
            sys.exit(f'{where}: rarity {rarity} and {it["subtitle"]}')
        saddle[it['id']] = {'name': item_name(it['title'], where), 'name_cn': it['title'], 'rarity': rarity,
                            'materials': [{'name': item_name(n, where), 'name_cn': n, 'count': q} for n, q in mats]}

    rows = []
    for c in cat:
        i = c['id']
        d = load(CACHE / 'details' / 'pet' / f'{i}.json')
        t = tw.get(i)
        if not t:
            sys.exit(f'Kibo {i}: no Taiwan text')
        where = f"Kibo {i} {d['title']}"
        labels = [a['label'] for a in d['attributes']]
        if len(set(labels)) != len(labels) or not KIBO_ATTRS >= set(labels) or not set(labels) >= KIBO_ATTRS - {'异色'}:
            sys.exit(f'{where}: attributes {labels}')
        a = {x['label']: x['value'] for x in d['attributes']}
        work = [w for w in a['家园工种'].split('、') if w]
        labor = [x['name'] for x in d['petEcology']['labor']]
        if sorted(work) != sorted(labor):
            sys.exit(f'{where}: 家园工种 {work} and petEcology.labor {labor} disagree')
        name, name_cn, _ = text_pair(d['title'], t['fields'].get('title'), f'{where} name')
        if name_cn != c['title']:
            sys.exit(f'{where}: catalog name {c["title"]}')
        race_tw = t['fields'].get('race', {})
        race = race_tw['value'] if race_tw.get('status') == 'official' else s2tw.convert(a['种族'])
        special = c['facets'].get('特殊')
        if special not in (['是'], ['否']):
            sys.exit(f'{where}: 特殊 {special}')
        skills = []
        for s in d['petSkills']['battle']:
            if s['category'] not in KIBO_KIND or len(s['variants']) != 1 or s['variants'][0]['label'] != '当前原生配置':
                sys.exit(f"{where}: skill {s['id']} {s['category']} {[v['label'] for v in s['variants']]}")
            v = s['variants'][0]
            l1 = v['levels'][0]
            if l1['level'] != 1 or l1.get('missingValue'):
                sys.exit(f"{where}: skill {s['id']} level 1 missing")
            ts = t['skills'].get(s['id'], {})
            sname, sname_cn, name_st = text_pair(s['title'], ts.get('title'), f"{where} skill {s['id']} name")
            tl = ts.get('variants', {}).get(v['sourceRange'], {}).get('levels', {}).get('1', {}).get('description')
            text, text_cn, st = text_pair(l1['description'], tl, f"{where} skill {s['id']}")
            skills.append({'id': s['id'], 'kind': KIBO_KIND[s['category']], 'name': sname, 'name_cn': sname_cn,
                           'text': text, 'text_cn': text_cn, 'status': st if name_st == st else 'converted'})
        kinds = [x['kind'] for x in skills]
        if kinds not in (['固定技能', '技能', '合擊技能'], ['固定技能', '技能', '技能', '合擊技能']):
            sys.exit(f'{where}: skills {kinds}')
        traits = []
        for p in d['petTraits']:
            tt = t.get('traits', {}).get(p['id'], {})
            pname, pname_cn, name_st = text_pair(p['title'], tt.get('title'), f"{where} trait {p['id']} name")
            text, text_cn, st = text_pair(p['body'], tt.get('body'), f"{where} trait {p['id']}")
            traits.append({'id': p['id'], 'name': pname, 'name_cn': pname_cn, 'text': text, 'text_cn': text_cn,
                           'status': st if name_st == st else 'converted'})
        if not traits:
            sys.exit(f'{where}: no traits')
        evo = d['petAcquisition']['evolution']
        # A character's own Kibo (evolution.exclusive) and how it is received, from the source of
        # kind 角色牵绊奖励 (the character's bond level: unlockCondition 13000#<character>#<level>)
        # or 角色剧情获得 (a main-story quest: unlockCondition 12045#<quest>#<node>).
        own = [s for s in d['petAcquisition']['sources'] if s['kind'] in ('角色牵绊奖励', '角色剧情获得')]
        exclusive = None
        if evo.get('exclusive') or own:
            if not evo.get('exclusive') or len(own) != 1 or len(evo['nodes']) != 1:
                sys.exit(f"{where}: exclusive {evo.get('exclusive')} with sources {[s['kind'] for s in own]}")
            s = own[0]
            hero = s['href'].removeprefix('/hero/')
            ev = [e for e in s['evidence'] if e.startswith('char_kibo:')]
            if f'hero:{hero}.kiboId={i}' not in s['evidence'] or len(ev) != 1:
                sys.exit(f"{where}: evidence {s['evidence']}")
            if s['kind'] == '角色牵绊奖励':
                m = re.fullmatch(rf'char_kibo:{hero}\.getType=1 / unlockCondition=13000#{hero}#(\d+)', ev[0])
                if not m or s['description'] != f'牵绊等级{m.group(1)}级领取':
                    sys.exit(f"{where}: bond reward {ev[0]} {s['description']}")
                exclusive = {'hero': hero, 'bond_level': int(m.group(1))}
            else:
                if not re.fullmatch(rf'char_kibo:{hero}\.getType=2 / unlockCondition=12045#\d+#\d+', ev[0]) or s['description'] != '主线任务获得':
                    sys.exit(f"{where}: story reward {ev[0]} {s['description']}")
                exclusive = {'hero': hero, 'main_story': True}
        ids = [n['id'] for n in evo['nodes']]
        if i not in ids or len(evo['steps']) != len(ids) - 1:
            sys.exit(f'{where}: evolution {ids} with {len(evo["steps"])} steps')
        up = [s for s in evo['steps'] if s['to'] == i]
        down = [s for s in evo['steps'] if s['from'] == i]
        if len(up) > 1 or len(down) > 1:
            sys.exit(f'{where}: branching evolution')
        drops = [item_name(x, where) for x in a['掉落素材'].split('、') if x]
        # Home: the score range of each work (petEcology.labor, in the order of 家园工种), the
        # talents an individual can carry (talentPools, three levels each, mainland text: the
        # Taiwan text has none) and what it yields on the pasture (ranch, the items of 掉落素材).
        eco = d['petEcology']
        lab = {x['id']: x for x in eco['labor']}
        labor = [{'work': s2tw.convert(x['name']), 'min': x['min'], 'max': x['max']} for x in eco['labor']]
        talents = []
        for tp in eco['talentPools']:
            lv = tp['levels']
            if tp['laborTypeId'] not in lab or [x['level'] for x in lv] != [1, 2, 3] or any(x['name'] != tp['name'] for x in lv):
                sys.exit(f"{where}: talent {tp['groupId']} {tp['name']}")
            talents.append({'work': s2tw.convert(lab[tp['laborTypeId']]['name']), 'name': s2tw.convert(tp['name']),
                            'name_cn': tp['name'], 'levels': [s2tw.convert(x['description']) for x in lv],
                            'levels_cn': [x['description'] for x in lv], 'status': 'converted'})
        ranch = []
        for x in eco['ranch']:
            if x['probabilityPercent'] != 100 or x['min'] != x['max'] or x['intervalSeconds'] % 60:
                sys.exit(f"{where}: ranch {x['name']} {x['probabilityPercent']}% {x['min']}-{x['max']} {x['intervalSeconds']} s")
            ranch.append({'name': item_name(x['name'], where), 'name_cn': x['name'], 'count': x['min'],
                          'minutes': x['intervalSeconds'] // 60})
        if sorted(x['name_cn'] for x in ranch) != sorted(x for x in a['掉落素材'].split('、') if x):
            sys.exit(f"{where}: ranch {[x['name_cn'] for x in ranch]} and 掉落素材 {a['掉落素材']}")

        def step(st):
            items = []
            for x in st['materials']:
                if x['kind'] != '3' or x['href'] != f"/items/{x['id']}":
                    sys.exit(f"{where}: evolution item {x}")
                items.append({'name': item_name(x['name'], where), 'name_cn': x['name'], 'count': x['quantity']})
            return {'level': st['requiredLevel'], 'items': items}
        # The whole line, first to last: the steps run from one node to the next.
        chain = [n['id'] for n in evo['nodes']]
        if sorted((x['from'], x['to']) for x in evo['steps']) != sorted(zip(chain, chain[1:])):
            sys.exit(f'{where}: evolution steps out of the order of its nodes')
        # 异色: the attribute is there only for a Kibo with a colour variant ('1' or '1,2,3').
        if a.get('异色', '1') not in ('1', '1,2,3'):
            sys.exit(f"{where}: 异色 {a['异色']}")
        m = d['petEcology'].get('mount')
        if m and not re.fullmatch(r'(支持(陆行|飞行|游泳)(/(陆行|飞行|游泳))*|滑翔伞)', m['movement']):
            sys.exit(f"{where}: movement {m['movement']}")
        if i in saddle and not m:
            sys.exit(f'{where}: a saddle and no riding data')
        mount = m and {'movement': [s2tw.convert(x) for x in m['movement'].removeprefix('支持').split('/')],
                       'saddle': saddle.pop(i, None)}
        o = old.get(i)
        if o:
            slug = o['slug']
        else:
            slug = (build_records.slug_latin(en[name_cn]) if name_cn in en else build_records.slug_latin(build_records.slug_pinyin(name_cn)))
        if not re.fullmatch(r'NO\.\d+[AB]?', a['图鉴编号']):
            sys.exit(f"{where}: 图鉴编号 {a['图鉴编号']}")
        rows.append({'slug': slug, 'id': i, 'no': a['图鉴编号'], 'name': name, 'name_cn': name_cn, 'special': special == ['是'],
                     'element': '、'.join(s2tw.convert(e) for e in a['元素'].split('、')), 'race': race,
                     'stage': s2tw.convert(a['阶段']), 'tag': s2tw.convert(a['标签']), 'height': a['身高'],
                     'size': s2tw.convert(a['体型']), 'work': [s2tw.convert(w) for w in work], 'drops': drops,
                     'drops_cn': [x for x in a['掉落素材'].split('、') if x],
                     'shiny': '异色' in a, 'mount': mount, 'exclusive': exclusive,
                     'skills': skills, 'traits': traits,
                     'labor': labor, 'talents': talents, 'ranch': ranch,
                     'chain': chain if len(chain) > 1 else [],
                     'evolves_from': {'id': up[0]['from'], **step(up[0])} if up else None,
                     'evolves_to': {'id': down[0]['to'], **step(down[0])} if down else None})
    # Two Kibo of one name: the story copy (特殊) keeps the site's （特殊）; anything else stops.
    by_name = {}
    for r in rows:
        by_name.setdefault(r['name'], []).append(r)
    for name, group in by_name.items():
        if len(group) == 1:
            continue
        copies = [r for r in group if r['special']]
        if len(group) != 2 or len(copies) != 1:
            sys.exit(f'Kibo name {name} is borne by {[r["id"] for r in group]}: no rule tells them apart')
        copies[0]['name'] += '（特殊）'
        copies[0]['name_cn'] += '（特殊）'
        if not copies[0]['slug'].endswith('-special'):
            sys.exit(f'{name}: the story copy {copies[0]["id"]} has slug {copies[0]["slug"]}')
    if saddle:
        sys.exit(f'saddles for no Kibo of the catalog: {sorted(saddle)}')
    slugs = [r['slug'] for r in rows]
    if len(set(slugs)) != len(slugs) or len({r['name'] for r in rows}) != len(rows):
        sys.exit('Kibo slugs or names are not unique')
    ids = {r['id'] for r in rows}
    for r in rows:
        for e in (r['evolves_from'], r['evolves_to']):
            if e and e['id'] not in ids:
                sys.exit(f"Kibo {r['id']}: evolution names {e['id']}, not in the catalog")
        if any(x not in ids for x in r['chain']) or (r['chain'] and r['id'] not in r['chain']):
            sys.exit(f"Kibo {r['id']}: evolution line {r['chain']}")
        if [x['work'] for x in r['labor']] != r['work']:
            sys.exit(f"Kibo {r['id']}: labor {[x['work'] for x in r['labor']]} and 家园工种 {r['work']}")
    order = {e: n for n, e in enumerate(build_records.ELEMENTS)}
    rows.sort(key=lambda r: (order.get(r['element'].split('、')[0], 99), r['slug']))
    return {r.pop('slug'): r for r in rows}



def home():
    """The home's gathering facilities (catalog home, category 采集建筑, ids collection-*), in the
    catalog's order, each with its one plan's products. A product of dropType 1 is the one promilia
    labels 周期稀有 (an occasional product). Names: the Taiwan client's item names through the item
    id; a product outside the item catalog (料理 such as 紅果) is the mainland name converted."""
    tw_items = load(TW / 'catalogs' / 'items.json')['items']
    cn_items = {it['id']: it['title'] for it in load(CACHE / 'catalogs' / 'items.json')['items']}
    out = []
    for it in load(CACHE / 'catalogs' / 'home.json')['items']:
        if it['category'] != '采集建筑' or not it['id'].startswith('collection-'):
            continue
        d = load(CACHE / 'details' / 'home' / f"{it['id']}.json")
        plans = d['collectionPlans']['plans']
        if len(plans) != 1:
            sys.exit(f"home {it['id']}: {len(plans)} plans")
        products = []
        for x in plans[0]['products']:
            if x['quantity'] != 1 or x['dropType'] not in (1, 2, 3):
                sys.exit(f"home {it['id']}: product {x['name']} {x['quantity']} {x['dropType']}")
            iid = x['href'].removeprefix('/items/') if x['href'].startswith('/items/') else None
            if iid and cn_items.get(iid) != x['name']:
                sys.exit(f"home {it['id']}: product {x['name']} is item {iid} {cn_items.get(iid)}")
            f = tw_items.get(iid, {}).get('title') if iid else None
            name = f['value'] if f and f.get('status') == 'official' else s2tw.convert(x['name'])
            products.append({'name': name, 'name_cn': x['name'], 'rare': x['dropType'] == 1})
        out.append({'id': it['id'], 'name': s2tw.convert(d['title']), 'name_cn': d['title'], 'products': products})
    return {'gathering': out, 'totems': totems(), 'element_storage': element_storage(), 'permit': permit()}


def home_details(category, title=None):
    for it in load(CACHE / 'catalogs' / 'home.json')['items']:
        if it['category'] == category and title in (None, it['title']):
            yield it, load(CACHE / 'details' / 'home' / f"{it['id']}.json")


def totems():
    """The totems (家园设施 with a `totem` table): the effect their text names (提供全队「…」), and
    per level the value and the 闪亮的硬币 to the next level. Names: the mainland name converted
    (the Taiwan text has no home table)."""
    out = []
    for it, d in home_details('家园设施'):
        t = d.get('totem')
        if not t:
            continue
        m = re.fullmatch(r'一座图腾柱，可以放置在家园中合适的区域，提供全队「([^」]+)」。', d['body'].split('\n')[0])
        if not m:
            sys.exit(f"home {it['id']}: totem text {d['body'][:60]}")
        effect = m.group(1)
        ratio = t['unit'] == '%'
        if effect != t['attribute'] and (effect, t['attribute']) != ('最大生命值提升', '生命'):
            sys.exit(f"home {it['id']}: totem effect {effect} against {t['attribute']}")
        if [lv['level'] for lv in t['levels']] != list(range(1, t['maxLevel'] + 1)) or t['currencyName'] != '闪亮的硬币':
            sys.exit(f"home {it['id']}: totem levels or currency")
        levels = []
        for lv in t['levels']:
            last = lv['level'] == t['maxLevel']
            if lv['isRatio'] != ratio or (lv['upgradeCost'] is None) != last or (
                    not last and lv['currency']['name'] != '闪亮的硬币'):
                sys.exit(f"home {it['id']}: totem level {lv['level']}")
            levels.append({'level': lv['level'], 'value': lv['value'], 'to_next': lv['upgradeCost']})
        if sum(lv['to_next'] or 0 for lv in levels) != t['totalUpgradeCost']:
            sys.exit(f"home {it['id']}: totem costs do not add up")
        out.append({'id': it['id'], 'name': s2tw.convert(d['title']), 'name_cn': d['title'],
                    'effect': s2tw.convert(effect), 'ratio': ratio, 'levels': levels})
    return out


def element_storage():
    """The facility of type 元素仓库: how much it raises the storage of each element particle, read
    from its text (增加1000各元素微粒存储上限)."""
    found = [(it, d) for it, d in home_details('家园设施') if d['facility']['typeName'] == '元素仓库']
    if len(found) != 1:
        sys.exit(f"home: {len(found)} facilities of type 元素仓库")
    it, d = found[0]
    m = re.search(r'可以增加(\d+)各元素微粒存储上限', d['body'])
    if not m:
        sys.exit(f"home {it['id']}: element storage text")
    return {'id': it['id'], 'name': s2tw.convert(d['title']), 'name_cn': d['title'], 'per_element': int(m.group(1))}


def permit():
    """The shop entry of 家园扩建许可: its shop, price and unlock condition (星识等级N级解锁)."""
    tw_items = load(TW / 'catalogs' / 'items.json')['items']
    found = list(home_details('家园商店', '家园扩建许可'))
    if len(found) != 1:
        sys.exit(f"home: {len(found)} shop entries of 家园扩建许可")
    it, d = found[0]
    a = {x['label']: x['value'] for x in d['attributes']}
    m = re.fullmatch(r'星识等级(\d+)级解锁', a.get('解锁条件', ''))
    mats, rewards = d['materials'], d['rewards']
    if not m or len(mats) != 1 or mats[0]['name'] != '闪亮的硬币' or a.get('标价') != f"闪亮的硬币 ×{mats[0]['quantity']}" \
            or len(rewards) != 1 or rewards[0]['quantity'] != 1:
        sys.exit(f"home {it['id']}: permit entry {a}")
    iid = rewards[0]['href'].removeprefix('/items/')
    f = tw_items.get(iid, {}).get('title')
    coin = tw_items.get('103', {}).get('title')
    if not (f and f['status'] == 'official' and coin and coin['status'] == 'official'):
        sys.exit(f"home {it['id']}: permit or coin without a Taiwan name")
    return {'id': it['id'], 'name': f['value'], 'name_cn': d['title'], 'shop': s2tw.convert(a['店铺']),
            'price': mats[0]['quantity'], 'currency': coin['value'], 'unlock_level': int(m.group(1))}


def gear():
    """Gear in the catalog's order, and its sets. The Taiwan client's text has no gear, so names
    and effects are the mainland text converted (status converted). Main stats are the stored
    values before the quality (品級) multiplier; `quality` gives the multipliers."""
    items, sets, quality = {}, {}, None
    # Enhancement costs: summed over every level from 0 to the cap; names are the Taiwan client's
    # through the item id (the catalog id is the cost's href), else the mainland name converted.
    tw_items = load(TW / 'catalogs' / 'items.json')['items']
    cn_items = {x['id']: x['title'] for x in load(CACHE / 'catalogs' / 'items.json')['items']}

    def upgrade(d, n):
        costs = {}
        if [lv['level'] for lv in n['levels'] if lv.get('upgradeCost')] != list(range(n['maxLevel'])):
            sys.exit(f"gear {d['id']}: enhancement costs not for every level below {n['maxLevel']}")
        for lv in n['levels']:
            for c in lv.get('upgradeCost', []):
                iid = c['href'].removeprefix('/items/')
                if cn_items.get(iid) != c['name']:
                    sys.exit(f"gear {d['id']}: cost {c['name']} is item {iid} {cn_items.get(iid)}")
                if iid not in costs:
                    f = tw_items.get(iid, {}).get('title')
                    name = f['value'] if f and f.get('status') == 'official' else s2tw.convert(c['name'])
                    costs[iid] = {'name': name, 'name_cn': c['name'], 'quantity': 0}
                costs[iid]['quantity'] += c['quantity']
        return list(costs.values())
    for it in load(CACHE / 'catalogs' / 'equipment.json')['items']:
        d = load(CACHE / 'details' / 'equipment' / f"{it['id']}.json")
        a = {x['label']: x['value'] for x in d['attributes']}
        n = d['numeric']
        if a.get('适用职业') != '全职业通用' or any(r.get('sourcePackageVersion') != '3217420' for r in d['relations']):
            sys.exit(f"gear {it['id']}: unexpected class or a relation of another build")
        q = [(x['name'], x['multiplier']) for x in n['quality']]
        if quality is None:
            quality = q
        elif q != quality:
            sys.exit(f"gear {it['id']}: other quality multipliers")
        main = [{'stat': s2tw.convert(m['name'].rstrip('%')),
                 'lv0': fmt(m['levels'][0]['value'], m['ratio']), 'max': fmt(m['levels'][-1]['value'], m['ratio'])} for m in n['main']]
        entries = [{'star': e['star'], 'name': s2tw.convert(e['name']), 'level': e['level'],
                    'text': s2tw.convert(e['description']), 'text_cn': e['description']} for e in n['entries']]
        s = n.get('set')
        if s:
            fx = {e['pieces']: e['description'] for e in s['effects']}
            if sorted(fx) != [2, 4]:
                sys.exit(f"gear {it['id']}: set effects for {sorted(fx)} pieces")
            name = s2tw.convert(s['name'])
            sets.setdefault(name, {'name': name, 'name_cn': s['name'], 'two': s2tw.convert(fx[2]), 'two_cn': fx[2],
                                   'four': s2tw.convert(fx[4]), 'four_cn': fx[4]})
            if (sets[name]['two_cn'], sets[name]['four_cn']) != (fx[2], fx[4]):
                sys.exit(f'set {name}: two pieces give different effects')
        items[it['id']] = {
            'name': s2tw.convert(d['title']), 'name_cn': d['title'], 'slot': s2tw.convert(a['类型']),
            'rarity': a['稀有度'], 'set': s2tw.convert(s['name']) if s else '', 'max_level': n['maxLevel'],
            'max_star': n['maxStar'], 'copies': [u['copies'] for u in n['upgrades']],
            'main': main, 'entries': entries, 'upgrade': upgrade(d, n),
            'obtain': [s2tw.convert(r['target']) for r in d['relations'] if r['relation'] == '获取方式'],
            'status': 'converted'}
    return {'items': items, 'sets': list(sets.values()),
            'quality': [{'name': s2tw.convert(nm), 'multiplier': m} for nm, m in quality]}


def write(out):
    (RECORDS / 'launch.json').write_text(json.dumps(out, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')


def main():
    if sys.argv[1:] == ['--only', 'kibo-stages']:
        out = load(RECORDS / 'launch.json')
        catalog = (CACHE / 'catalogs' / 'pet.json').read_bytes()
        kibo_stages(out, catalog, launch_signature(load(TW / 'manifest.json')))
        write(out)
        print('Kibo stages', len(out['kibo']), '| pet catalog', PET_CATALOG[:12])
        return
    if sys.argv[1:]:
        sys.exit('usage: build_launch.py [--only kibo-stages]')
    m = load(CACHE / 'manifest.json')['source']
    tw = load(TW / 'manifest.json')['targetSource']
    out = {
        '_about': 'Written by pipeline/build_launch.py from cache/promilia/; do not edit by hand.',
        'source': {'name': '星原檔案室', 'url': 'https://promilia.wiki/', 'read': READ,
                   'client': m['clientVersion'], 'package': m['packageVersion'],
                   'tw_package': tw['packageVersion']},
        # What pnpm upstream compares (pipeline/upstream.py): the fingerprints promilia publishes
        # of the files this was built from, in its Taiwan-text manifest.
        'signature': launch_signature(load(TW / 'manifest.json')),
        'characters': characters(),
        'lingzi': lingzi(),
        'kibo': kibo(),
        'gear': gear(),
        'home': home(),
    }
    # A character's own Kibo and the Kibo's character name each other.
    by_id = {k['id']: k for k in out['kibo'].values()}
    for slug, c in out['characters'].items():
        if c['kibo'] and (c['kibo'] not in by_id or (by_id[c['kibo']]['exclusive'] or {}).get('hero') != c['id']):
            sys.exit(f"{slug}: own Kibo {c['kibo']} does not name the character")
    heroes = {c['id'] for c in out['characters'].values()}
    for k in by_id.values():
        if k['exclusive'] and k['exclusive']['hero'] in heroes and k['id'] not in {c['kibo'] for c in out['characters'].values()}:
            sys.exit(f"Kibo {k['id']}: its character does not name it")
    write(out)
    conv = sum(s['status'] != 'official' for c in out['characters'].values() for s in c['skills'] + c['grades'])
    kconv = sum(s['status'] != 'official' for k in out['kibo'].values() for s in k['skills'] + k['traits'])
    kall = sum(len(k['skills']) + len(k['traits']) for k in out['kibo'].values())
    print('characters', len(out['characters']), 'strings not in Taiwan text', conv, '| 靈子', len(out['lingzi']),
          '| 奇波', len(out['kibo']), 'skills and traits', kall, 'not in Taiwan text', kconv,
          '| 裝備', len(out['gear']['items']), 'sets', len(out['gear']['sets']))


if __name__ == '__main__':
    main()

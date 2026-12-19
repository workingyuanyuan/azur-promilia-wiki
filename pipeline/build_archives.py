"""Build records/archives.json from the character details in cache/promilia/.
Use the pinned char_data lists to distinguish archive entries from dorm stories,
battle dialogue and test recordings. Check both mainland editions before pairing
a Taiwan string by its story id. Run after build_azurdata.py (pipeline/README.md).
"""
import json
import re
import subprocess
import sys
from pathlib import Path

from opencc import OpenCC

ROOT = Path(__file__).resolve().parent.parent
RECORDS = ROOT / 'records'
DATA = ROOT / 'cache' / 'azurdata'
PROMILIA = ROOT / 'cache' / 'promilia'
TW = PROMILIA / 'i18n' / 'zh-Hant'
s2tw = OpenCC('s2tw')


def load(path):
    return json.loads(path.read_text(encoding='utf-8'))


def entries(name):
    data = load(DATA / 'CN' / 'tables' / f'{name}.json')
    return {str(r['id']): r for r in data['rows']}, data['texts']['zh-CN']


def pair(name, text, overlay, where):
    result = {'name_cn': name, 'text_cn': text}
    for field, key, cn in [('name', 'title', name), ('text', 'body', text)]:
        if overlay is None:
            # In Kataru's question 只 means "only", not the classifier 隻.
            tw = s2tw.convert(cn).replace('是不是隻有', '是不是只有')
        else:
            item = overlay[key]
            if item['status'] != 'official' or item['table'] != 'char_story':
                sys.exit(f'{where}: expected official Taiwan story {key}')
            tw = item['value']
        if not cn or not tw or re.findall(r'\d+', cn) != re.findall(r'\d+', tw):
            sys.exit(f'{where}: check {key} in both editions')
        result[field] = tw
    return result


def main():
    azd = load(RECORDS / 'azurdata.json')
    commit = subprocess.check_output(['git', '-C', DATA, 'rev-parse', 'HEAD'], text=True).strip()
    if azd['source']['commit'] != commit:
        sys.exit('archives: rebuild azurdata.json from the same commit first')
    chars, _ = entries('char_data')
    stories, story_text = entries('char_story')
    voices, voice_text = entries('char_voice')
    localized = load(TW / 'catalogs' / 'hero.json')['items']
    out = {}
    for hero, profile in chars.items():
        path = Path('details/hero') / f'{hero}.json'
        detail = load(PROMILIA / path)
        # 源千代 joined after the launch build; her hotfix has no Taiwan language overlay.
        patch = hero == '104001'
        package = '35102511' if patch else '3217420'
        if detail['id'] != hero or detail['heroProfile']['sourcePackageVersion'] != package:
            sys.exit(f'{hero}: unexpected hero or package')
        if (hero in localized) == patch:
            sys.exit(f'{hero}: Taiwan story coverage changed, check the new edition')
        tw = {} if patch else load(TW / path)['stories']
        record = {'package': package, 'stories': [], 'voices': []}
        for key in profile['characterStory'].split('|'):
            row = stories[key]
            matches = [s for s in detail['stories'] if s['title'] == story_text[row['title']]]
            if len(matches) != 1:
                sys.exit(f'{key}: expected one matching background story')
            s = matches[0]
            if (s.get('id', key) != key or s['sourcePackageVersion'] != package
                    or s['body'] != story_text[row['text']] or s['unlock'] != story_text[row['unlockConditionText']]):
                sys.exit(f'{key}: story versions disagree')
            level = None
            if row['unlockCondition'] or s['unlock']:
                m = re.fullmatch(f'13000#{hero}#([0-9]+)', row['unlockCondition'])
                if not m or s['unlock'] != f'牵绊等级{m[1]}级解锁':
                    sys.exit(f'{key}: unexpected bond condition')
                level = int(m[1])
                if not patch and tw[key]['unlock']['value'] != f'牽絆等級{level}級解鎖':
                    sys.exit(f'{key}: Taiwan unlock differs')
            pair_text = pair(s['title'], s['body'], None if patch else tw[key], key)
            record['stories'].append({'id': key, 'level': level, **pair_text})
        group, = [g for g in detail['voices'] if g['name'] == '资料档案']
        for key in profile['characterVoice'].split('|'):
            row = voices[key]
            matches = [v for v in group['lines'] if v['id'].split(':')[-1] == key]
            if len(matches) != 1:
                sys.exit(f'{key}: expected one archive voice')
            v = matches[0]
            if (v['textVersion'] != (package if patch else '国服公测') or v['event'] != row['audioEvent']
                    or v['label'] != voice_text[row['title']] or v['text'] != voice_text[row['text']]
                    or row['unlockCondition']):
                sys.exit(f'{key}: voice versions disagree or unlock changed')
            record['voices'].append({'id': key, **pair(v['label'], v['text'], None, key)})
        out[hero] = record
    if set(out) != set(azd['profiles']):
        sys.exit('archives: character list differs from profiles')
    # The two Starborn share the same five stories but have different voice lines.
    def starborn(hero):
        return [{k: v for k, v in s.items() if k != 'id'} for s in out[hero]['stories']]
    if starborn('199001') != starborn('199002'):
        sys.exit('Starborn stories differ')
    (RECORDS / 'archives.json').write_text(json.dumps(out, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    print('archive records', len(out), 'stories', sum(len(x['stories']) for x in out.values()),
          'voices', sum(len(x['voices']) for x in out.values()))


if __name__ == '__main__':
    main()

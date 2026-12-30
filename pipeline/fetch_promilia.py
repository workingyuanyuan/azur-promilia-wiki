"""Refill cache/promilia/ from 星原檔案室 (promilia.wiki): the launch-build game data it extracted
from the mainland PC client (1.0.0.30, resources 3217420), the home's gathering facilities, its
other facilities and the shop entry of 家园扩建许可 among them, and, for characters, Kibo, items and 靈子, the Taiwan service's own text from the Taiwan client's language tables (obt-tw).

Usage (in the site folder):
  python3 -I pipeline/fetch_promilia.py            # fetch what is missing
  python3 -I pipeline/fetch_promilia.py --archives # character details only, after build_azurdata.py
  python3 -I pipeline/fetch_promilia.py --kibo-stages --refresh  # pet catalog and its fingerprint
  python3 -I pipeline/fetch_promilia.py --refresh  # fetch everything again

robots.txt (read 2026-12-08) disallows /_admin/, /_stats/, /api/ingest/ and /api/dataset/ only;
this script reads the static files under /content/v2/ that the site's own pages load, 2 s apart.
The cache is not committed (SOURCES.md: what may be reused).
"""
import gzip
import json
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / 'cache' / 'promilia'
BASE = 'https://promilia.wiki/content/v2/'
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36'
REFRESH = '--refresh' in sys.argv


def get(path):
    out = CACHE / path.removesuffix('.gz')
    if out.exists() and not REFRESH:
        return json.loads(out.read_text(encoding='utf-8'))
    req = urllib.request.Request(BASE + path, headers={'User-Agent': UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        raw = r.read()
    data = gzip.decompress(raw) if raw[:2] == b'\x1f\x8b' else raw
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(data)
    print(path, len(data), file=sys.stderr)
    time.sleep(2)
    return json.loads(data)


def main():
    if '--kibo-stages' in sys.argv:
        get('catalogs/pet.json.gz')
        get('i18n/zh-Hant/manifest.json.gz')
        return
    if '--archives' in sys.argv:
        # Older cached hero catalogs omit the hotfix character 源千代.
        profiles = json.loads((ROOT / 'records' / 'azurdata.json').read_text(encoding='utf-8'))['profiles']
        localized = get('i18n/zh-Hant/catalogs/hero.json.gz')['items']
        for hero in profiles:
            get(f'details/hero/{hero}.json.gz')
            if hero in localized:
                get(f'i18n/zh-Hant/details/hero/{hero}.json.gz')
        return
    manifest = get('manifest.json.gz')
    for m in ('hero', 'pet', 'soulessence', 'equipment', 'items'):
        cat = get(f'catalogs/{m}.json.gz')
        for it in cat['items']:  # items: only the saddles' details (their recipes)
            if m != 'items' or it['category'] == '奇波鞍具':
                get(it['detailUrl'].removeprefix('/content/v2/'))
    # home: the gathering facilities (collection-*: their outputs), the facilities (家园设施: the
    # totems' levels, the element storage) and the shop entry of 家园扩建许可 (its price and unlock)
    for it in get('catalogs/home.json.gz')['items']:
        if ((it['category'] == '采集建筑' and it['id'].startswith('collection-')) or it['category'] == '家园设施'
                or (it['category'] == '家园商店' and it['title'] == '家园扩建许可')):
            get(it['detailUrl'].removeprefix('/content/v2/'))
    tw = get('i18n/zh-Hant/manifest.json.gz')
    for m, c in tw['catalogs'].items():
        get(c['path'].removeprefix('/content/v2/'))
    for m, d in tw['details'].items():
        if d['layout'] == 'module':
            get(d['path'].removeprefix('/content/v2/'))
        else:
            for id_ in get(tw['catalogs'][m]['path'].removeprefix('/content/v2/'))['items']:  # keyed by id
                get(d['pathTemplate'].removeprefix('/content/v2/').replace('{id}', id_))
    print('source', manifest['source']['displayLabel'], '| Taiwan text', tw['targetSource']['id'], file=sys.stderr)


if __name__ == '__main__':
    main()

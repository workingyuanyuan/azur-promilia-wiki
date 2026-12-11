"""Fill cache/azurdata/ with AzurPromiliaData (github.com/X-Zero-L/AzurPromiliaData) at the commit
the pages are written from: the config tables and text of the mainland Android client 1.0.1
(resources 3292500, `CN/`) and the Japanese PC client 1.0.2 (3075915, `JP/`), and its derived
tables (`apc/`). It has no Taiwan text. What it allows and what the pages take from it: SOURCES.md.

Usage (in the site folder):
  python3 -I pipeline/fetch_azurdata.py            # check out COMMIT (fetches it when missing)
  python3 -I pipeline/fetch_azurdata.py --latest   # print the repository's newest commit; changes nothing

A newer commit is taken by changing COMMIT here, running this, and rebuilding the records; the
pages cite COMMIT. The cache is not committed (about 550 MB).
"""
import json
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / 'cache' / 'azurdata'
REPO = 'https://github.com/X-Zero-L/AzurPromiliaData'
COMMIT = '9af959edb37ddbd432402ade149afcbf05c15963'  # 2026-12-04


def git(*args):
    return subprocess.run(['git', '-C', str(CACHE), *args], check=True, capture_output=True, text=True).stdout.strip()


def main():
    if '--latest' in sys.argv:
        req = urllib.request.Request('https://api.github.com/repos/X-Zero-L/AzurPromiliaData/commits/main',
                                     headers={'Accept': 'application/vnd.github+json', 'User-Agent': 'docs-site-pipeline'})
        with urllib.request.urlopen(req, timeout=60) as r:
            c = json.load(r)
        print(c['sha'], c['commit']['committer']['date'], c['commit']['message'].splitlines()[0])
        return
    if not (CACHE / '.git').exists():
        CACHE.mkdir(parents=True, exist_ok=True)
        git('init', '-q')
        git('remote', 'add', 'origin', REPO)
    try:
        have = git('rev-parse', 'HEAD')
    except subprocess.CalledProcessError:
        have = ''
    if have != COMMIT:
        git('fetch', '-q', '--depth', '1', 'origin', COMMIT)
        git('checkout', '-q', COMMIT)
    print('cache/azurdata at', git('rev-parse', '--short=10', 'HEAD'),
          json.loads((CACHE / 'CN' / 'version.json').read_text(encoding='utf-8'))['resource_versions']['default_package'])


if __name__ == '__main__':
    main()

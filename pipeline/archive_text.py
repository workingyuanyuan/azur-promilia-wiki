"""Archive cells shared by the page writer, the language converter and the prose check."""
import json
from pathlib import Path

RECORDS = Path(__file__).resolve().parent.parent / 'records'
ARCHIVES = json.loads((RECORDS / 'archives.json').read_text(encoding='utf-8'))


def variants(hero):
    return [('女', hero), ('男', '199002')] if hero == '199001' else [('', hero)]


def cells(entry, suffix=''):
    def render(value):
        text = ' '.join(t.strip() for t in value.splitlines() if t.strip())
        return text.replace('|', '／').replace('~', r'\~')
    return [render(entry[field + suffix]) for field in ('name', 'text')]


def translations():
    """Match the entire title and text on that character's page. Short voice lines
    and story titles can occur in unrelated sentences."""
    pages = {}
    for c in json.loads((RECORDS / 'characters.json').read_text(encoding='utf-8')):
        hero = c['id']
        if hero not in ARCHIVES:
            continue
        pairs = {}
        entries = list(ARCHIVES[hero]['stories'])
        for _, key in variants(hero):
            entries.extend(ARCHIVES[key]['voices'])
        for entry in entries:
            tw, cn = ('| ' + ' | '.join(cells(entry, suffix)) + ' |' for suffix in ('', '_cn'))
            if pairs.setdefault(tw, cn) != cn:
                raise ValueError(f"ambiguous archive translation {entry['id']}")
        pages[f"characters/{c['slug']}.md"] = pairs
    return pages

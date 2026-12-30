"""Regression tests for #34. See pipeline/README.md for the two cached source files."""
import copy
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'pipeline'))
import build_launch as launch

FOURTH = {'500042', '500082', '500185', '500231', '500360', '500364', '500537', '500814'}
DOCS = ROOT / 'src/content/docs'


class KiboStages(unittest.TestCase):
    def test_refresh(self):
        catalog = (launch.CACHE / 'catalogs/pet.json').read_bytes()
        signature = launch.launch_signature(launch.load(launch.TW / 'manifest.json'))
        expected = launch.load(launch.RECORDS / 'launch.json')
        rows = expected['kibo'].values()
        self.assertEqual(len(rows), 215)
        self.assertEqual({k['id'] for k in rows if k['stage'] == '完全體'}, FOURTH)
        before = copy.deepcopy(expected)
        before['signature']['cn/catalog_pet'] = launch.PREVIOUS_PET_CATALOG
        for k in before['kibo'].values():
            if k['id'] in FOURTH:
                k['stage'] = '超限體'
        for _ in range(2):
            launch.kibo_stages(before, catalog, signature)
            self.assertEqual(before, expected)  # all 207 others, all other fields and fingerprints

        with self.assertRaisesRegex(SystemExit, 'catalog'):
            launch.kibo_stages(before, catalog + b' ', signature)
        for key in ('cn_package', 'tw_package', 'cn/catalog_pet'):
            with self.subTest(key=key), self.assertRaises(SystemExit):
                launch.kibo_stages(before, catalog, {**signature, key: ''})
        self.assertEqual(before, expected)

        # A different stage on an unrelated row must not be silently overwritten.
        other = next(k for k in before['kibo'].values() if k['id'] not in FOURTH)
        other['stage'] = '完全體'
        with self.assertRaisesRegex(SystemExit, 'unexpected stage'):
            launch.kibo_stages(before, catalog, signature)

    def test_pages(self):
        for path, new, old in [('kibo', '完全體', '超限體'), ('zh-cn/kibo', '完全体', '超限体')]:
            pages = [p.read_text(encoding='utf-8') for p in (DOCS / path).rglob('*.md')]
            self.assertEqual(sum(new in page for page in pages), 32)
            self.assertEqual(sum(page.count(new) for page in pages), 76)
            self.assertFalse(any(old in page for page in pages))

    def test_conversion(self):
        # Only zh-TW and zh-CN have pages. Check ja and en aliases and use a Korean
        # language label as a control, not a translation of a Kibo or its stage.
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for slug in ('staray', 'yanzongbazhu'):
                src = (DOCS / f'kibo/{slug}.md').read_text(encoding='utf-8')
                (root / f'{slug}.md').write_text(src + '\n한국어\n', encoding='utf-8')
            subprocess.run([sys.executable, '-I', str(ROOT / 'scripts/to-zh-cn.py'), folder], check=True)
            for slug in ('staray', 'yanzongbazhu'):
                cn = (root / f'zh-cn/{slug}.md').read_text(encoding='utf-8')
                self.assertEqual(cn, (DOCS / f'zh-cn/kibo/{slug}.md').read_text(encoding='utf-8') + '\n한국어\n')
                if slug == 'staray':
                    for name in ('星鰩', '星鳐', 'メテオール', 'Staray'):
                        self.assertIn(name, cn)
                    self.assertIn('| 成长阶段 | 成熟期 |', cn)
                else:
                    self.assertIn('| 成长阶段 | 完全体 |', cn)


if __name__ == '__main__':
    unittest.main()

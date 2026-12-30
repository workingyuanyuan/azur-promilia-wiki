# The pipeline: fetch, records, pages

Read this before running a script in this folder. `../AGENTS.md` holds the rules and the commands every change needs; `../SOURCES.md` the sources; each script's header says what it reads and writes. Run in this order:

```
python3 -I pipeline/fetch_bwiki.py 角色 奇波 鞍具 灵子   # refill cache/bwiki/ (resumable; exit 3 = blocked, run again later)
uv run --with opencc-python-reimplemented --with pypinyin python3 -I pipeline/build_records.py   # cache/bwiki -> records/characters.json, records/kibo.json
uv run -q --with opencc-python-reimplemented --with pypinyin python3 -I pipeline/gametext.py     # cache/bwiki -> records/gametext.json
python3 -I pipeline/fetch_promilia.py                                                           # refill cache/promilia/ (launch build, 星原檔案室)
uv run -q --with opencc-python-reimplemented --with pypinyin python3 -I pipeline/build_launch.py  # cache/promilia -> records/launch.json (stops on an unexpected shape)
python3 -I pipeline/fetch_azurdata.py                                                          # cache/azurdata/ at the commit pinned there (AzurPromiliaData, ~550 MB)
uv run -q --with opencc-python-reimplemented python3 -I pipeline/build_azurdata.py               # cache/azurdata -> records/azurdata.json (stops on an unexpected table)
uv run -q --with opencc-python-reimplemented python3 -I pipeline/build_azurdata.py --only lingzi_levels   # one key alone, without cache/promilia
python3 -I pipeline/fetch_promilia.py --archives                                               # include hero details added after the cached launch catalog
uv run -q --with opencc-python-reimplemented python3 -I pipeline/build_archives.py                # character stories and archive voice lines
uv run --with opencc-python-reimplemented --with pypinyin python3 -I pipeline/build_pages.py                     # records -> generated root pages, community section included
uv run --with opencc-python-reimplemented python3 -I scripts/to-zh-cn.py                         # root pages -> src/content/docs/zh-cn/
```

| Path | What |
| --- | --- |
| `records/housing.json`, `records/elements.json`, `records/kibo_en.json` | The home (facilities, the work each takes, outputs from BWIKI item pages of the third test, the launch mines from 666bj, pasture products), element advantage, English Kibo names |
| `records/azurdata.json` | Facts 星原檔案室 lacks, from AzurPromiliaData's mainland 1.0.1 tables: gear smelting returns, the element stove, the weekly sale cap, Kibo eggs (pools, guarantees, affixes, the eggs that hatch each Kibo), wild special-form weights, each Kibo's Japanese name (Japanese PC 1.0.2) and the codex's place for it, 委託 and stamina purchases (`systems/entrust`), 日渡塵影 (`systems/abyss`), 星識等級 and the main story task chain (`systems/player-level`), character birthdays and personal quest conditions (`profiles`), 好感度 (`systems/favorability`), 家園等級 (`systems/home-level`), 世界難度 (`systems/world-difficulty`), 成就 (`systems/achievements`), 角色等級與突破 (`systems/character-level`), 奇波等級 (`systems/kibo-level`), 星賜臨階 (`systems/stargift`), 家園心得 (`systems/home-tech`), 靈子等級與突破 (`systems/lingzi-level`), and the client's pools (`gacha`) that the banner list is checked against |
| `records/banners.json` | The limited banners, entered by hand from the Taiwan banner notices (name, type, rate-ups with their client ids, period as the notice words it); `build_pages.py` writes `systems/banners` from it and takes 限定 for a character from its 弦定觀測 rate-ups |
| `records/archives.json` | Background stories and archive voice lines from 星原檔案室, matched to the pinned `char_data`, `char_story` and `char_voice` rows. Rebuild after either source changes. Use `fetch_promilia.py --archives --refresh` to refresh just these hero details and the Taiwan hero catalog. |
| `records/launch.json` | The launch build's data and game text (Taiwan and mainland strings side by side); where an entry is here, its page rests on it and the BWIKI records give way |
| `cache/` | Copies of sources, not committed: `bwiki/`, `promilia/`, `azurdata/`, `art-tw/`, `baha/`, `wikiru/` |

The page `community/builds` opens with the default keys (`key_section` in `build_community.py`), so that one page is enough to go from an order of skills to the keys; they repeat `systems/controls`, which holds the sources. Change both together. `checkCommunity` takes that section as game facts because it links the controls page.

## Kibo stages while the character hotfix is pending

For the catalog reviewed in #34, use this sequence in place of the full launch build.

```
python3 -I pipeline/fetch_promilia.py --kibo-stages --refresh
uv run -q --with opencc-python-reimplemented --with pypinyin python3 -I pipeline/build_launch.py --only kibo-stages
uv run -q --with opencc-python-reimplemented --with pypinyin python3 -I pipeline/build_pages.py
uv run -q --with opencc-python-reimplemented python3 -I scripts/to-zh-cn.py
uv run -q --with opencc-python-reimplemented --with pypinyin python3 -I tests/test_kibo_stages.py
```

This uses `facets.阶段` by id for the existing Kibo and updates only the pet fingerprint. It requires the reviewed catalog, its matching Taiwan manifest and unchanged packages. A different fingerprint needs another source comparison. The item catalog and missing Taiwan text still need the full build.

## Game text

- `pipeline/build_archives.py` uses the Taiwan story text by id where available. The other strings use `s2tw`. `pipeline/archive_text.py` pairs complete title and text cells for each character, so `scripts/to-zh-cn.py` can restore the mainland edition without replacing short phrases elsewhere. The prose checks exclude the quoted game strings.

- Launch-build game text is in `records/launch.json` (`pipeline/build_launch.py`): the Taiwan client's string, or the mainland string by `s2tw` where promilia marks none `official`; `scripts/to-zh-cn.py` puts the mainland string on `/zh-cn/` in its place.
- Test-build game text (pages not yet on the launch build) is written by `pipeline/gametext.py` into `records/gametext.json`: markup removed, line breaks joined with a space; character skills use the template filled with level-1 values where the template is complete, else the written text. `scripts/to-zh-cn.py` turns it back into BWIKI's Simplified text. Flavour text of gear is left out.

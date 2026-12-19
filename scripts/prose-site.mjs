// Site settings for scripts/prose-review.mjs (the prose ledger).
//
// - derived: locales a script writes from another (Simplified Chinese from Traditional,
//   scripts/to-zh-cn.py); their prose is the root locale's, converted, and is read there.
// - skip(path, lang): text the page shows as the game gives it (records/gametext.json, written by
//   pipeline/gametext.py, records/archives.json, and records/launch.json): the stories, archive lines, skill,
//   定弦 and trait text of characters, Kibo and 靈子, the Kibo home talents (on the Kibo pages and
//   kibo/work), and the names of those skills, traits and talents. It is the game's text, not the site's prose. Each line is looked up on its own,
//   because a table cell joins the lines with a space.

import { readFileSync } from 'node:fs';

// Each record is read once: skip() runs for every page of every language.
const records = new Map();
const json = (rel) => {
	if (!records.has(rel)) records.set(rel, JSON.parse(readFileSync(new URL(`../${rel}`, import.meta.url), 'utf8')));
	return records.get(rel);
};
const lines = (texts) => texts.flatMap((t) => (t || '').split('\n')).map((s) => s.trim()).filter(Boolean);

export default {
	derived: ['zh-cn'],
	skip(path) {
		const bare = path.replace(/^zh-cn\//, '');
		const g = json('records/gametext.json');
		const launch = json('records/launch.json');
		const ch = /^characters\/([a-z0-9-]+)\/$/.exec(bare);
		const lc = ch && launch.characters[ch[1]];
		if (ch && (lc || g.characters[ch[1]])) {
			const id = json('records/characters.json').find((c) => c.slug === ch[1]).id;
			const archives = json('records/archives.json');
			const text = lc ? [...lc.skills, ...lc.grades] : Object.values(g.characters[ch[1]]);
			for (const key of id === '199001' ? [id, '199002'] : [id]) {
				text.push(...archives[key].stories, ...archives[key].voices);
			}
			return lines(text.flatMap((s) => [s.name, s.text]));
		}
		const kb = /^kibo\/([a-z0-9-]+)\/$/.exec(bare);
		const lk = kb && launch.kibo?.[kb[1]];
		if (lk) return lines([...lk.skills, ...lk.traits].flatMap((s) => [s.name, s.text]).concat((lk.talents || []).flatMap((t) => [t.name, t.levels[0]])));
		if (bare === 'kibo/work/' && launch.kibo) return lines(Object.values(launch.kibo).flatMap((k) => (k.talents || []).flatMap((t) => [t.name, t.levels[0]])));
		if (/^kibo\/[a-z0-9-]+\/$/.test(bare) && !/^kibo\/(work|riding|elements)\/$/.test(bare)) {
			const kibo = json('records/kibo.json').find((k) => `kibo/${k.slug}/` === bare);
			if (!kibo) return [];
			const names = [kibo.fixed_skill, kibo.combo_skill, ...kibo.skills, ...kibo.passives.map((p) => p.name_tw)].filter(Boolean);
			return lines(names.flatMap((n) => [n, g.kibo[`${n}@${kibo.skill_fp?.[n]}`] || g.kibo[n]]));
		}
		if (bare === 'systems/gear/' && launch.gear) {
			const G = launch.gear;
			return lines([...G.sets.flatMap((x) => [x.name, x.two, x.four]), ...Object.values(G.items).flatMap((i) => i.entries.map((e) => e.text))]);
		}
		if (bare === 'systems/lingzi/' && launch.lingzi) return lines(Object.values(launch.lingzi).flatMap((l) => [l.skill, l.one, l.full]));
		if (bare === 'systems/lingzi/') return lines(Object.values(g.lingzi).flatMap((l) => [l.skill, l.one, l.full]));
		return [];
	},
};

// Acceptance checks on the built site in dist/. Run with `pnpm check` after `pnpm build`.
// Fails (exit 1) when an agent would get a worse page than a human does.
//
//  1. Pairing: every HTML page has a Markdown twin, an alternate link, a visible
//     link to the twin, and entries in llms.txt and index.json.
//  2. Clean Markdown: no JSX, no MDX imports, no `:::` directives.
//  3. First 5,000 characters: the answer, scope and caveat appear within the first
//     5,000 characters of the Markdown twin and of the text extracted from the HTML.
//  4. Equivalence: headings and code blocks extracted from the HTML match the twin, and so do
//     the headings a readability-style extractor keeps.
//  5. No decoration leak: marks the skin draws with CSS must not appear in the
//     text extracted from the HTML.
//     Home page: it links every page, or an index page that links it.
//  6. Language parity: every language has the same pages, dates, sources, names, code
//     blocks and link targets. Japanese and Korean are partial: a page they lack must be
//     listed in records/pending.json, a listed page must not exist, links to listed pages
//     are absent from that language, and Starlight's English fallback at such an address
//     is noindex and listed nowhere.
//  7. Bundles: each language's llms-full.txt and llms-small.txt carry every page's
//     answer and caveat; a hidden pointer to the Markdown twin survives extraction.
//  8. llms.txt: notes, bundles and other languages within the first 5,000 characters.
//  9. The 404 page links each language's home page and page list.
// 10. robots.txt names the sitemap and carries a Content-Signal line.
// 11. The header links the first page of each sidebar section (characters, Kibo, systems,
//     community); the page notes link the Markdown twin, llms.txt and index.json; no text in <main>
//     is about the site or the page; the body does not open with a paragraph after the
//     answer line; on a page of the community section, every table row (or its header), list
//     item and paragraph links a source or names one its h2 section linked; every footnote links a listed source (scripts/check-page-text.mjs).
// 12. Prose ledger: every unit of the site's own prose has been read against
//     scripts/prose-rubric.md and is recorded in reviews/prose-ledger.json (scripts/prose-review.mjs).
// Being found: title, description, canonical, hreflang and sitemap (scripts/check-found.mjs).

//
// Speed (scripts/check-pool.mjs): the checks that parse a page's HTML are in
// scripts/check-page.mjs. They run in worker threads, and their result is kept under a hash of
// the page's files and the code they run, so an unchanged page is not parsed again. The checks
// here compare a page with the rest of the site (llms.txt, index.json, bundles, other languages,
// links, pending pages, the sidebar, what the home page reaches) and run on every page every
// time.

import { readFileSync, readdirSync, existsSync } from 'node:fs';
import { join, relative } from 'node:path';
import { fileURLToPath } from 'node:url';
import { SITE, LOCALES, LLMS_NOTES, localeOf, bareId, idInLocale, htmlPath, mdPath, llmsPath } from '../src/lib/site.mjs';
import { bundlePath } from '../src/lib/llms.mjs';
import { readPages, readPending, pageFiles } from '../src/lib/content-index.mjs';
import { checkFound } from './check-found.mjs';
import { TASKS, HEAD_TEXT, REACH, COMMUNITY, DECORATION, LIMIT, fileOf, isHome, isCommunity, normalize, required } from './check-page.mjs';
import { checkProse, openUnits } from './prose-review.mjs';
import { rawUnits } from './prose-units.mjs';
import { runPool, servePool, poolTask, PageCache, hash, codeHash } from './check-pool.mjs';
import { pageParts, readParts } from './check-parts.mjs';

const ROOT = fileURLToPath(new URL('../', import.meta.url));
const DIST = fileURLToPath(new URL('../dist/', import.meta.url));

const read = (path) => readFileSync(join(DIST, path), 'utf8');

if (poolTask('check-dist')) {
	await servePool((item) => TASKS[item.task](item, rawUnits));
} else {
	await main();
}

async function main() {
	const failures = [];
	const fail = (page, message) => failures.push(`${page}: ${message}`);

	if (!existsSync(DIST)) {
		console.error('dist/ not found. Run `pnpm build` first.');
		process.exit(1);
	}

	function htmlFiles(dir) {
		return readdirSync(dir, { withFileTypes: true }).flatMap((e) =>
			e.isDirectory()
				? e.name.startsWith('_') || e.name === 'pagefind'
					? []
					: htmlFiles(join(dir, e.name))
				: e.name.endsWith('.html')
					? [relative(DIST, join(dir, e.name)).replace(/\\/g, '/')]
					: []
		);
	}
	const files = htmlFiles(DIST);
	const PAGE = 'scripts/check-page.mjs';
	// Every page's three files: HTML, twin, source.
	const twinOf = (file) => (file === 'index.html' ? 'index.md' : file.replace(/\/index\.html$/, '.md'));
	const reading = readParts([...files.flatMap((file) => [join(DIST, file), join(DIST, twinOf(file))]).filter((path) => path.endsWith('.html') || existsSync(path)), ...pageFiles()]);
	// The threads start once this one pauses; the kept results are read while they work.
	await new Promise((resolve) => setImmediate(resolve));
	const cache = new PageCache(ROOT, 'check-dist');
	const [readCode, pageCode, markdownCode, communityCode, open] = await Promise.all([
		codeHash(ROOT, 'src/lib/content-index.mjs', ['readPages']),
		codeHash(ROOT, PAGE, ['checkPageHtml', 'checkFallback', 'checkNotFound', 'readSidebar']),
		codeHash(ROOT, PAGE, ['readMarkdown']),
		codeHash(ROOT, PAGE, ['checkCommunityPage']),
		// 12. The prose ledger reads every page too: where both need a page, it is parsed once.
		openUnits(DIST, reading),
		reading,
	]);
	const pages = readPages({ cache, key: (file) => hash(readCode, pageParts(file).rest) });
	const byId = new Map(pages.map((p) => [p.id, p]));
	const ids = new Set(byId.keys());
	const english = pages.filter((p) => localeOf(p.id) === LOCALES[0]);

	// Partial languages. records/pending.json lists, per content folder, the English pages that
	// language does not have yet. Every other English page must exist in every language.
	const pendingRaw = readPending();
	/** Locale -> set of bare page ids that language lacks. */
	const pending = new Map(LOCALES.map((l) => [l, new Set()]));
	for (const [dir, list] of Object.entries(pendingRaw)) {
		const locale = LOCALES.find((l) => l.dir && l.dir === dir);
		if (!locale) {
			fail('records/pending.json', `"${dir}" is not a language folder of the site`);
			continue;
		}
		for (const bare of list) {
			if (!ids.has(bare)) fail('records/pending.json', `${dir}: ${bare} is not an English page`);
			if (ids.has(idInLocale(bare, locale))) fail('records/pending.json', `${dir}: ${bare} is listed as pending, but ${idInLocale(bare, locale)} exists`);
			pending.get(locale).add(bare);
		}
	}
	const isPending = (bare, locale) => pending.get(locale).has(bare);
	for (const { id } of english) {
		for (const locale of LOCALES.slice(1)) {
			const otherId = idInLocale(id, locale);
			if (!ids.has(otherId) && !isPending(id, locale)) fail(otherId, `missing: no ${locale.label} version of ${id}, and records/pending.json does not list it`);
		}
	}
	for (const { id } of pages) {
		if (!ids.has(bareId(id))) fail(id, `no English page ${bareId(id)}`);
	}

	/** Whether an internal link names a file (an image) rather than a page. */
	const isFile = (path) => /\.[a-z0-9]+$/i.test(path);
	/** Page id named by an internal link path: `/ja/operators/` -> `ja/operators`, `/` -> `index`. */
	function idFromLink(path) {
		const trimmed = path.replace(/^\/+|\/+$/g, '');
		return trimmed === '' ? 'index' : trimmed;
	}
	/** Each language's llms.txt, by locale. */
	const llmsTxt = new Map(LOCALES.map((l) => [l, read(llmsPath(l).slice(1))]));
	const indexJson = JSON.parse(read('index.json'));
	const listedTwins = new Set(indexJson.pages.map((p) => p.markdown));
	/**
	 * Whether a bundle, whitespace collapsed, holds a text (whitespace collapsed). The bundle is read
	 * once. A text found in the bundle as written is found in it collapsed too, since the text has
	 * no runs of whitespace and neither starts nor ends with any; the bundle is collapsed only for a
	 * text it does not hold as written. Each search starts where the last one matched, as the
	 * bundle lists the pages in about the order they are checked; then it searches from the start.
	 */
	const bundles = new Map();
	const inBundle = (locale, set, text) => {
		const path = bundlePath(locale, set);
		if (!bundles.has(path)) bundles.set(path, { raw: read(path.slice(1)), collapsed: null, at: 0 });
		const b = bundles.get(path);
		let i = b.raw.indexOf(text, b.at);
		if (i < 0) i = b.raw.indexOf(text);
		if (i >= 0) {
			b.at = i;
			return true;
		}
		b.collapsed ??= normalize(b.raw);
		return b.collapsed.includes(text);
	};
	// Every HTML file in dist must belong to a known page (or be the 404 page).
	const expectedHtml = new Set(pages.map((p) => fileOf(p.id)));
	/** Starlight's English fallbacks at the addresses of pending pages: file -> locale page id. */
	const fallbackHtml = new Map(
		[...pending].flatMap(([locale, set]) => [...set].map((bare) => [fileOf(idInLocale(bare, locale)), idInLocale(bare, locale)]))
	);
	/** Work for the threads: each item with the key of its cached result. */
	const work = [];
	for (const file of files) {
		if (file === '404.html' || expectedHtml.has(file)) continue;
		if (!fallbackHtml.has(file)) {
			fail(file, 'HTML page without a content entry');
			continue;
		}
		work.push({ item: { task: 'fallback', file }, key: hash(pageCode, 'fallback', file, readFileSync(join(DIST, file))) });
	}
	// No output for agents names a fallback address or a twin of one.
	const fallbackUrls = [...fallbackHtml.values()].flatMap((id) => [SITE + htmlPath(id), SITE + mdPath(id)]);
	const outputs = [
		['index.json', read('index.json')],
		...LOCALES.flatMap((l) => [llmsPath(l), bundlePath(l, 'full'), bundlePath(l, 'small')].map((path) => [path, read(path.slice(1))])),
	];
	for (const [name, text] of outputs) {
		for (const url of fallbackUrls) if (text.includes(url + ')') || text.includes(url + '>') || text.includes(url + '"') || text.includes(url + '\n')) fail(name, `names ${url}, a page its language does not have`);
	}
	for (const id of fallbackHtml.values()) {
		if (existsSync(join(DIST, mdPath(id).slice(1)))) fail(mdPath(id), 'Markdown twin of a page its language does not have');
	}

	// Per page: the checks against the rest of the site here, every time; the checks that parse
	// the page's HTML in the threads, unless the cache holds their result.
	/** Page id -> problems found here, in page order; the threads' problems follow each page's. */
	const own = new Map();
	const parts = new Map();
	const present = pages.filter(({ id }) => {
		if (!existsSync(join(DIST, fileOf(id)))) {
			fail(id, `missing HTML page ${fileOf(id)}`);
			return false;
		}
		if (!existsSync(join(DIST, mdPath(id).slice(1)))) {
			fail(id, `missing Markdown twin ${mdPath(id).slice(1)}`);
			return false;
		}
		parts.set(id, { ...pageParts(join(DIST, fileOf(id))), twin: pageParts(join(DIST, mdPath(id).slice(1))).rest });
		return true;
	});
	/** The pages of each language, by locale. */
	const ofLocale = new Map(LOCALES.map((l) => [l, pages.filter((p) => localeOf(p.id) === l).map((p) => p.id)]));
	const cached = async (list) => {
		const todo = list.filter((w) => !cache.has(w.key));
		const results = await runPool(new URL(import.meta.url), 'check-dist', todo.map((w) => w.item));
		const fresh = new Map(todo.map((w, n) => [w, results[n]]));
		for (const [w, r] of fresh) cache.set(w.key, r);
		return list.map((w) => (fresh.has(w) ? fresh.get(w) : cache.get(w.key)));
	};
	// The text of each sidebar. The key of a page's checks leaves its sidebar out but for what the
	// patterns of DECORATION find in it, ends included, where a match could reach into the page.
	const sidebarList = [...new Set([...parts.values()].map((p) => p.sidebar))].filter(Boolean);
	const sidebarTexts = await cached(sidebarList.map((sidebar) => ({ item: { task: 'sidebar', sidebar }, key: hash(pageCode, 'sidebar', sidebar) })));
	const sidebars = new Map(sidebarList.map((sidebar, n) => {
		const text = sidebarTexts[n];
		const marks = DECORATION.map(([, pattern]) => text.match(new RegExp(pattern.source, `${pattern.flags.replace('g', '')}g`)) ?? []);
		return [sidebar, { text, key: hash(marks, text.slice(0, 8), text.slice(-8)) }];
	}));
	sidebars.set('', { text: '', key: '' });
	// What the checks read of each page's Markdown (scripts/check-page.mjs, readMarkdown).
	// A page without its HTML is compared with the other languages all the same.
	const withTwin = pages.filter(({ id }) => existsSync(join(DIST, mdPath(id).slice(1))));
	const markdownTexts = await cached(withTwin.map(({ id, data, file }) => ({ item: { task: 'markdown', id, data, file }, key: hash(markdownCode, 'markdown', id, required(data), pageParts(file).rest, pageParts(join(DIST, mdPath(id).slice(1))).rest) })));
	const markdown = new Map(withTwin.map(({ id }, n) => [id, markdownTexts[n]]));
	/** Link targets of a page, sorted, each once: pages without their language prefix, files as written. */
	const targetsOf = new Map();
	const linkTargetsOf = (id) => {
		if (!targetsOf.has(id)) targetsOf.set(id, [...new Set(markdown.get(id).links.map((path) => (isFile(path) ? path : bareId(idFromLink(path)))))].sort());
		return targetsOf.get(id);
	};
	/** What the languages of a page must share, as strings, computed once per page. */
	const json = (value) => JSON.stringify(value ?? null);
	const shared = new Map(pages.map(({ id, data }) => [id, {
		lastVerified: json(data.lastVerified),
		effectiveDate: json(data.effectiveDate),
		// The page title in one language is an alias in the other, so compare the whole set of names.
		names: data.aliases ? json([data.title, ...data.aliases].map(String).sort()) : null,
		sources: json(data.sources?.map((s) => s.url)),
	}]));
	for (const { id, data } of present) {
		const out = [];
		own.set(id, out);
		const failHere = (page, message) => out.push(`${page}: ${message}`);
		const text = markdown.get(id);

		// 1. Pairing, 7. Bundles
		if (!llmsTxt.get(localeOf(id)).includes(SITE + mdPath(id))) failHere(id, `Markdown twin not listed in ${llmsPath(localeOf(id))}`);
		if (!listedTwins.has(SITE + mdPath(id))) failHere(id, 'page not listed in index.json');
		for (const set of ['full', 'small']) {
			for (const t of [data.description, data.caveat]) {
				if (!inBundle(localeOf(id), set, normalize(String(t)))) failHere(id, `answer or caveat missing from ${bundlePath(localeOf(id), set)}`);
			}
		}

		// 2. Clean Markdown
		out.push(...text.unclean);

		// The answer under the title is one short sentence: LOCALES gives each language's limit
		// (English 110, Chinese 70, Japanese 70, Korean 90 characters).
		const maxAnswer = localeOf(id).maxDescription;
		// On a page about one thing (a character, a chapter), the answer line does not repeat the game's
		// name: the reader is on that game's wiki (root AGENTS.md, Content contract).
		{
			const loc = localeOf(id);
			const bare = loc.dir && id.startsWith(loc.dir + '/') ? id.slice(loc.dir.length + 1) : id;
			const home = byId.get(loc.dir || 'index')?.data;
			if (home && /^(characters|kibo)\/(?!elements|work|riding)./.test(bare)) {
				const names = [home.title, ...(home.aliases ?? [])].map((n) => String(n).replace(/\s*(wiki|위키)$/i, '')).filter((n) => n.length >= 3);
				const hit = names.find((n) => String(data.description).includes(n));
				if (hit) failHere(id, `the answer line repeats the game's name (${hit}); the page is about one thing of the game`);
			}
		}
		if (String(data.description).length > maxAnswer) failHere(id, `description is ${String(data.description).length} characters; the limit is ${maxAnswer}`);

		// 3. First 5,000 characters of the Markdown twin.
		out.push(...text.late);

		// 6. Language parity
		const mine = localeOf(id);
		// Links stay inside the page's language and never lead to a page that language lacks.
		for (const path of text.links.filter((path) => !isFile(path))) {
			if (localeOf(idFromLink(path)) !== mine) failHere(id, `link ${path} leaves the page's language`);
			else if (isPending(bareId(idFromLink(path)), mine)) failHere(id, `link ${path} leads to a page ${mine.label} does not have yet (records/pending.json)`);
			else if (!ids.has(idFromLink(path))) failHere(id, `link ${path} leads to no page`);
		}
		for (const other of LOCALES) {
			if (other === mine) continue;
			const otherId = idInLocale(id, other);
			if (!ids.has(otherId)) {
				// Reported once, above, for each English page a language lacks.
				continue;
			}
			const here = shared.get(id);
			const there = shared.get(otherId);
			if (here.lastVerified !== there.lastVerified) failHere(id, `lastVerified differs from ${otherId}`);
			if (here.effectiveDate !== there.effectiveDate) failHere(id, `effectiveDate differs from ${otherId}`);
			if ((here.names === null) !== (there.names === null)) failHere(id, `aliases present in only one of ${id} and ${otherId}`);
			else if (here.names !== there.names) failHere(id, `title and aliases do not name the same set as ${otherId}`);
			if (here.sources !== there.sources) failHere(id, `source URLs differ from ${otherId}`);
			// The twin of a page in another language; a missing one stops the run, as it did before.
			const otherText = markdown.get(otherId);
			if (text.code !== otherText.code) failHere(id, `code blocks differ from ${otherId}`);
			if (text.headings !== otherText.headings) failHere(id, `number of headings differs from ${otherId}`);
			// The same link targets, except links to pages that either language lacks.
			const lacking = (bare) => isPending(bare, mine) || isPending(bare, other);
			const targets = (pageId) => linkTargetsOf(pageId).filter((t) => !lacking(t));
			const a = targets(id);
			const b = targets(otherId);
			if (json(a) !== json(b)) {
				failHere(id, `link targets differ from ${otherId}: only here ${a.filter((t) => !b.includes(t)).join(' ') || '-'}; only there ${b.filter((t) => !a.includes(t)).join(' ') || '-'}`);
			}
		}

		const { rest, sidebar, twin } = parts.get(id);
		work.push({
			item: { task: 'page', id, data, split: Boolean(sidebar) },
			key: hash(pageCode, 'page', id, data, rest, sidebars.get(sidebar).key, twin),
			sidebar,
		});
		if (isCommunity(id)) {
			const sources = (data.sources || []).map((s) => s.url);
			work.push({ item: { task: 'community', id, sources }, key: hash(communityCode, 'community', id, sources, rest) });
		}
	}
	work.push({ item: { task: 'notFound' }, key: hash(pageCode, 'notFound', readFileSync(join(DIST, '404.html'))) });

	// A page whose article an extractor may take the sidebar into is kept under its sidebar too:
	// its first key then holds that alone.
	const keyWith = (w) => hash(w.key, w.sidebar);
	const needsSidebar = (w) => Boolean(w.sidebar) && cache.has(w.key) && cache.get(w.key).sidebar === true;
	// The first time a sidebar is seen, the three shortest pages that carry it are checked with it:
	// there an extractor is most likely to take in what is around the article.
	const again = new Set();
	const carriers = new Map();
	for (const w of work) {
		if (!w.sidebar) continue;
		if (!carriers.has(w.sidebar)) carriers.set(w.sidebar, []);
		carriers.get(w.sidebar).push(w);
	}
	for (const [sidebar, list] of carriers) {
		const key = hash(pageCode, 'seen', sidebar);
		if (cache.has(key)) {
			cache.get(key);
			continue;
		}
		for (const w of list.sort((a, b) => markdown.get(a.item.id).length - markdown.get(b.item.id).length).slice(0, 3)) again.add(w);
		cache.set(key, true);
	}
	const keyOf = (w) => (needsSidebar(w) ? keyWith(w) : w.key);
	const todo = work.filter((w) => again.has(w) || !cache.has(keyOf(w)));
	for (const { item } of todo) if (item.task === 'page') item.prose = open.todo.get(htmlPath(item.id).slice(1))?.page;
	const results = await runPool(new URL(import.meta.url), 'check-dist', todo.map((w) => w.item));
	const fresh = new Map(todo.map((w, n) => [w, results[n]]));
	for (const [w, { units, own, ...result }] of fresh) {
		if (units) open.add(w.item.prose.path, units);
		if (w.item.task === 'page' && own !== hash(sidebars.get(w.sidebar).text)) throw new Error(`${w.item.id}: its sidebar's text is not what scripts/check-pool.mjs reads`);
		if (result.sidebar) {
			cache.set(w.key, { sidebar: true });
			cache.set(keyWith(w), result);
		} else cache.set(w.key, result);
		fresh.set(w, result);
	}
	/** Page id -> result of its checks, with its sidebar; of the checks of the community section. */
	const pageResults = new Map();
	const communityResults = new Map();
	const resultOf = new Map(work.map((w) => [w, fresh.get(w) ?? cache.get(keyOf(w))]));
	for (const [w, result] of resultOf) {
		if (w.item.task === 'page') pageResults.set(w.item.id, { ...result, sidebar: w.sidebar });
		else if (w.item.task === 'community') communityResults.set(w.item.id, result);
	}

	// What a page's own check leaves to this one.
	// 3. First 5,000 characters of the HTML: what is required comes `to` characters in and the
	// sidebar's text; where that is too far, or not known, the page itself is read.
	const far = work.filter((w) => w.item.task === 'page').filter(({ item: { id } }) => {
		const { to, sidebar } = pageResults.get(id);
		return to === null || to + sidebars.get(sidebar).text.length > LIMIT;
	});
	const farResults = await runPool(new URL(import.meta.url), 'check-dist', far.map(({ item: { id, data } }) => ({ task: 'headText', id, data })));
	const headTextOf = new Map(far.map(({ item }, n) => [item.id, farResults[n].failures]));

	// The home page reaches every page of its language in at most two steps: it links the
	// page itself, or an index page that links it, each within the first 5,000 characters
	// an extractor returns. A page that neither lists is one an agent cannot find.
	const linksOf = (list) => new Set(list.flatMap((id) => pageResults.get(id)?.links ?? []));
	const checkReach = (id) => {
		const mine = ofLocale.get(localeOf(id)).filter((other) => other !== id);
		const linked = linksOf([id]);
		const fromIndexes = linksOf(mine.filter((other) => linked.has(htmlPath(other))));
		return mine
			.map(htmlPath)
			.filter((path) => !linked.has(path) && !fromIndexes.has(path))
			.map((path) => `${id}: ${path} is linked neither from the home page nor from an index page it links, within the first ${LIMIT} extracted characters`);
	};
	const FINDERS = {
		[HEAD_TEXT.find]: (id) => headTextOf.get(id) ?? [],
		[REACH.find]: checkReach,
		[COMMUNITY.find]: (id) => communityResults.get(id).failures,
	};
	const heads = new Map();
	for (const [{ item }, result] of resultOf) {
		if (item.task === 'page') {
			failures.push(...own.get(item.id), ...result.failures.flatMap((f) => (typeof f === 'string' ? [f] : FINDERS[f.find](item.id))));
			heads.set(item.id, result.head);
		} else if (item.task !== 'community') failures.push(...result.failures);
	}

	// 8. llms.txt: what an agent must know before it answers, the bundles and the other
	// languages all come within the first 5,000 characters, ahead of the page list.
	for (const locale of LOCALES) {
		const name = llmsPath(locale);
		const head = llmsTxt.get(locale).slice(0, LIMIT);
		for (const note of LLMS_NOTES[locale.lang].notes) {
			if (!head.includes(note)) fail(name, `a note is not within the first ${LIMIT} characters`);
		}
		const links = [
			...['full', 'small'].map((set) => bundlePath(locale, set)),
			'/index.json',
			...LOCALES.filter((other) => other !== locale).map(llmsPath),
		];
		for (const link of links) {
			if (!head.includes(`${SITE}${link}`)) fail(name, `link to ${link} is not within the first ${LIMIT} characters`);
		}
		const listed = pages.filter((p) => localeOf(p.id) === locale);
		const beyond = listed.filter((p) => !head.includes(SITE + mdPath(p.id))).length;
		if (beyond) console.warn(`note: ${name} lists ${beyond} of ${listed.length} pages beyond its first ${LIMIT} characters`);
	}

	// 10. robots.txt names the sitemap and states how the content may be used.
	const robots = existsSync(join(DIST, 'robots.txt')) ? read('robots.txt') : '';
	if (!robots.includes(`Sitemap: ${SITE}/sitemap-index.xml`)) fail('robots.txt', 'missing or without the sitemap');
	if (!/^Content-Signal: /m.test(robots)) fail('robots.txt', 'no Content-Signal line');

	// 12. Prose ledger: text the site writes itself, read once by a reader.
	await checkProse(fail, DIST, open);

	checkFound(DIST, pages, fail, { heads });
	cache.save();
	console.log(`note: ${work.length - todo.length} of ${work.length} page checks came from the cache (node_modules/.cache/check-dist/; CHECK_CACHE=0 runs them all)`);

	if (failures.length) {
		console.error(`FAIL: ${failures.filter((f) => !f.startsWith('    ')).length} problem(s) in ${pages.length} pages\n`);
		for (const f of failures) console.error('- ' + f);
		process.exit(1);
	}
	console.log(`PASS: ${pages.length} pages, each with a Markdown twin; all checks passed.`);
}

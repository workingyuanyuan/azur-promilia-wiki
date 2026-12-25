// The checks of check-dist.mjs that parse a built page's HTML, one function per kind of work.
// They run in the threads of check-pool.mjs, and check-dist.mjs keeps their results under a hash of
// what they read and of the code they run (codeHash), so only what a page's own check needs belongs
// here: a check that compares pages, or reads llms.txt or the index, goes in check-dist.mjs. A file
// read here that is not in the key of its result would leave a stale verdict.

import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { createRequire } from 'node:module';
import { SITE, BASE, LOCALES, localeOf, bareId, idInLocale, htmlPath, mdPath, llmsPath, withBase } from '../src/lib/site.mjs';
import { headFacts } from './check-found.mjs';
import { checkHeaderAndOutputs, checkSelfReference, checkOpening, checkFootnotes, checkCommunity } from './check-page-text.mjs';
import { bodyOf } from '../src/lib/content-index.mjs';
import { hash, sidebarText, sidebarUnread, readTo } from './check-pool.mjs';

const DIST = fileURLToPath(new URL('../dist/', import.meta.url));
export const LIMIT = 5000;
// The top-level sidebar groups, in order, by the id of their first page (astro.config.mjs).
const SECTIONS = ['characters', 'kibo', 'systems', 'community'];

/** Marks in a page's problems for those that check-dist.mjs finds, since they need more than the page. */
export const HEAD_TEXT = { find: 'head text' };
export const REACH = { find: 'reach' };
export const COMMUNITY = { find: 'community' };

/** Text the skin draws with CSS `content`, which may not be in the text of a page (check 5). */
export const DECORATION = [
	['footnote back-link glyph', /↩/],
	// Add a pattern here for every piece of text the skin draws with CSS `content`.
	['four-point star before a section name or the site name', /\u2726/],
];

const read = (path) => readFileSync(join(DIST, path), 'utf8');
export const fileOf = (id) => (htmlPath(id) + 'index.html').slice(1);
export const isHome = (id) => id === 'index' || LOCALES.some((l) => l.dir === id);
export const isCommunity = (id) => /^community(\/|$)/.test(bareId(id));
export const normalize = (text) => text.replace(/\s+/g, ' ').trim();

/** Fenced code blocks of a Markdown string, as trimmed strings. */
function codeBlocks(markdown) {
	return [...markdown.matchAll(/^```[^\n]*\n([\s\S]*?)^```/gm)].map((m) => m[1].trim());
}
/** ATX headings of a Markdown string outside code blocks, as `level text`. */
function headings(markdown) {
	const withoutCode = markdown.replace(/^```[^\n]*\n[\s\S]*?^```/gm, '');
	return [...withoutCode.matchAll(/^(#{1,6}) (.+)$/gm)].map((m) => `${m[1].length} ${m[2].trim()}`);
}

// jsdom, Readability and Turndown load only where a page is parsed: a run whose pages are all
// cached does without them.
const require = createRequire(import.meta.url);
let parser;
const loadParser = () => {
	if (!parser) {
		const TurndownService = require('turndown');
		parser = {
			JSDOM: require('jsdom').JSDOM,
			Readability: require('@mozilla/readability').Readability,
			turndown: new TurndownService({ headingStyle: 'atx', codeBlockStyle: 'fenced' }),
		};
	}
	return parser;
};
// A JSDOM window holds its whole document until it is closed and the event loop has turned;
// the checks run out of memory unless each page's windows are closed and the loop yields
// before the next page (scripts/check-pool.mjs yields).
const openWindows = [];
const jsdom = (html, options) => {
	const dom = new (loadParser().JSDOM)(html, options);
	openWindows.push(dom.window);
	return dom;
};
const closeWindows = () => {
	while (openWindows.length) openWindows.pop().close();
};

/**
 * The checks of one page that parse its HTML. They read the page's HTML and Markdown twin and its
 * frontmatter: the cache key covers exactly these, less the sidebar, of which only the text is
 * read, by `HEAD_TEXT` and by the patterns of DECORATION.
 * `split`: whether the page has a sidebar that its key leaves out (pageParts). `prose`: the page as
 * the prose ledger knows it, when `rawUnits` is to read its units as well, from the same parse.
 *
 * Returns the problems, in order, with a mark where check-dist.mjs puts those it finds from
 * the whole site; the <head> facts for check-found; `to` and `own`, how far into its text the
 * answer, scope and caveat come (readTo); `links`, the site's pages linked within the first 5,000
 * characters an extractor returns; and `sidebar`, true when what the extractor keeps can depend on
 * the sidebar.
 */
export function checkPageHtml({ id, data, split, prose }, rawUnits) {
	const out = [];
	const fail = (page, message) => out.push(`${page}: ${message}`);
	const { Readability, turndown } = loadParser();
	const md = read(mdPath(id).slice(1));
	const html = read(fileOf(id));
	const dom = jsdom(html, { url: SITE + htmlPath(id) });
	const doc = dom.window.document;
	const head = headFacts(doc.head);
	// Read first: the checks below change the document.
	const units = prose && rawUnits(doc, prose);

	// 1. Pairing
	const alternate = doc.querySelector('link[rel="alternate"][type="text/markdown"]');
	if (alternate?.getAttribute('href') !== SITE + mdPath(id)) fail(id, 'missing or wrong <link rel="alternate" type="text/markdown">');
	if (!doc.querySelector(`main a[href="${withBase(mdPath(id))}"]`)) fail(id, 'no visible link to the Markdown twin inside <main>');
	if (!doc.querySelector('script[type="application/ld+json"]')) fail(id, 'missing JSON-LD');

	// 7. The pointer for agents
	const note = doc.querySelector('main .agent-note');
	if (!note?.textContent.includes(SITE + mdPath(id)) || !note.textContent.includes(SITE + llmsPath(localeOf(id)))) fail(id, 'missing hidden pointer to the Markdown twin and the page list');
	if (note && (note.hasAttribute('hidden') || note.getAttribute('aria-hidden') === 'true' || note.getAttribute('style'))) {
		fail(id, 'the pointer for agents must be hidden by CSS class only, or extractors drop it');
	}

	// 3. First 5,000 characters of the HTML.
	// Readability changes the document it reads: it reads a copy made before anything is removed.
	const pristine = doc.cloneNode(true);
	// Worst case for HTML: a fetch tool that keeps the whole body, navigation included.
	for (const el of doc.querySelectorAll('script, style, template, svg')) el.remove();
	const reached = readTo(doc, required(data).map(([, text]) => text), split);
	out.push(HEAD_TEXT);

	// 4. Equivalence, on the article that a readability-style extractor keeps.
	const reader = new Readability(pristine);
	const article = reader.parse();
	const mainEl = doc.querySelector('main');
	const extracted = turndown.turndown(mainEl.innerHTML);
	const mdBody = md.slice(md.indexOf('\n---\n') + 5);
	const wantHeadings = headings(mdBody).map((h) => normalize(h.replace(/`/g, '')));
	const gotHeadings = headings(extracted)
		.filter((h) => !h.startsWith('1 '))
		.map((h) => normalize(h.replace(/\\/g, '').replace(/`/g, '')));
	if (JSON.stringify(wantHeadings) !== JSON.stringify(gotHeadings)) {
		fail(id, `headings differ between HTML and Markdown twin\n    md:   ${wantHeadings.join(' | ')}\n    html: ${gotHeadings.join(' | ')}`);
	}
	// The same headings on the article a readability-style extractor keeps: a heading it
	// drops leaves the rows below it under the previous heading (Starlight's anchor label as
	// link text did this to short headings; src/lib/anchor-label.mjs moves it to aria-label).
	const kept = turndown.turndown(article?.content ?? '');
	const keptHeadings = article ? headings(kept)
		.filter((h) => !h.startsWith('1 '))
		.map((h) => normalize(h.replace(/\\/g, '').replace(/`/g, ''))) : [];
	if (JSON.stringify(wantHeadings) !== JSON.stringify(keptHeadings)) {
		fail(id, `a readability-style extractor drops headings\n    md:   ${wantHeadings.join(' | ')}\n    kept: ${keptHeadings.join(' | ')}`);
	}
	const wantCode = codeBlocks(mdBody).map(normalize);
	const gotCode = [...mainEl.querySelectorAll('pre')].map((pre) => {
		const lines = [...pre.querySelectorAll('.ec-line')];
		const text = lines.length ? lines.map((l) => l.textContent).join('\n') : pre.textContent;
		return normalize(text);
	});
	if (JSON.stringify(wantCode) !== JSON.stringify(gotCode)) {
		fail(id, `code blocks differ between HTML (${gotCode.length}) and Markdown twin (${wantCode.length})`);
		for (let i = 0; i < Math.max(wantCode.length, gotCode.length); i++) {
			if (wantCode[i] !== gotCode[i]) {
				out.push(`    block ${i + 1}\n      md:   ${wantCode[i]}\n      html: ${gotCode[i]}`);
				break;
			}
		}
	}
	if (!article || !normalize(article.textContent).includes(normalize(String(data.description)))) {
		fail(id, 'a readability-style extractor does not keep the answer');
	}
	if (article && !article.textContent.includes(SITE + mdPath(id))) {
		fail(id, 'a readability-style extractor does not keep the pointer to the Markdown twin');
	}

	if (isHome(id)) {
		// A game wiki's home page shows an official key visual of the game (root AGENTS.md, Visible page).
		if (!/<img[^>]+src="[^"]*\/art\/key-visual\.webp"/.test(html)) fail(id, 'the home page shows no key visual (/art/key-visual.webp)');
		// A game wiki's home page says in its answer line what the game is: its name and when it came out,
		// not a list of what the site holds (root AGENTS.md, Content contract).
		{
			const game = String(data.title).replace(/\s*(wiki|위키)$/i, '');
			if (!String(data.description).includes(game) || !/\d{4}-\d{2}-\d{2}/.test(String(data.description)))
				fail(id, `the home page's description does not say what ${game} is (its name and its release date)`);
		}
		out.push(REACH);
	}

	// Header, page notes and page text (scripts/check-page-text.mjs): the header links the
	// sections in the sidebar's order, the page notes link the twin, llms.txt and index.json,
	// and no text in <main> is about the site or the page.
	checkHeaderAndOutputs(doc, id, fail, {
		sections: SECTIONS.map((s) => withBase(htmlPath(idInLocale(s, localeOf(id))))),
		outputs: [withBase(mdPath(id)), withBase(llmsPath(localeOf(id))), withBase('/index.json')],
	});
	checkSelfReference(doc, id, fail);
	checkOpening(doc, id, fail);
	checkFootnotes(doc, id, fail, (data.sources || []).map((s) => s.url.replace(/\/$/, '')));
	if (isCommunity(id)) out.push(COMMUNITY);

	// 5. No decoration leak into extracted text.
	const visible = normalize(doc.body.textContent);
	for (const [name, pattern] of DECORATION) {
		if (pattern.test(visible)) fail(id, `decoration leaked into page text: ${name}`);
	}
	// The skin draws a star before each section heading. It may not be typed into one.
	for (const h of doc.querySelectorAll('main h1, main h2, main h3')) {
		if (/^[\u2726\u2727\u2605\u2606]/.test(h.textContent.trim())) fail(id, `decoration typed into a heading: ${h.textContent.trim().slice(0, 40)}`);
	}

	const sidebar = split && !sidebarUnread(reader, doc);
	closeWindows();
	const linked = [...kept.slice(0, LIMIT).matchAll(/\(([^()]*)\)/g)].map(([, to]) => sitePath(to)).filter(Boolean);
	return { failures: out, head, ...reached, links: [...new Set(linked)], ...(sidebar ? { sidebar } : {}), ...(units ? { units } : {}) };
}

/** The path below the site's address that a link leads to, or null when it leaves the site. */
function sitePath(href) {
	if (href.startsWith(SITE + '/')) return href.slice(SITE.length);
	return href.startsWith(BASE + '/') ? href.slice(BASE.length) : null;
}

/** Prose of a Markdown body: code blocks removed. */
const proseOf = (body) => body.replace(/^```[^\n]*\n[\s\S]*?^```/gm, '');

/**
 * What the checks read of a page's Markdown: the source below its frontmatter (`file`) and the twin.
 * Returns the problems of check 2 and of check 3 on the twin; `links`, the internal link paths of the
 * source outside code, in order; `code` and `headings`, a hash of the twin's fenced code blocks and
 * the number of its headings, to compare with the other languages.
 */
export function readMarkdown({ id, data, file }) {
	const md = read(mdPath(id).slice(1));
	const body = bodyOf(readFileSync(file, 'utf8'));
	const unclean = [];
	const mdProse = proseOf(md).replace(/`[^`\n]*`/g, '');
	if (/<[A-Z][A-Za-z]*[\s/>]/.test(mdProse)) unclean.push(`${id}: JSX component tag in Markdown twin`);
	if (/^import\s.+from\s/m.test(mdProse)) unclean.push(`${id}: MDX import in Markdown twin`);
	if (/^:::/m.test(mdProse)) unclean.push(`${id}: \`:::\` directive in Markdown twin`);
	const mdHead = normalize(md.slice(0, LIMIT));
	return {
		unclean,
		late: required(data).filter(([, text]) => !mdHead.includes(text)).map(([name]) => `${id}: ${name} not within the first ${LIMIT} characters of the Markdown twin`),
		links: [...proseOf(body).matchAll(/\]\((\/[^)\s#]*)/g)].map((m) => m[1]),
		code: hash(codeBlocks(md)),
		headings: headings(md).length,
		length: md.length,
	};
}

/** The community section: every judgment links its source or names one its h2 section linked. It has a
 * key of its own, because its rules change more often than the others and few pages are under it. */
export function checkCommunityPage({ id, sources }) {
	const out = [];
	const doc = jsdom(read(fileOf(id)), { url: SITE + htmlPath(id) }).window.document;
	for (const el of doc.querySelectorAll('script, style, template, svg')) el.remove();
	checkCommunity(doc, id, (page, message) => out.push(`${page}: ${message}`), sources.map((url) => url.replace(/\/$/, '')));
	closeWindows();
	return { failures: out };
}

/** What the first 5,000 characters of a page must hold (check 3). */
export const required = (data) => [
	['answer', data.description],
	['scope', data.appliesTo],
	['caveat', data.caveat],
].map(([name, text]) => [name, normalize(String(text))]);

/** Check 3 on the HTML, for a page where readTo does not settle it: the first characters of the whole body. */
export function checkHeadText({ id, data }) {
	const doc = jsdom(read(fileOf(id)), { url: SITE + htmlPath(id) }).window.document;
	for (const el of doc.querySelectorAll('script, style, template, svg')) el.remove();
	const bodyHead = normalize(doc.body.textContent).slice(0, LIMIT);
	closeWindows();
	return { failures: required(data).filter(([, text]) => !bodyHead.includes(text)).map(([name]) => `${id}: ${name} not within the first ${LIMIT} characters of the full HTML text`) };
}

/** The text of a sidebar (pageParts). */
export const readSidebar = ({ sidebar }) => sidebarText(loadParser().JSDOM, sidebar);

// A Starlight English fallback at the address of a pending page is not a page of its language:
// noindex, no hreflang, no JSON-LD, not searched.
export function checkFallback({ file }) {
	const out = [];
	const head = jsdom(read(file)).window.document;
	if (head.querySelector('meta[name="robots"]')?.getAttribute('content') !== 'noindex') out.push(`${file}: fallback page without <meta name="robots" content="noindex">`);
	if (head.querySelector('link[hreflang]')) out.push(`${file}: fallback page with hreflang links`);
	if (head.querySelector('script[type="application/ld+json"]')) out.push(`${file}: fallback page with JSON-LD`);
	if (head.querySelector('[data-pagefind-body]')) out.push(`${file}: fallback page in the site search`);
	closeWindows();
	return { failures: out };
}

// 9. A wrong URL is not a dead end: the 404 page links each language's home and page list.
export function checkNotFound() {
	const out = [];
	const notFound = jsdom(read('404.html')).window.document;
	for (const locale of LOCALES) {
		for (const href of [locale.dir ? `/${locale.dir}/` : '/', llmsPath(locale)].map(withBase)) {
			if (!notFound.querySelector(`main a[href="${href}"]`)) out.push(`404.html: no link to ${href}`);
		}
	}
	closeWindows();
	return { failures: out };
}

/** What a thread of check-dist.mjs runs, by the name of the work. */
export const TASKS = { page: checkPageHtml, markdown: readMarkdown, community: checkCommunityPage, headText: checkHeadText, sidebar: readSidebar, fallback: checkFallback, notFound: checkNotFound };

// The Kibo part of the sidebar: the lookup tables in a fixed order, then one link per Kibo
// page in the order of records/launch.json `kibo` (by element, then slug; pipeline/build_launch.py),
// else of records/kibo.json. Read by astro.config.mjs.
import { readFileSync, existsSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

const records = fileURLToPath(new URL('../../records/kibo.json', import.meta.url));
const launch = fileURLToPath(new URL('../../records/launch.json', import.meta.url));
const docs = new URL('../content/docs/kibo/', import.meta.url);

/** Slugs of the lookup tables under /kibo/, in sidebar order. */
export const KIBO_TABLES = ['work', 'riding', 'elements'];

const launchKibo = existsSync(launch) ? JSON.parse(readFileSync(launch, 'utf8')).kibo : null;
const all = launchKibo
	? Object.keys(launchKibo).map((slug) => ({ slug }))
	: existsSync(records)
		? JSON.parse(readFileSync(records, 'utf8'))
		: [];

/** `{ slug }` of every Kibo that has a page. */
export const KIBO = all.filter((k) => existsSync(fileURLToPath(new URL(`${k.slug}.md`, docs))));

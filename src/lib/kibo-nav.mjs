// The Kibo part of the sidebar: the lookup tables in a fixed order, then one link per Kibo
// page in the order of records/launch.json `kibo` (by element, then slug; pipeline/build_launch.py).
// Read by astro.config.mjs.
import { readFileSync, existsSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

const launch = fileURLToPath(new URL('../../records/launch.json', import.meta.url));
const docs = new URL('../content/docs/kibo/', import.meta.url);

/** Slugs of the lookup tables under /kibo/, in sidebar order. */
export const KIBO_TABLES = ['work', 'riding', 'elements'];

const all = Object.keys(JSON.parse(readFileSync(launch, 'utf8')).kibo).map((slug) => ({ slug }));

/** `{ slug }` of every Kibo that has a page. */
export const KIBO = all.filter((k) => existsSync(fileURLToPath(new URL(`${k.slug}.md`, docs))));

// Copies the DuckDB engine from node_modules to public/duckdb, so that the lab and the NusaBI report share one file
// and nothing is loaded from another domain.
import { copyFile, mkdir } from 'node:fs/promises';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const site = join(dirname(fileURLToPath(import.meta.url)), '..');
const from = join(site, 'node_modules', '@duckdb', 'duckdb-wasm', 'dist');
const to = join(site, 'public', 'duckdb');

await mkdir(to, { recursive: true });
for (const file of ['duckdb-eh.wasm', 'duckdb-browser-eh.worker.js']) await copyFile(join(from, file), join(to, file));

import type { AsyncDuckDB, AsyncDuckDBConnection } from '@duckdb/duckdb-wasm';
import lab from '@/data/lab.json';

export const { rules, faults, month } = lab;
const tables = lab.tables as unknown as Record<string, { file: string; columns: Record<string, string>; rows: number }>;
export const rowCount = Object.values(tables).reduce((sum, t) => sum + t.rows, 0);
export const tableNames = Object.keys(tables);

const WASM_BYTES = 35_913_747;

export interface RuleResult {
  id: string;
  name: string;
  owner: string;
  why: string;
  failed: number;
  sample: Array<Record<string, string>>;
}

let ready: Promise<AsyncDuckDBConnection> | undefined;

async function start(onProgress: (share: number) => void): Promise<AsyncDuckDBConnection> {
  const duckdb = await import('@duckdb/duckdb-wasm');
  const response = await fetch('/duckdb/duckdb-eh.wasm');
  if (!response.ok || !response.body) throw new Error(`The database engine did not load (HTTP ${response.status}).`);
  const reader = response.body.getReader();
  const chunks: BlobPart[] = [];
  for (let loaded = 0; ; ) {
    const { done, value } = await reader.read();
    if (done) break;
    chunks.push(value as BlobPart);
    loaded += value.byteLength;
    onProgress(Math.min(0.95, loaded / WASM_BYTES));
  }
  const db: AsyncDuckDB = new duckdb.AsyncDuckDB(new duckdb.VoidLogger(), new Worker('/duckdb/duckdb-browser-eh.worker.js'));
  await db.instantiate(URL.createObjectURL(new Blob(chunks, { type: 'application/wasm' })));
  const con = await db.connect();
  await con.query('SET autoinstall_known_extensions = false; SET autoload_known_extensions = false');
  await con.query('CREATE SCHEMA silver; CREATE SCHEMA gold');
  await Promise.all(
    Object.entries(tables).map(async ([name, table]) => {
      const csv = await fetch(`/lab/${table.file}`);
      if (!csv.ok) throw new Error(`${table.file} did not load (HTTP ${csv.status}).`);
      await db.registerFileText(table.file, await csv.text());
      const columns = Object.entries(table.columns).map(([column, type]) => `'${column}': '${type}'`);
      await con.query(`CREATE TABLE ${name} AS SELECT * FROM read_csv('${table.file}', header = true, columns = {${columns.join(', ')}})`);
    }),
  );
  onProgress(1);
  return con;
}

export function open(onProgress: (share: number) => void): Promise<AsyncDuckDBConnection> {
  ready ??= start(onProgress).catch((error: unknown) => {
    ready = undefined;
    throw error;
  });
  return ready;
}

/** Damages the tables inside a transaction, runs every rule, and puts the tables back. */
export async function check(sql: string): Promise<{ results: RuleResult[]; ms: number }> {
  const con = await open(() => undefined);
  const begin = performance.now();
  await con.query('BEGIN');
  try {
    if (sql.trim()) await con.query(sql);
    const results: RuleResult[] = [];
    for (const rule of rules) {
      const failed = Number((await con.query(`SELECT COUNT(*)::INTEGER AS n FROM (${rule.sql})`)).toArray()[0]?.n ?? 0);
      // DuckDB turns the sample into text, so dates and decimals look the way they do in the database
      const sample = failed ? (await con.query(`SELECT COLUMNS(*)::VARCHAR FROM (${rule.sql}) LIMIT 3`)).toArray().map((row) => row.toJSON() as Record<string, string>) : [];
      results.push({ id: rule.id, name: rule.name, owner: rule.owner, why: rule.why, failed, sample });
    }
    return { results, ms: performance.now() - begin };
  } finally {
    await con.query('ROLLBACK');
  }
}

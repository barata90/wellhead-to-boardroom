import { readFileSync } from "node:fs";
import { SQLiteDatabaseClient } from "@abaplint/database-sqlite";

/** Give the transpiled ABAP a database: empty for unit tests, or a filled file named in W2B_DB. */
export async function setup(abap, schemas, insert) {
  const db = new SQLiteDatabaseClient({ trace: false });
  abap.context.databaseConnections["DEFAULT"] = db;
  const file = process.env.W2B_DB;
  if (file) {
    await db.connect(readFileSync(file));
    return;
  }
  await db.connect();
  await db.execute(schemas.sqlite);
  await db.execute(insert);
}

/**
 * Run the ABAP classes on a filled database, outside SAP.
 *
 *   node tools/run_in_node.mjs schema build/empty.sqlite     tables and CDS views, no rows
 *   W2B_DB=build/filled.sqlite node tools/run_in_node.mjs run build/after.sqlite build/abap.json
 */
import { mkdirSync, writeFileSync } from "node:fs";
import { dirname } from "node:path";
import "../output/init.mjs";

const abap = globalThis.abap;
const [mode, target, report] = process.argv.slice(2);
const db = abap.context.databaseConnections["DEFAULT"];
mkdirSync(dirname(target), { recursive: true });

const text = (value, length) => new abap.types.Character(length).set(value);
const date = (value) => new abap.types.Date().set(value);
const create = async (name) => new abap.Classes[name]().constructor_({});
/** ABAP table or structure to plain JavaScript. */
const plain = (value) => {
  if (value instanceof abap.types.Table || typeof value.array === "function") return value.array().map(plain);
  const inner = value.get();
  if (inner !== null && typeof inner === "object") return Object.fromEntries(Object.entries(inner).map(([k, v]) => [k, plain(v)]));
  return typeof inner === "string" ? inner.trimEnd() : inner;
};

if (mode === "run") {
  const out = {};

  const totals = await create("ZCL_W2B_CONTROL_TOTALS");
  out.controlTotals = [];
  for (const year of ["2025", "2026"]) {
    for (const method of ["journal", "purchase_history"]) {
      const rows = await totals[method]({ iv_gjahr: text(year, 4) });
      await totals.save({ it_totals: rows });
      out.controlTotals.push(...plain(rows));
    }
  }

  // the question the BAdI asks, on the day the story's order was written
  const { lifnr, promised, need_by, key_date } = JSON.parse(process.env.W2B_ORDER);
  const check = await create("ZCL_W2B_NEED_BY_CHECK");
  out.needByCheck = plain(await check.check({ iv_lifnr: text(lifnr, 10), iv_promised: date(promised), iv_need_by: date(need_by), iv_key_date: date(key_date) }));

  const spares = await create("ZCL_W2B_LATE_SPARES");
  out.lateSpares = {};
  for (const day of ["20260226", "20261130"]) {
    out.lateSpares[day] = plain(await spares.read({ iv_werks: text("2100", 4), iv_key_date: date(day) }));
  }
  writeFileSync(report, JSON.stringify(out));
}
writeFileSync(target, db.export());

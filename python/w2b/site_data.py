"""Puts the computed evidence where the site reads it. The site contains no number that is typed by hand.

    python -m w2b.site_data
"""
from __future__ import annotations

import json
import shutil

import yaml

from w2b import measures, nusabi
from w2b.contract import MODEL_DATA, ROOT, load
from w2b.story import lake
from w2b.world import SEAL

SITE = ROOT / "site"
DATA = SITE / "src" / "data"
MONTH = "2026-11"


def dump(name: str, content) -> None:
    DATA.mkdir(parents=True, exist_ok=True)
    (DATA / name).write_text(json.dumps(content, separators=(",", ":"), ensure_ascii=False) + "\n")


def values(c, con) -> dict:
    """Every measure by month and site, from the DAX engine, plus pay from SQL for the HR view."""
    out: dict = {k["name"]: {"month": {}, "site": {}} for k in c.kpis if not k.get("confidential")}
    for name, grain, *rest in json.loads((ROOT / "evidence" / "dax_nusabi.json").read_text()):
        if rest[-1] is None or name not in out:
            continue
        value = float(f"{rest[-1]:.7g}")
        if grain == "month" and rest[0] <= MONTH:
            out[name]["month"][rest[0]] = value
        elif grain == "month_site" and rest[0] <= MONTH and rest[1]:
            out[name]["site"].setdefault(rest[1], {})[rest[0]] = value
    pay = {k: v for k, v in measures.compute(con, c).items() if k[0] == "Average base salary"}
    out["Average base salary"] = {"month": {k[2]: round(v) for k, v in pay.items() if k[1] == "month" and k[2] <= MONTH}, "site": {}}
    for k, v in pay.items():
        if k[1] == "month_site" and k[2] <= MONTH:
            out["Average base salary"]["site"].setdefault(k[3], {})[k[2]] = round(v)
    ordered = lambda series: dict(sorted(series.items()))
    return {name: {"month": ordered(v["month"]), "site": {site: ordered(s) for site, s in sorted(v["site"].items())}} for name, v in out.items()}


def lab(con) -> None:
    """One month of the lakehouse as CSV, small enough to load in a browser, and the rules that guard it."""
    target = SITE / "public" / "lab"
    shutil.rmtree(target, ignore_errors=True)
    target.mkdir(parents=True)
    tables = {
        "silver.journal": f"SELECT company_code, fiscal_year, document_no, line_no, posting_date, gl_account, cost_center, debit_credit, amount_local, currency_local, amount_usd FROM silver.journal WHERE posting_date >= '{MONTH}-01'",
        "silver.gl_account": "SELECT * FROM silver.gl_account",
        "silver.cost_center": "SELECT cost_center, cost_center_name FROM silver.cost_center",
        "silver.production": f"SELECT prod_date, plant, product, volume, boe_per_unit, flared_mmscf FROM silver.production WHERE prod_date >= '{MONTH}-01'",
        "silver.hse_hours": "SELECT plant, workforce, month_start, hours FROM silver.hse_hours",
        "silver.hse_event": f"SELECT incident_no, event_date, plant, event_type FROM silver.hse_event WHERE event_date >= '{MONTH}-01'",
        "gold.fact_po_line": f"SELECT po_no, po_item, po_date, promised_date, received_date, is_open FROM gold.fact_po_line WHERE promised_date >= '{MONTH}-01'",
        "gold.dim_date": f"SELECT date, year, month_start FROM gold.dim_date WHERE date >= '{MONTH}-01'",
        "silver.control_total": f"SELECT org_unit AS company_code, row_count, debit_local FROM silver.control_total WHERE object = 'JOURNAL_ITEM' AND fiscal_year = {MONTH[:4]} AND CAST(period AS INTEGER) = {int(MONTH[5:])}",
    }
    schema = {}
    for name, sql in tables.items():
        file = name.split(".")[1] + ".csv"
        schema[name] = {"file": file, "columns": {r[0]: r[1] for r in con.execute(f"DESCRIBE {sql}").fetchall()}, "rows": con.execute(f"SELECT COUNT(*) FROM ({sql})").fetchone()[0]}
        con.execute(f"COPY ({sql} ORDER BY ALL) TO '{target / file}' (HEADER)")
    as_of = con.execute("SELECT MAX(posting_date) FROM silver.journal").fetchone()[0]
    rules = [{**{k: r[k] for k in ("id", "name", "owner", "why")}, "sql": " ".join(r["sql"].replace(":as_of", f"DATE '{as_of}'").split())} for r in yaml.safe_load((ROOT / "quality" / "rules.yml").read_text())["rules"] if r["severity"] == "block"]
    # After the rules comes nb_50_reconcile. This is the same comparison, for the one month that the lab holds.
    rules.append({"id": "SAP", "name": "Ledger totals agree with SAP", "owner": "Data platform",
                  "why": "SAP counts its own rows and adds up its own debits. The lakehouse has to reproduce both, to the cent.",
                  "sql": "SELECT company_code, COUNT(j.line_no) - MAX(t.row_count) AS row_difference, COALESCE(SUM(j.amount_local) FILTER (j.debit_credit = 'S'), 0) - MAX(t.debit_local) AS debit_difference "
                         "FROM silver.control_total t LEFT JOIN silver.journal j USING (company_code) GROUP BY company_code HAVING row_difference <> 0 OR debit_difference <> 0"})
    dump("lab.json", {"month": MONTH, "tables": schema, "rules": rules, "faults": yaml.safe_load((ROOT / "quality" / "faults.yml").read_text())["faults"]})


def report(c) -> None:
    """The NusaBI report with its data. Pay is left out of the public copy."""
    import duckdb

    target = SITE / "public" / "report" / "data"
    shutil.rmtree(target, ignore_errors=True)
    target.mkdir(parents=True)
    con = duckdb.connect()
    for t in c.tables.values():
        columns = ", ".join(f'"{col.name}"' for col in t.columns.values() if not col.confidential)
        con.execute(f"COPY (SELECT {columns} FROM '{MODEL_DATA}/{t.name}.parquet') TO '{target}/{nusabi.slug(t.name)}.parquet' (FORMAT parquet, COMPRESSION snappy)")
    (target / "report.json").write_text(nusabi.report(c))


def main() -> None:
    c, con = load(), lake()
    story = json.loads((ROOT / "evidence" / "story.json").read_text())
    dump("story.json", story)
    dump("trace.json", json.loads((ROOT / "evidence" / "trace.json").read_text()))
    dump("values.json", values(c, con))
    open_lines = con.execute("""
        SELECT r.po_no AS po, r.po_item AS item, s.supplier, m.material, l.site, strftime(r.need_by_date, '%Y-%m-%d') AS need_by, strftime(r.promised_date, '%Y-%m-%d') AS promised, ROUND(r.chance_on_time, 4) AS chance
        FROM gold.fact_spare_risk r JOIN gold.dim_supplier s USING (supplier_id) JOIN gold.dim_material m USING (material_id) JOIN gold.dim_site l USING (site_id)
        ORDER BY chance_on_time, need_by_date""").fetchdf()
    dump("open_lines.json", open_lines.to_dict("records"))
    dump("dates.json", {k: str(getattr(SEAL, k)) for k in ("last_spare_used", "leak_alarm", "rental_from")})
    dump("roles.json", [{"role": name, "about": r["about"], "hidden": r["hide"]} for name, r in c.roles.items()])
    dump("kpis.json", [{k: kpi.get(k) for k in ("name", "folder", "owner", "format", "better", "definition", "rule", "source", "dax", "confidential", "semi_additive")} for kpi in c.kpis])
    lab(con)
    report(c)
    size = lambda folder: sum(p.stat().st_size for p in folder.rglob("*") if p.is_file()) / 1024
    print(f"src/data {size(DATA):,.0f} KB, lab {size(SITE / 'public' / 'lab'):,.0f} KB, report data {size(SITE / 'public' / 'report' / 'data'):,.0f} KB")


if __name__ == "__main__":
    main()

"""Reads kpi/model.yml and kpi/catalog.yml, the only place where tables and measures are defined.

    python -m w2b.contract         # writes everything that is generated from the contract
    python -m w2b.contract --check # fails when a generated file is out of date (used by CI)
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
LAKE = ROOT / "data" / "lake" / "gold"
MODEL_DATA = ROOT / "data" / "model"

FORMATS = {  # name: (Power BI format string, NusaBI format)
    "usd": ("$#,0;-$#,0;$#,0", {"kind": "currency", "currency": "USD", "compact": True}),
    "usd2": ("$#,0.00;-$#,0.00;$#,0.00", {"kind": "currency", "currency": "USD", "decimals": 2}),
    "percent": ("0.0%", {"kind": "percent", "decimals": 1}),
    "percent0": ("0%", {"kind": "percent", "decimals": 0}),
    "number": ("#,0", {"kind": "number", "decimals": 0}),
    "number1": ("#,0.0", {"kind": "number", "decimals": 1}),
    "number2": ("#,0.00", {"kind": "number", "decimals": 2}),
}


@dataclass
class Column:
    name: str
    source: str
    type: str
    key: bool = False
    hidden: bool = False
    confidential: bool = False
    sort: str | None = None
    format: str | None = None


@dataclass
class Table:
    name: str
    source: str
    about: str
    columns: dict[str, Column]
    hierarchies: dict[str, list[str]] = field(default_factory=dict)
    date_column: str | None = None


@dataclass(frozen=True)
class Link:
    many_table: str
    many_column: str
    one_table: str
    one_column: str
    active: bool


@dataclass
class Contract:
    tables: dict[str, Table]
    links: list[Link]
    roles: dict[str, dict]
    components: dict[str, dict]
    kpis: list[dict]


def load() -> Contract:
    model = yaml.safe_load((ROOT / "kpi" / "model.yml").read_text())
    catalog = yaml.safe_load((ROOT / "kpi" / "catalog.yml").read_text())
    tables = {}
    for name, t in model["tables"].items():
        columns = {}
        for label, (source, kind, *options) in t["columns"].items():
            named = dict(o.split("=", 1) for o in options if "=" in o)
            columns[label] = Column(label, source, kind, "key" in options, "hidden" in options, "confidential" in options, named.get("sort"), named.get("format"))
        tables[name] = Table(name, t["source"], t["about"], columns, t.get("hierarchies", {}), t.get("date_column"))
    links = []
    for text in model["relationships"]:
        m = re.fullmatch(r"(.+)\[(.+)\] -> (.+)\[(.+)\]( \(inactive\))?", text)
        links.append(Link(m[1], m[2], m[3], m[4], m[5] is None))
    return Contract(tables, links, model["roles"], catalog["components"], catalog["kpis"])


# ---- SQL -------------------------------------------------------------------------------------------------

def component_sql(c: Contract, name: str) -> str:
    """One additive component by month and site. Plain SQL that runs in T-SQL, Spark, DuckDB and Snowflake."""
    k = c.components[name]
    where = k.get("where", "")
    account = "\nJOIN gold.dim_account a ON a.gl_account = f.gl_account" if "a." in where else ""
    return (f"SELECT d.month_start, f.site_id, {k['value']} AS value\nFROM gold.{k['table']} f\n"
            f"JOIN gold.dim_date d ON d.date = f.{k['date']}{account}\n" + (f"WHERE {where}\n" if where else "") + "GROUP BY d.month_start, f.site_id")


def names_in(expression: str, c: Contract) -> list[str]:
    return [n for n in re.findall(r"[a-z_0-9]+", expression) if n in c.components]


def summed(expression: str, c: Contract, zero: bool = False) -> str:
    """'produced_boe + deferred_boe' becomes a sum of sums. A missing part counts as nothing, a missing whole stays null."""
    many = len(names_in(expression, c)) > 1 or zero
    return re.sub(r"[a-z_][a-z_0-9]*", lambda m: (f"COALESCE(SUM({m[0]}), 0)" if many else f"SUM({m[0]})") if m[0] in c.components else m[0], expression)


def kpi_expression(k: dict, c: Contract) -> str | None:
    """SQL over the wide component view, correct at any roll-up. None when the KPI needs its own check query."""
    if "derived" in k:
        if "/" in k["derived"]:
            top, bottom = k["derived"].rsplit("/", 1)
            return f"({summed(top, c)}) / NULLIF({summed(bottom, c)}, 0)"
        return summed(k["derived"], c)
    if "num" not in k:
        return None
    top = summed(k["num"], c, k.get("zero", False))
    return f"1.0 * ({top}) / NULLIF({summed(k['den'], c)}, 0)" if "den" in k else top


def reporting_views(c: Contract) -> dict[str, str]:
    """The T-SQL the warehouse uses for paginated reports, and the independent check on the DAX."""
    parts = "\n\nUNION ALL\n\n".join(component_sql(c, n).replace("SELECT d.month_start", f"SELECT '{n}' AS component, d.month_start", 1) for n in c.components)
    wide = ",\n       ".join(f"SUM(CASE WHEN component = '{n}' THEN value END) AS {n}" for n in c.components)
    rows = []
    for k in c.kpis:
        e = kpi_expression(k, c)
        if e and not k.get("confidential") and not k.get("semi_additive"):
            rows.append(f"    ('{k['folder']}', '{k['name']}', '{k['format']}', CAST({e} AS FLOAT))")
    note = "-- Generated from kpi/catalog.yml by `python -m w2b.contract`. Change the catalog, not this file.\n"
    return {
        "Views/component_month_site.sql": f"""{note}-- Every additive building block by month and site.
CREATE VIEW [rpt].[component_month_site] AS
{parts};
GO
""",
        "Views/component_wide.sql": f"""{note}CREATE VIEW [rpt].[component_wide] AS
SELECT month_start, site_id,
       {wide}
FROM rpt.component_month_site
GROUP BY month_start, site_id;
GO
""",
        "Functions/kpi_for_period.sql": f"""{note}-- One row per KPI and site for a period, plus the total of the sites the reader may see: row-level security on
-- the gold tables applies before anything is added up. Ratios divide two sums and never average averages.
CREATE FUNCTION [rpt].[kpi_for_period] (@from DATE, @to DATE)
RETURNS TABLE AS RETURN
SELECT COALESCE(t.site_id, 'ALL') AS site_id, v.folder, v.kpi, v.format, v.value
FROM (SELECT site_id, {", ".join(f"SUM({n}) AS {n}" for n in c.components)}
      FROM rpt.component_wide WHERE month_start BETWEEN @from AND @to
      GROUP BY GROUPING SETS ((site_id), ())) t
CROSS APPLY (VALUES
{_unsum("," + chr(10), rows)}
) v (folder, kpi, format, value);
GO
"""}


def publish_procedures() -> dict[str, str]:
    """Two T-SQL procedures that copy gold from the lakehouse, written out from the table definitions."""
    folder = ROOT / "microsoft-fabric" / "workspace" / "W2B_Warehouse.Warehouse" / "gold" / "Tables"
    stage, dims, facts = [], [], []
    for path in sorted(folder.glob("*.sql")):
        text, table = path.read_text(), path.stem
        names = re.findall(r"^    \[(\w+)\]", text, flags=re.M)
        listed = ", ".join(f"[{n}]" for n in names)
        if table.startswith("dim_"):
            key = re.search(r"PRIMARY KEY NONCLUSTERED \((\w+)\)", text)[1]
            changes = ", ".join(f"t.[{n}] = s.[{n}]" for n in names if n != key)
            stage.append(f"    SELECT {listed} INTO #{table} FROM W2B_Lakehouse.gold.{table};")
            dims.append(f"""        UPDATE t SET {changes}
        FROM gold.{table} t JOIN #{table} s ON s.[{key}] = t.[{key}];
        INSERT INTO gold.{table} ({listed})
        SELECT {listed} FROM #{table} s WHERE NOT EXISTS (SELECT 1 FROM gold.{table} t WHERE t.[{key}] = s.[{key}]);""")
        elif table != "fact_journal":
            facts.append(f"""        DELETE FROM gold.{table};
        INSERT INTO gold.{table} ({listed})
        SELECT {listed} FROM W2B_Lakehouse.gold.{table};""")
    wrap = lambda name, about, body, before="": f"""-- Generated from the table definitions by `python -m w2b.contract`.
{about}
CREATE PROCEDURE [ops].[{name}] @run_id VARCHAR(40) AS
BEGIN
    SET NOCOUNT ON;
    DECLARE @message VARCHAR(1000);
{before}    BEGIN TRY
        BEGIN TRANSACTION;

{body}

        COMMIT TRANSACTION;
        INSERT INTO ops.publish_log VALUES (@run_id, '{name}', 'Success', NULL, NULL, SYSUTCDATETIME());
    END TRY
    BEGIN CATCH
        IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
        SET @message = LEFT(ERROR_MESSAGE(), 1000);
        INSERT INTO ops.publish_log VALUES (@run_id, '{name}', 'Failed', 0, @message, SYSUTCDATETIME());
        THROW;
    END CATCH;
END;
GO
"""
    return {
        "publish_dimensions.sql": wrap("publish_dimensions", "-- Changed rows are updated and new rows added. A supplier deleted in SAP stays, because old orders still point to it.", "\n\n".join(dims),
                                       "\n    -- Read the lakehouse first, so the transaction below stays short.\n" + "\n".join(stage) + "\n\n"),
        "publish_facts.sql": wrap("publish_facts", "-- Small facts are replaced as a whole, all in one transaction, so two reports never disagree about the same morning.", "\n\n".join(facts))}


def _unsum(sep: str, rows: list[str]) -> str:
    # inside kpi_for_period the sums are already taken, so SUM(x) becomes t.x
    return sep.join(re.sub(r"SUM\(([a-z_0-9]+)\)", r"t.\1", r) for r in rows)


# ---- files -------------------------------------------------------------------------------------------------

def as_column(col: Column) -> dict:
    out = vars(col).copy()
    code = out.pop("format")
    return out | ({"format": FORMATS[code][0]} if code else {})


def as_json(c: Contract) -> str:
    """The contract in one JSON file, read by the C# model builder and by the site."""
    return json.dumps({
        "tables": [{"name": t.name, "source": t.source, "about": t.about, "dateColumn": t.date_column, "hierarchies": t.hierarchies,
                    "columns": [as_column(col) for col in t.columns.values()]} for t in c.tables.values()],
        "relationships": [vars(link) for link in c.links],
        "roles": [{"name": n, **r} for n, r in c.roles.items()],
        "kpis": [{**{k: v for k, v in kpi.items()}, "formatString": FORMATS[kpi["format"]][0], "sql": kpi_expression(kpi, c)} for kpi in c.kpis],
        "components": {n: {**v, "sql": component_sql(c, n)} for n, v in c.components.items()},
    }, indent=1, ensure_ascii=False) + "\n"


def catalog_page(c: Contract) -> str:
    out = ["# KPI catalog", "", "Generated from [`kpi/catalog.yml`](../kpi/catalog.yml). The definition, the DAX and the independent SQL check come from the same entry,",
           "so the page cannot drift away from the model.", ""]
    for folder in dict.fromkeys(k["folder"] for k in c.kpis):
        out += [f"## {folder}", ""]
        for k in (k for k in c.kpis if k["folder"] == folder):
            out += [f"### {k['name']}", "", k["definition"], "", f"- **Rule:** {k['rule']}", f"- **Owner:** {k['owner']}", f"- **Source:** {k['source']}"]
            if k.get("confidential"):
                out += ["- **Access:** HR business partners only (object-level security)"]
            out += ["", "```dax", f"{k['name']} =", k["dax"], "```", ""]
            e = kpi_expression(k, c)
            if e:
                out += ["```sql", e, "```", ""]
    return "\n".join(out)


def outputs(c: Contract) -> dict[Path, str]:
    from w2b import nusabi, pbir

    return {
        ROOT / "kpi" / "contract.json": as_json(c),
        ROOT / "docs" / "kpi-catalog.md": catalog_page(c),
        **{ROOT / "microsoft-fabric" / "workspace" / "W2B_Warehouse.Warehouse" / "rpt" / k: v for k, v in reporting_views(c).items()},
        **{ROOT / "microsoft-fabric" / "workspace" / "W2B_Warehouse.Warehouse" / "ops" / "StoredProcedures" / k: v for k, v in publish_procedures().items()},
        ROOT / "nusabi" / "sambuk-energy.nusabi.json": nusabi.report(c),
        **{ROOT / "power-bi" / k: v for k, v in pbir.files().items()},
    }


def export_model(c: Contract) -> None:
    """Gold tables under their report names, one Parquet file each, for NusaBI and the site."""
    import duckdb

    MODEL_DATA.mkdir(parents=True, exist_ok=True)
    kinds = {"date": "DATE", "int": "INTEGER", "decimal": "DOUBLE", "bool": "BOOLEAN", "text": "VARCHAR"}
    con = duckdb.connect()
    for t in c.tables.values():
        cols = ", ".join(f'CAST("{col.source}" AS {kinds[col.type]}) AS "{col.name}"' for col in t.columns.values())
        con.execute(f"COPY (SELECT {cols} FROM '{LAKE}/{t.source}.parquet' ORDER BY ALL) TO '{MODEL_DATA}/{t.name}.parquet' (FORMAT parquet, COMPRESSION zstd)")


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--check", action="store_true")
    a = p.parse_args()
    c = load()
    stale = []
    for path, text in outputs(c).items():
        if a.check:
            if not path.exists() or path.read_text() != text:
                stale.append(path.relative_to(ROOT))
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
    if a.check:
        print("out of date: " + ", ".join(map(str, stale)) if stale else "generated files match the contract")
        return int(bool(stale))
    export_model(c)
    print(f"{len(c.tables)} tables, {len(c.links)} relationships, {len(c.kpis)} measures, {len(c.roles)} roles")
    return 0


if __name__ == "__main__":
    sys.exit(main())

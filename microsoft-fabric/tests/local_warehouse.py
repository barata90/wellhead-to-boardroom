"""Runs the Fabric Warehouse project on SQL Server 2022, unchanged except for one thing: the words NOT ENFORCED
are removed. Fabric only declares keys and trusts them; here SQL Server checks every one on every row.

    docker run -d -p 14333:1433 -e ACCEPT_EULA=Y -e MSSQL_SA_PASSWORD=... mcr.microsoft.com/mssql/server:2022-latest
"""
from __future__ import annotations

import os
import re
from datetime import date, datetime
from pathlib import Path

import pandas as pd
import pymssql

ROOT = Path(__file__).resolve().parents[2]
PROJECT = ROOT / "microsoft-fabric" / "workspace" / "W2B_Warehouse.Warehouse"
LAKE = ROOT / "data" / "lake"
HOST = os.environ.get("MSSQL_HOST", "localhost")
PORT = int(os.environ.get("MSSQL_PORT", "14333"))
PASSWORD = os.environ.get("MSSQL_SA_PASSWORD", "Local-Test-Only-2026!")


def connect(database: str = "master", user: str = "sa", password: str = PASSWORD, autocommit: bool = True):
    return pymssql.connect(server=HOST, port=PORT, user=user, password=password, database=database, autocommit=autocommit, login_timeout=10, timeout=300, charset="UTF-8")


def run_file(connection, path: Path) -> None:
    text = path.read_text().replace(" NOT ENFORCED", "")
    with connection.cursor() as cursor:
        for batch in re.split(r"^GO\s*$", text, flags=re.M):
            if re.sub(r"--.*", "", batch).strip():
                cursor.execute(batch)


def tables_first(folder: str) -> list[Path]:
    return sorted((PROJECT / folder / "Tables").glob("*.sql"))  # dim_ sorts before fact_, so foreign keys find their target


def columns_of(connection, table: str) -> list[str]:
    with connection.cursor() as cursor:
        cursor.execute("SELECT name FROM sys.columns WHERE object_id = OBJECT_ID(%s) ORDER BY column_id", (f"gold.{table}",))
        return [r[0] for r in cursor.fetchall()]


def plain(value):
    """The driver's bulk copy wants None and datetime, not NaN, Timestamp or date."""
    if pd.isna(value):
        return None
    if isinstance(value, pd.Timestamp):
        return value.to_pydatetime()
    if isinstance(value, date) and not isinstance(value, datetime):
        return datetime(value.year, value.month, value.day)
    return value.item() if hasattr(value, "item") else value


def copy_in(connection, table: str) -> int:
    names = columns_of(connection, table)
    df = pd.read_parquet(LAKE / "gold" / f"{table}.parquet")[names]
    rows = [tuple(map(plain, row)) for row in df.itertuples(index=False, name=None)]
    connection.bulk_copy(f"gold.{table}", rows)
    return len(rows)


def build() -> None:
    """Two databases, as in Fabric: the lakehouse with the pipeline's output and the warehouse filled from it."""
    with connect() as master, master.cursor() as cursor:
        for db in ("W2B_Warehouse", "W2B_Lakehouse"):
            cursor.execute(f"IF DB_ID('{db}') IS NOT NULL BEGIN ALTER DATABASE {db} SET SINGLE_USER WITH ROLLBACK IMMEDIATE; DROP DATABASE {db}; END; CREATE DATABASE {db}")
    with connect("W2B_Lakehouse") as lakehouse:
        run_file(lakehouse, PROJECT / "gold" / "gold.sql")
        for path in tables_first("gold"):
            run_file(lakehouse, path)
            copy_in(lakehouse, path.stem)
    with connect("W2B_Warehouse") as warehouse, warehouse.cursor() as cursor:
        for schema in ("gold", "ops", "rpt", "security"):
            run_file(warehouse, PROJECT / schema / f"{schema}.sql")
        for schema in ("security", "ops", "gold"):
            for path in tables_first(schema):
                run_file(warehouse, path)
        totals = pd.read_parquet(LAKE / "silver" / "control_total.parquet").query("object == 'JOURNAL_ITEM'")
        warehouse.bulk_copy("ops.control_total", [(r.org_unit, str(r.fiscal_year), r.period, int(r.row_count), r.debit_usd) for r in totals.itertuples()])
        for name in ("rpt/Views/component_month_site.sql", "rpt/Views/component_wide.sql", "rpt/Functions/kpi_for_period.sql",
                     "ops/StoredProcedures/publish_dimensions.sql", "ops/StoredProcedures/publish_facts.sql", "ops/StoredProcedures/publish_journal.sql",
                     "security/Functions/can_read_site.sql", "security/site_policy.sql", "security/roles.sql", "security/permissions.sql"):
            run_file(warehouse, PROJECT / name)


def publish(run_id: str, start: str = "2025-01-01") -> None:
    """The three calls the pipeline makes after the quality gate, in the same order."""
    with connect("W2B_Warehouse") as warehouse, warehouse.cursor() as cursor:
        cursor.execute("EXEC ops.publish_dimensions @run_id = %s", (run_id,))
        cursor.execute("EXEC ops.publish_facts @run_id = %s", (run_id,))
        cursor.execute("EXEC ops.publish_journal @run_id = %s, @from = %s", (run_id, start))


if __name__ == "__main__":
    build()
    publish("manual")
    with connect("W2B_Warehouse") as c, c.cursor() as cur:
        cur.execute("SELECT kpi, value FROM rpt.kpi_for_period('2026-03-01', '2026-03-31') WHERE site_id = 'ALL'")
        for kpi, value in cur.fetchall():
            print(f"{kpi:40s} {value}")

"""The browser lab: the same rules and faults as the pipeline, on the month of data that the site ships."""
import json

import duckdb
import pyarrow.parquet as pq
import pytest

from conftest import ROOT

LAB = json.loads((ROOT / "site" / "src" / "data" / "lab.json").read_text())


@pytest.fixture
def lab():
    con = duckdb.connect()
    for schema in ("silver", "gold"):
        con.execute(f"CREATE SCHEMA {schema}")
    for name, table in LAB["tables"].items():
        columns = ", ".join(f"'{k}': '{v}'" for k, v in table["columns"].items())
        con.execute(f"CREATE TABLE {name} AS SELECT * FROM read_csv('{ROOT / 'site' / 'public' / 'lab' / table['file']}', header = true, columns = {{{columns}}})")
        assert con.execute(f"SELECT COUNT(*) FROM {name}").fetchone()[0] == table["rows"]
    return con


def broken(con) -> list[str]:
    return [r["id"] for r in LAB["rules"] if con.execute(r["sql"]).fetchone()]


def test_a_healthy_month_passes(lab):
    assert broken(lab) == []


@pytest.mark.parametrize("fault", LAB["faults"], ids=lambda f: f["id"])
def test_each_fault_is_stopped_by_its_rule(lab, fault):
    lab.execute(fault["sql"])
    assert fault["rule"] in broken(lab)


def test_a_change_that_no_rule_sees_is_caught_by_the_control_total(lab):
    """The example that the page offers: every amount of one day 5 % higher. All sums still balance."""
    lab.execute("UPDATE silver.journal SET amount_local = amount_local * 1.05, amount_usd = amount_usd * 1.05 WHERE posting_date = '2026-11-12'")
    assert broken(lab) == ["SAP"]


def test_pay_never_reaches_the_public_site():
    """Average pay by site is shown in the HR example. Pay by job family is not published."""
    for file in (ROOT / "site" / "public" / "report" / "data").glob("*.parquet"):
        assert not [c for c in pq.read_schema(file).names if "salary" in c.lower()], file.name

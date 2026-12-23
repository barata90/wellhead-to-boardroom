"""Breaks the data on purpose and checks that the right rule notices. The SQL is the text the pipeline runs."""
import os
from pathlib import Path

import duckdb
import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
RULES = {r["id"]: r for r in yaml.safe_load((ROOT / "quality" / "rules.yml").read_text())["rules"]}
AS_OF = f"DATE'{os.environ['W2B_AS_OF']}'"

FAULTS = {
    "a batch is delivered twice": ("Q01", "INSERT INTO silver.journal SELECT * FROM silver.journal WHERE posting_date = '2026-11-12'"),
    "one line of a document is lost": ("Q02", "DELETE FROM silver.journal WHERE rowid = (SELECT MIN(rowid) FROM silver.journal WHERE posting_date = '2026-11-12')"),
    "the sign of a day is flipped": ("Q03", "UPDATE silver.journal SET amount_local = -amount_local, amount_usd = -amount_usd WHERE posting_date = '2026-11-12'"),
    "dirhams are read as dollars": ("Q04", "UPDATE silver.journal SET amount_usd = amount_local WHERE currency_local = 'AED' AND posting_date >= '2026-11-01'"),
    "a cost center is missing": ("Q05", "UPDATE silver.journal SET cost_center = 'NEW1' WHERE cost_center IS NOT NULL AND posting_date = '2026-11-12'"),
    "a posting from the future": ("Q06", "UPDATE silver.journal SET posting_date = '2027-01-05' WHERE document_no = (SELECT MIN(document_no) FROM silver.journal)"),
    "a new account without a reporting line": ("Q07", "INSERT INTO silver.gl_account (gl_account, account) VALUES ('65110000', 'Carbon levy')"),
    "one day of production is missing": ("Q08", "DELETE FROM silver.production WHERE prod_date = '2026-11-12'"),
    "flaring in thousand scf": ("Q09", "UPDATE silver.production SET flared_mmscf = flared_mmscf * 1000 WHERE prod_date = '2026-11-12'"),
    "an extra zero in hours worked": ("Q10", "UPDATE silver.hse_hours SET hours = hours * 10 WHERE month_start = '2026-11-01' AND workforce = 'Contractor'"),
    "a receipt before its order": ("Q11", "UPDATE gold.fact_po_line SET received_date = po_date - 3 WHERE po_no = (SELECT MAX(po_no) FROM gold.fact_po_line WHERE NOT is_open)"),
    "the calendar ends too early": ("Q16", "DELETE FROM gold.dim_date WHERE year = 2027"),
}


@pytest.fixture
def copy():
    con = duckdb.connect()
    for schema, tables in {"silver": ["journal", "gl_account", "cost_center", "production", "hse_hours", "meter_reading"], "gold": ["fact_po_line", "dim_date"], "quarantine": ["rejected"]}.items():
        con.execute(f"CREATE SCHEMA {schema}")
        for t in tables:
            con.execute(f"CREATE TABLE {schema}.{t} AS SELECT * FROM '{ROOT}/data/lake/{schema}/{t}.parquet'")
    return con


def failing(con) -> dict[str, int]:
    counts = {i: con.execute(f"SELECT COUNT(*) FROM ({r['sql'].replace(':as_of', AS_OF)})").fetchone()[0] for i, r in RULES.items() if r["severity"] == "block"}
    return {i: n for i, n in counts.items() if n}


def test_clean_data_opens_the_gate(copy):
    assert failing(copy) == {}


@pytest.mark.parametrize("fault", FAULTS)
def test_the_right_rule_closes_the_gate(copy, fault):
    rule, change = FAULTS[fault]
    copy.execute(change)
    assert rule in failing(copy)


def test_every_blocking_rule_has_been_seen_working():
    assert {r for r, _ in FAULTS.values()} == {i for i, r in RULES.items() if r["severity"] == "block"}


def test_every_rule_has_an_owner_and_a_reason():
    assert all(r["owner"] and r["why"].endswith(".") and r["severity"] in ("block", "warn") for r in RULES.values())

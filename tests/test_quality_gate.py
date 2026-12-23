"""Breaks the data on purpose and checks that the right rule notices. The SQL is the text the pipeline runs."""
import os
from pathlib import Path

import duckdb
import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
RULES = {r["id"]: r for r in yaml.safe_load((ROOT / "quality" / "rules.yml").read_text())["rules"]}
AS_OF = f"DATE'{os.environ['W2B_AS_OF']}'"

FAULTS = {f["name"]: (f["rule"], f["sql"]) for f in yaml.safe_load((ROOT / "quality" / "faults.yml").read_text())["faults"]}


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

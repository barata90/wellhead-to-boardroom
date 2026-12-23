"""The partner share: views executed on a local Snowflake emulator, the other statements parsed as Snowflake SQL.

The emulator has no CURRENT_ACCOUNT(), so the test puts the reader's account name in its place. The parser does not
know CREATE ROW ACCESS POLICY; that statement is the one line here that only a real account can check.
"""
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = (ROOT / "snowflake" / "partner_share.sql").read_text()
fakesnow = pytest.importorskip("fakesnow")


def statements() -> list[str]:
    return [s.strip() for s in re.sub(r"--.*", "", SCRIPT).split(";") if s.strip()]


def test_every_statement_is_snowflake_sql():
    import sqlglot

    checked = [s for s in statements() if not s.startswith("CREATE ROW ACCESS POLICY")]
    assert len(checked) == len(statements()) - 1
    for s in checked:
        assert sqlglot.parse_one(s, read="snowflake") is not None


@pytest.fixture
def snow(lake, contract):
    import snowflake.connector
    from w2b import measures

    measures.prepare(lake, contract)
    rows = lake.execute("SELECT month_start, site_id, produced_boe, COALESCE(deferred_boe, 0), CAST(lifting_cost AS DOUBLE), CAST(lifting_budget AS DOUBLE), flared_mmscf FROM wide WHERE produced_boe IS NOT NULL").fetchall()
    with fakesnow.patch():
        con = snowflake.connector.connect()
        cur = con.cursor()
        for s in statements():
            if s.startswith(("CREATE DATABASE", "CREATE SCHEMA", "CREATE TABLE")):
                cur.execute(s)
        values = ", ".join(f"('{m}', '{s}', {p}, {d}, {c}, {b}, {f})" for m, s, p, d, c, b, f in rows)
        cur.execute(f"INSERT INTO W2B.GOLD.MONTHLY_KPI VALUES {values}")
        cur.execute("INSERT INTO W2B.PARTNER.PARTNER_ENTITLEMENT VALUES ('READER1', 'HAZ', 0.4, '2026-01-01', NULL), ('SOMEONE_ELSE', 'RIM', 0.25, '2025-01-01', NULL)")
        for s in statements():
            if s.startswith("CREATE OR REPLACE SECURE VIEW"):
                cur.execute(s.replace("CURRENT_ACCOUNT()", "'READER1'"))
        yield cur


def test_the_partner_sees_its_own_site_from_its_own_start(snow):
    sites, first = snow.execute("SELECT COUNT(DISTINCT SITE_ID), MIN(MONTH_START) FROM W2B.PARTNER.PRODUCTION").fetchone()
    assert sites == 1 and str(first)[:10] == "2026-01-01"
    assert snow.execute("SELECT COUNT(*) FROM W2B.PARTNER.COST WHERE SITE_ID <> 'HAZ'").fetchone()[0] == 0


def test_partner_numbers_match_the_report(snow, lake):
    cost, share, per_boe = snow.execute("SELECT LIFTING_COST, PARTNER_COST, COST_PER_BOE FROM W2B.PARTNER.COST WHERE MONTH_START = '2026-03-01'").fetchone()
    ours = lake.execute("SELECT CAST(lifting_cost AS DOUBLE), produced_boe FROM wide WHERE site_id = 'HAZ' AND month_start = '2026-03-01'").fetchone()
    assert float(cost) == pytest.approx(ours[0]) and float(share) == pytest.approx(.4 * ours[0], abs=.01) and float(per_boe) == pytest.approx(ours[0] / ours[1], rel=1e-6)


def test_the_share_exposes_views_only():
    granted = re.findall(r"GRANT SELECT ON (\w+) ([\w.]+)", SCRIPT)
    assert granted == [("VIEW", "W2B.PARTNER.PRODUCTION"), ("VIEW", "W2B.PARTNER.COST")]

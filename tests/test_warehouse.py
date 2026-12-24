"""The T-SQL layer, executed on SQL Server 2022. Skipped when no server is reachable."""
import json
import math
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "microsoft-fabric" / "tests"))
pymssql = pytest.importorskip("pymssql")
import local_warehouse as wh  # noqa: E402

PEOPLE = {"hazm.manager": ("site_manager", ["HAZ"]), "board.member": ("report_reader", []), "buyer": ("supply_chain", []), "hr.partner": ("hr_business_partner", [])}


@pytest.fixture(scope="module")
def db():
    try:
        wh.connect().close()
    except pymssql.Error:
        pytest.skip("no SQL Server on MSSQL_HOST:MSSQL_PORT")
    wh.build()
    wh.publish("test-run")
    with wh.connect("W2B_Warehouse") as con:
        with con.cursor() as cur:
            for name, (role, sites) in PEOPLE.items():
                cur.execute(f"CREATE USER [{name}] WITHOUT LOGIN; ALTER ROLE {role} ADD MEMBER [{name}]")
                for site in sites:
                    cur.execute("INSERT INTO security.user_site VALUES (%s, %s)", (name, site))
        yield con


def ask(db, sql: str, person: str | None = None) -> list[tuple]:
    with db.cursor() as cur:
        if person:
            cur.execute(f"EXECUTE AS USER = '{person}'")
        try:
            cur.execute(sql)
            return cur.fetchall()
        finally:
            if person:
                cur.execute("REVERT")


def test_declared_keys_hold_on_the_real_data(db):
    keys = ask(db, "SELECT COUNT(*) FROM sys.key_constraints")[0][0] + ask(db, "SELECT COUNT(*) FROM sys.foreign_keys WHERE is_not_trusted = 0")[0][0]
    assert keys == 28  # SQL Server refused none of them


def test_warehouse_equals_dax(db):
    """T-SQL, the third engine, against the DAX values, for every month and site."""
    dax = {tuple(map(str, r[:-1])): r[-1] for r in json.loads((ROOT / "evidence" / "dax_nusabi.json").read_text()) if r[-1] is not None}
    compared = 0
    for (month,) in ask(db, "SELECT DISTINCT year_month FROM gold.dim_date WHERE is_closed_month = 1"):
        for site, _, kpi, _, value in ask(db, f"SELECT * FROM rpt.kpi_for_period('{month}-01', '{month}-01')"):
            key = (kpi, "month", month) if site == "ALL" else (kpi, "month_site", month, site)
            if value is None or key not in dax:
                assert not value, (key, value)
                continue
            assert math.isclose(value, dax[key], rel_tol=1e-9, abs_tol=1e-6), (key, value, dax[key])
            compared += 1
    assert f"{compared:,} of them in SQL Server" in (ROOT / "README.md").read_text()


def test_site_manager_sees_one_site(db):
    assert {r[0] for r in ask(db, "SELECT DISTINCT site_id FROM gold.fact_journal", "hazm.manager")} == {"HAZ"}
    total, site = (ask(db, f"SELECT value FROM rpt.kpi_for_period('2026-03-01', '2026-03-31') WHERE kpi = 'Lifting cost' AND site_id = '{s}'", "hazm.manager")[0][0] for s in ("ALL", "HAZ"))
    assert total == site  # the total is a total of what this person may see
    assert ask(db, "SELECT value FROM rpt.kpi_for_period('2026-03-01', '2026-03-31') WHERE kpi = 'Lifting cost' AND site_id = 'ALL'")[0][0] > total


def test_board_member_cannot_read_pay(db):
    assert ask(db, "SELECT SUM(headcount) FROM gold.fact_workforce", "board.member")[0][0] > 0
    with pytest.raises(pymssql.Error, match="base_salary_usd"):
        ask(db, "SELECT SUM(base_salary_usd) FROM gold.fact_workforce", "board.member")


def test_buyer_cannot_open_people_data_at_all(db):
    assert ask(db, "SELECT COUNT(*) FROM gold.fact_po_line", "buyer")[0][0] > 9000
    with pytest.raises(pymssql.Error, match="fact_workforce"):
        ask(db, "SELECT SUM(headcount) FROM gold.fact_workforce", "buyer")


def test_hr_partner_reads_pay_and_nothing_of_the_ledger(db):
    assert ask(db, "SELECT SUM(base_salary_usd) FROM gold.fact_workforce", "hr.partner")[0][0] > 0
    with pytest.raises(pymssql.Error, match="fact_journal"):
        ask(db, "SELECT COUNT(*) FROM gold.fact_journal", "hr.partner")


def test_publishing_twice_changes_nothing(db):
    count = "SELECT (SELECT COUNT(*) FROM gold.dim_supplier) + (SELECT COUNT(*) FROM gold.fact_po_line) + (SELECT COUNT(*) FROM gold.fact_journal), (SELECT SUM(amount_usd) FROM gold.fact_journal WHERE debit_credit = 'S')"
    before = ask(db, count)
    wh.publish("again")
    assert ask(db, count) == before


def test_a_lost_line_stops_the_publication(db):
    """One journal line goes missing on the way: nothing is published and the old data stays readable."""
    before = ask(db, "SELECT COUNT_BIG(*), SUM(amount_usd) FROM gold.fact_journal")
    with db.cursor() as cur:
        cur.execute("SELECT TOP 1 * INTO #lost FROM W2B_Lakehouse.gold.fact_journal WHERE posting_date >= '2026-11-01' AND debit_credit = 'S'")
        cur.execute("DELETE j FROM W2B_Lakehouse.gold.fact_journal j JOIN #lost l ON l.company_code = j.company_code AND l.document_no = j.document_no AND l.line_no = j.line_no AND l.fiscal_year = j.fiscal_year")
        try:
            with pytest.raises(pymssql.Error, match="differ from the SAP control totals"):
                cur.execute("EXEC ops.publish_journal @run_id = 'lost-line', @from = '2026-11-01'")
        finally:
            cur.execute("INSERT INTO W2B_Lakehouse.gold.fact_journal SELECT * FROM #lost")
    assert ask(db, "SELECT COUNT_BIG(*), SUM(amount_usd) FROM gold.fact_journal") == before
    assert ask(db, "SELECT status, message FROM ops.publish_log WHERE run_id = 'lost-line'") == [("Failed", "1 company code periods differ from the SAP control totals")]

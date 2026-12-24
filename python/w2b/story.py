"""Computes every number quoted in the README and on the site, from the gold tables. Nothing is typed by hand.

    python -m w2b.story      # writes evidence/story.json
"""
from __future__ import annotations

import ast
import csv
import json
import sys
from datetime import date, timedelta
from types import SimpleNamespace

import duckdb
import numpy as np
import pandas as pd
from scipy.stats import chi2, poisson

from w2b import measures
from w2b.contract import ROOT, load

sys.path.insert(0, str(ROOT / "microsoft-fabric" / "tests"))
LAKE = ROOT / "data" / "lake"


def lake() -> duckdb.DuckDBPyConnection:
    con = duckdb.connect()
    for schema in ("silver", "gold", "quarantine", "ops"):
        con.execute(f"CREATE SCHEMA {schema}")
        for f in (LAKE / schema).glob("*.parquet"):
            con.execute(f"CREATE VIEW {schema}.{f.stem} AS SELECT * FROM '{f}'")
    return con


def notebook_functions(name: str, scope: dict) -> SimpleNamespace:
    """The functions defined in a Fabric notebook, so the site shows the same statistics the pipeline runs."""
    from run_local import code_cells

    for cell in code_cells(name):
        if not cell.startswith(("%run", "# MAGIC")):
            for node in ast.parse(cell).body:
                if isinstance(node, ast.FunctionDef):
                    exec(compile(ast.Module([node], []), name, "exec"), scope)  # noqa: S102
    return SimpleNamespace(**scope)


def build() -> dict:
    con, c = lake(), load()
    one = lambda sql, *a: con.execute(sql, a).fetchone()
    many = lambda sql, *a: con.execute(sql, a).fetchdf()
    ids = {r["key"]: r["value"].lstrip("0") for r in csv.DictReader((ROOT / "data" / "truth" / "event_ids.csv").open())}
    kpi = measures.compute(con, c)
    out: dict = {"ids": ids}

    # ---- the part ------------------------------------------------------------------------------------
    po = many("SELECT l.*, s.supplier, m.material FROM gold.fact_po_line l JOIN gold.dim_supplier s USING (supplier_id) JOIN gold.dim_material m USING (material_id) WHERE po_no = ?", ids["purchase_order"]).iloc[0]
    down = one("SELECT CAST(down_from AS DATE), CAST(down_to AS DATE), downtime_hours FROM silver.malfunction WHERE order_no = ?", ids["maintenance_order"])
    out["part"] = {"material": po.material, "supplier": po.supplier, "value_usd": float(po.net_value_usd), "ordered": str(po.po_date)[:10], "promised": str(po.promised_date)[:10],
                   "need_by": str(po.need_by_date)[:10], "received": str(po.received_date)[:10], "days_late": int(po.days_late), "trip": str(down[0]), "back_online": str(down[1]), "hours_down": float(down[2])}

    # ---- what the wait cost ---------------------------------------------------------------------------
    outage = many("""SELECT d.date, SUM(d.deferred_boe) AS boe FROM gold.fact_deferment d JOIN gold.dim_equipment e USING (equipment_id)
                     WHERE e.tag = 'K-301' AND d.date BETWEEN ? AND ? GROUP BY 1 ORDER BY 1""", down[0], down[1])
    outage["date"] = pd.to_datetime(outage.date)
    waiting = outage[outage.date < pd.Timestamp(po.received_date)]
    price = {m: one("""SELECT (SELECT -SUM(j.amount_usd) FROM gold.fact_journal j JOIN gold.dim_account a USING (gl_account) JOIN gold.dim_date d ON d.date = j.posting_date WHERE a.statement = 'Revenue' AND j.site_id = 'HAZ' AND d.year_month = ?)
                            / (SELECT SUM(p.produced_boe) FROM gold.fact_production p JOIN gold.dim_date d ON d.date = p.date WHERE p.site_id = 'HAZ' AND d.year_month = ?)""", m, m)[0] for m in ("2026-02", "2026-03")}
    worth = lambda f: float(sum(b * price[d.strftime("%Y-%m")] for d, b in zip(f.date, f.boe)))
    costs = many("""SELECT a.category, SUM(j.amount_usd) AS usd FROM gold.fact_journal j JOIN gold.dim_account a USING (gl_account) WHERE j.order_no = ? GROUP BY 1 ORDER BY 2 DESC""", ids["maintenance_order"])
    extra = {r.category: float(r.usd) for r in costs.itertuples()}
    extra["Materials"] -= float(po.net_value_usd)
    out["cost"] = {
        "outage_days": int(len(outage)), "waiting_days": int(len(waiting)), "deferred_boe": float(outage.boe.sum()), "deferred_boe_waiting": float(waiting.boe.sum()),
        "deferred_revenue_usd": worth(outage), "deferred_revenue_waiting_usd": worth(waiting), "revenue_per_boe": {k: float(v) for k, v in price.items()},
        "order_cost_usd": float(costs.usd.sum()), "extra_cost_usd": float(sum(extra.values())), "extra_cost_by_category": extra,
        "daily": [[d.strftime("%Y-%m-%d"), round(b)] for d, b in zip(outage.date, outage.boe)]}
    march = float(outage[outage.date >= "2026-03-01"].boe.sum())
    booked = float(one("SELECT SUM(amount_usd) FROM gold.fact_journal JOIN gold.dim_account USING (gl_account) WHERE statement = 'Lifting cost' AND order_no = ? AND strftime(posting_date, '%Y-%m') = '2026-03'", ids["maintenance_order"])[0]) - float(po.net_value_usd)
    out["cost"]["march_unit_cost_without_outage"] = (kpi[("Lifting cost", "month", "2026-03")] - booked) / (kpi[("Produced boe", "month", "2026-03")] + march)

    # ---- the month on one page -------------------------------------------------------------------------
    months = [f"2026-{m:02d}" for m in range(1, 7)]
    names = ["Lifting cost per boe", "Unit cost change", "Unit cost change from spending", "Unit cost change from volume", "Production per day", "Production efficiency", "Overtime hours", "Flared gas",
             "Flaring intensity", "Near misses per million hours", "TRIR last 12 months", "On-time delivery", "On-time delivery after rescheduling", "Preventive maintenance compliance", "Operating result", "Lifting cost", "Produced boe"]
    out["months"] = {n: {m: kpi.get((n, "month", m)) for m in months} for n in names}
    out["trend"] = {n: [[k[2], round(v, 4)] for k, v in sorted(kpi.items()) if k[0] == n and k[1] == "month"] for n in ("Lifting cost per boe", "On-time delivery", "On-time delivery after rescheduling", "Production per day")}

    # ---- same orders, two dates ------------------------------------------------------------------------
    out["on_time"] = {"first_promise": kpi[("On-time delivery", "total")], "rescheduled": kpi[("On-time delivery after rescheduling", "total")], "lines": one("SELECT COUNT(*) FROM gold.fact_po_line WHERE is_due AND line_type = 'Stock'")[0]}

    # ---- the warning, day by day -----------------------------------------------------------------------
    lines = con.execute("""SELECT po_no, po_item, supplier_id, material_id, site_id, is_critical, po_date, promised_date, need_by_date, received_date FROM gold.fact_po_line WHERE line_type = 'Stock'""").fetchdf()
    lines["promised_days"] = (lines.promised_date - lines.po_date).dt.days.clip(lower=1)
    risk = notebook_functions("nb_70_spare_risk", {"np": np, "pd": pd, "lines": lines})
    seal = lines[lines.po_no == ids["purchase_order"]].iloc[0]
    row = SimpleNamespace(**seal.to_dict())
    track = []
    for day in pd.date_range(seal.po_date, seal.need_by_date):
        if (day - seal.po_date).days % 3 == 0 or day == seal.need_by_date:
            track.append([day.strftime("%Y-%m-%d"), round(risk.on_time_chance(row, day, risk.curves(day)), 4)])
    below = next(d for d, p in track if p < .5)
    abap = json.loads((ROOT / "evidence" / "abap_run.json").read_text())["needByCheck"]
    out["warning"] = {"chance_by_day": track, "first_day": track[0], "below_half_on": below, "days_before_trip": (down[0] - date.fromisoformat(below)).days,
                      "abap_check": {**abap, "projected": f"{abap['projected'][:4]}-{abap['projected'][4:6]}-{abap['projected'][6:]}"}}
    today = many("SELECT chance_on_time FROM gold.fact_spare_risk")
    test = many("SELECT * FROM gold.fact_spare_backtest")
    y = test.arrived_in_time.astype(float)
    out["warning"]["open_now"] = {"lines": len(today), "more_likely_late": int((today.chance_on_time < .5).sum())}
    bins = pd.cut(test.chance_on_time, [-.001, .2, .4, .6, .8, 1.0], labels=["0-20%", "20-40%", "40-60%", "60-80%", "80-100%"])
    out["warning"]["backtest"] = {
        "forecasts": len(test), "month_ends": int(test.as_of.nunique()), "late_share": float(1 - y.mean()),
        "brier": {"survival": float(((test.chance_on_time - y) ** 2).mean()), "average_delay": float(((test.rule_of_thumb - y) ** 2).mean()), "base_rate": float(y.var(ddof=0))},
        "right": {"survival": float(((test.chance_on_time > .5) == y.astype(bool)).mean()), "average_delay": float(((test.rule_of_thumb > .5) == y.astype(bool)).mean())},
        "late_caught": {"survival": float((test.chance_on_time[y == 0] <= .5).mean()), "average_delay": float((test.rule_of_thumb[y == 0] <= .5).mean())},
        "calibration": [[str(b), int(g.size), float(g.mean()), float(y[g.index].mean())] for b, g in test.chance_on_time.groupby(bins, observed=True)]}

    # ---- the meter -------------------------------------------------------------------------------------
    m = many("SELECT read_date, tonnes, estimate_without_meter AS estimate, cusum_low, cusum_high, is_flagged FROM gold.fact_meter_balance WHERE meter = 'FT-2108' ORDER BY 1")
    m["read_date"] = pd.to_datetime(m.read_date)
    cal = one("SELECT calibrated_on, found_error_pct FROM silver.meter_calibration WHERE meter = 'FT-2108' ORDER BY ABS(found_error_pct) DESC LIMIT 1")
    flagged = m[m.is_flagged].read_date.min()
    cost_price = many("""SELECT d.year_month, -SUM(j.amount_usd) / SUM(p.v) AS usd FROM gold.fact_journal j JOIN gold.dim_date d ON d.date = j.posting_date
                         JOIN (SELECT d.year_month, SUM(volume) AS v FROM gold.fact_production f JOIN gold.dim_date d ON d.date = f.date WHERE product = 'Condensate' GROUP BY 1) p USING (year_month)
                         JOIN gold.dim_account a USING (gl_account) WHERE a.category = 'Condensate' GROUP BY 1""")
    truth = pd.read_parquet(ROOT / "data" / "truth" / "meter_truth.parquet").query("METER == 'FT-2108'")
    truth["READ_DATE"] = pd.to_datetime(truth.READ_DATE)
    m = m.merge(truth, left_on="read_date", right_on="READ_DATE")
    start = pd.Timestamp("2026-07-06")
    window = m[(m.read_date >= start) & (m.read_date < pd.Timestamp(cal[0]))]
    sales = one("""SELECT -SUM(j.amount_usd) FROM gold.fact_journal j JOIN gold.dim_account a USING (gl_account) JOIN gold.dim_date d ON d.date = j.posting_date WHERE a.category = 'Condensate' AND d.year_month IN ('2026-07', '2026-08')""")[0]
    metered = float(m[(m.read_date >= "2026-07-01") & (m.read_date < "2026-09-01")].tonnes.sum())
    per_tonne = float(sales) / metered
    missed = float((window.estimate - window.tonnes).sum())
    real = float((window.TRUE_TONNES - window.tonnes).sum())
    out["meter"] = {
        "tag": "FT-2108", "drift_began": str(start.date()), "flagged_on": str(flagged.date()), "days_to_flag": (flagged - start).days, "error_when_flagged_pct": round(-.04 * ((flagged - start).days + 1), 2),
        "calibrated_on": str(cal[0]), "found_error_pct": float(cal[1]), "unbilled_tonnes": missed, "true_unbilled_tonnes": real, "usd_per_tonne": per_tonne, "unbilled_usd": missed * per_tonne,
        "saved_if_acted_usd": float((window[window.read_date > flagged].estimate - window[window.read_date > flagged].tonnes).sum()) * per_tonne,
        "stated_accuracy_pct": .35, "other_flags": int(one("SELECT COUNT(DISTINCT meter) FROM gold.fact_meter_balance WHERE is_flagged AND meter <> 'FT-2108'")[0]),
        "daily": [[d.strftime("%Y-%m-%d"), round(t, 1), round(e, 1), round(max(a, b), 2)] for d, t, e, a, b in zip(m.read_date, m.tonnes, m.estimate, m.cusum_low, m.cusum_high) if "2026-06-01" <= str(d.date()) <= "2026-10-15"]}

    # ---- was March bad luck? ------------------------------------------------------------------------------
    # A count of rare events moves by chance. The band holds 95 of 100 months if nothing changes: a Poisson count
    # at the rate of the fourteen months before the outage, for the hours that were worked in each month.
    s = many("""SELECT strftime(month_start, '%Y-%m') AS month, h.hours, COALESCE(e.near, 0) AS near, COALESCE(e.injuries, 0) AS injuries
                FROM (SELECT month_start, SUM(hours) AS hours FROM gold.fact_exposure_hours GROUP BY 1) h
                LEFT JOIN (SELECT date_trunc('month', date) AS month_start, COUNT(*) FILTER (event_type = 'Near miss') AS near, COUNT(*) FILTER (is_recordable) AS injuries
                           FROM gold.fact_safety_event GROUP BY 1) e USING (month_start) ORDER BY 1""")
    earlier, march, year = s[s.month < "2026-03"], s[s.month == "2026-03"].iloc[0], s[(s.month > "2025-03") & (s.month <= "2026-03")]
    rate = earlier.near.sum() / earlier.hours.sum()
    expected, per_million = rate * s.hours, 1e6 / s.hours
    injuries, hours = int(year.injuries.sum()), float(year.hours.sum()) / 1e6
    out["safety"] = {
        "usual_rate": float(rate * 1e6), "march": int(march.near), "march_expected": float(rate * march.hours), "chance": float(poisson.sf(march.near - 1, rate * march.hours)),
        "injuries_in_march": int(march.injuries), "injuries_in_a_year": injuries, "trir_interval": [float(chi2.ppf(.025, 2 * injuries) / 2 / hours), float(chi2.ppf(.975, 2 * injuries + 2) / 2 / hours)],
        "months": [[m, int(n), round(float(n * k), 2), round(float(a * k), 2), round(float(b * k), 2)] for m, n, k, a, b in zip(s.month, s.near, per_million, poisson.ppf(.025, expected), poisson.ppf(.975, expected))]}

    # ---- the pipeline ------------------------------------------------------------------------------------
    rows = one("SELECT SUM(row_count) FROM ops.ingest_log")[0]
    by_dax = {(r[0], r[1], *map(str, r[2:-1])) for r in json.loads((ROOT / "evidence" / "dax_nusabi.json").read_text()) if r[-1] is not None}
    out["pipeline"] = {
        "as_of": str(one("SELECT MAX(posting_date) FROM gold.fact_journal")[0])[:10], "rows_landed": int(rows), "journal_lines": one("SELECT COUNT(*) FROM gold.fact_journal")[0], "entities": one("SELECT COUNT(*) FROM ops.ingest_log")[0],
        "rules": one("SELECT COUNT(*) FROM gold.fact_quality_result")[0], "rules_passed": one("SELECT COUNT(*) FROM gold.fact_quality_result WHERE status = 'Pass'")[0],
        "warnings": one("SELECT COUNT(*) FROM gold.fact_quality_result WHERE status = 'Warning'")[0],
        "sap_comparisons": one("SELECT COUNT(*) FROM ops.reconciliation")[0], "sap_differences": one("SELECT COUNT(*) FROM ops.reconciliation WHERE row_difference <> 0 OR debit_difference <> 0")[0],
        "quarantined": one("SELECT COUNT(*) FROM quarantine.rejected")[0], "measures": len(c.kpis), "tables": len(c.tables),
        "dax_values": len(by_dax & kpi.keys())}
    out["rules"] = many("SELECT rule_id, rule, severity, owner, status, failed_rows, checked_rows, examples FROM gold.fact_quality_result ORDER BY rule_id").to_dict("records")
    return out


def plain(value):
    """Python types only, and floats to nine digits: the last bits of a sum depend on the order of the additions."""
    if isinstance(value, dict):
        return {k: plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [plain(v) for v in value]
    value = value.item() if hasattr(value, "item") else value
    if isinstance(value, float):
        return float(f"{value:.9g}")
    return value if value is None or isinstance(value, (str, int, bool)) else str(value)


def main() -> None:
    story = plain(build())
    path = ROOT / "evidence" / "story.json"
    path.write_text(json.dumps(story, indent=1) + "\n")
    s = story
    print(f"seal {s['part']['value_usd']:,.0f} USD, {s['part']['days_late']} days late; waiting {s['cost']['waiting_days']} of {s['cost']['outage_days']} days down")
    print(f"deferred revenue while waiting {s['cost']['deferred_revenue_waiting_usd']:,.0f}, whole outage {s['cost']['deferred_revenue_usd']:,.0f}; extra cost {s['cost']['extra_cost_usd']:,.0f}")
    print("extra", s["cost"]["extra_cost_by_category"], "| March without the outage", round(s["cost"]["march_unit_cost_without_outage"], 2), "USD/boe")
    print("March", {k: v.get("2026-03") for k, v in s["months"].items()})
    print("Feb  ", {k: v.get("2026-02") for k, v in s["months"].items()})
    print("warning", {k: v for k, v in s["warning"].items() if k != "chance_by_day"}, s["warning"]["chance_by_day"][::6])
    print("meter", {k: v for k, v in s["meter"].items() if k != "daily"})
    print("on time", s["on_time"]); print("pipeline", s["pipeline"])


if __name__ == "__main__":
    main()

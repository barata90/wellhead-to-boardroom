"""Follows a KPI back to its source: the value and the row count at every stop, for every month.

    python -m w2b.trace      # writes evidence/trace.json, read by "Trace any number" on the site
"""
from __future__ import annotations

import json

from w2b.contract import ROOT
from w2b.story import lake

D = ROOT / "data"
LIFTING = "SELECT RACCT FROM '{}/landing/other/gl_reporting_map.parquet' WHERE STATEMENT = 'Lifting cost'".format(D)

# kpi: [(stop, object, SQL returning year_month, rows, value)]
STOPS = {
    "Lifting cost": [
        ("SAP table", "ACDOCA", f"SELECT substr(BUDAT, 1, 4) || '-' || substr(BUDAT, 5, 2), COUNT(*), SUM(KSL) FROM '{D}/sap/ACDOCA.parquet' WHERE RACCT IN ({LIFTING}) GROUP BY 1"),
        ("Delivered through CDS", "ZI_W2B_JournalItem", f"SELECT substr(PostingDate, 1, 4) || '-' || substr(PostingDate, 5, 2), COUNT(*), SUM(AmountInGlobalCurrency) FROM '{D}/landing/sap/journal_item.parquet' WHERE GLAccount IN ({LIFTING}) GROUP BY 1"),
        ("Silver", "silver.journal", "SELECT strftime(posting_date, '%Y-%m'), COUNT(*), SUM(amount_usd) FROM silver.journal JOIN silver.gl_account USING (gl_account) WHERE statement = 'Lifting cost' GROUP BY 1"),
        ("Gold", "gold.fact_journal", "SELECT strftime(posting_date, '%Y-%m'), COUNT(*), SUM(amount_usd) FROM gold.fact_journal JOIN gold.dim_account USING (gl_account) WHERE statement = 'Lifting cost' GROUP BY 1"),
    ],
    "Flared gas": [
        ("Daily report as received", "production_daily", f"SELECT strftime(CAST(PROD_DATE AS DATE), '%Y-%m'), COUNT(*), SUM(FLARED_MMSCF) FROM '{D}/landing/other/production_daily.parquet' GROUP BY 1"),
        ("Silver", "silver.production", "SELECT strftime(prod_date, '%Y-%m'), COUNT(*), SUM(flared_mmscf) FROM silver.production GROUP BY 1"),
        ("Gold", "gold.fact_production", "SELECT strftime(date, '%Y-%m'), COUNT(*), SUM(flared_mmscf) FROM gold.fact_production GROUP BY 1"),
    ],
    "Hours worked": [
        ("Monthly return as received", "hse_hours", f"SELECT strftime(CAST(MONTH AS DATE), '%Y-%m'), COUNT(*), SUM(HOURS) FROM '{D}/landing/other/hse_hours.parquet' GROUP BY 1"),
        ("Silver", "silver.hse_hours", "SELECT strftime(month_start, '%Y-%m'), COUNT(*), SUM(hours) FROM silver.hse_hours GROUP BY 1"),
        ("Gold", "gold.fact_exposure_hours", "SELECT strftime(month_start, '%Y-%m'), COUNT(*), SUM(hours) FROM gold.fact_exposure_hours GROUP BY 1"),
    ],
}


def build() -> dict:
    con = lake()
    dax = {(r[0], r[2]): r[3] for r in json.loads((ROOT / "evidence" / "dax_nusabi.json").read_text()) if r[1] == "month"}
    out = {}
    for kpi, stops in STOPS.items():
        months: dict[str, list] = {}
        for stop, name, sql in stops:
            for month, rows, value in con.execute(sql).fetchall():
                months.setdefault(month, []).append([stop, name, rows, round(float(value or 0), 4)])
        for month, path in months.items():
            path.append(["Measure", f"[{kpi}]", None, round(float(dax[(kpi, month)]), 4)])
            assert abs(path[-1][3] - path[-2][3]) < .01, (kpi, month, path)
        out[kpi] = dict(sorted(months.items()))
    return out


def main() -> None:
    trace = build()
    (ROOT / "evidence" / "trace.json").write_text(json.dumps(trace) + "\n")
    for kpi, month in (("Lifting cost", "2026-08"), ("Lifting cost", "2026-03"), ("Flared gas", "2025-11"), ("Hours worked", "2025-06")):
        print(kpi, month, trace[kpi][month])


if __name__ == "__main__":
    main()

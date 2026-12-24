"""Every KPI computed in plain SQL, independently of the DAX, at any roll-up."""
from __future__ import annotations

from w2b.contract import Contract, component_sql, kpi_expression

GRAINS = {
    "total": [],
    "month": ["d.year_month"],
    "quarter": ["d.quarter"],
    "year": ["d.year"],
    "site": ["site_id"],
    "month_site": ["d.year_month", "site_id"],
}

# KPIs that are not a ratio of two sums. Each is written out here from its definition.
MONTHLY = """
WITH m AS (SELECT month_start {site}, SUM(lifting_cost) AS cost, SUM(produced_boe) AS boe FROM wide GROUP BY ALL),
p AS (SELECT now.*, was.cost AS cost0, was.boe AS boe0 FROM m now JOIN m was ON was.month_start = now.month_start - INTERVAL 1 MONTH {on})
SELECT strftime(month_start, '%Y-%m') AS k {site}, {value} AS v FROM p WHERE cost0 IS NOT NULL
"""
SPECIAL = {
    "unit_cost_change": "cost / NULLIF(boe, 0) - cost0 / NULLIF(boe0, 0)",
    "unit_cost_spend": "(cost - cost0) / NULLIF(boe, 0)",
    "unit_cost_volume": "cost0 / NULLIF(boe, 0) - cost0 / NULLIF(boe0, 0)",
}


def prepare(con, c: Contract) -> None:
    parts = " UNION ALL ".join(f"SELECT '{n}' AS component, * FROM ({component_sql(c, n)})" for n in c.components)
    wide = ", ".join(f"SUM(value) FILTER (component = '{n}') AS {n}" for n in c.components)
    con.execute(f"CREATE OR REPLACE TEMP TABLE wide AS SELECT month_start, site_id, {wide} FROM ({parts}) GROUP BY ALL")


def compute(con, c: Contract) -> dict[tuple, float]:
    """{(kpi, grain, *keys): value} for everything SQL can answer. Blanks are left out."""
    prepare(con, c)
    out = {}
    for k in c.kpis:
        e = kpi_expression(k, c)
        for grain, keys in GRAINS.items():
            if e and k.get("semi_additive") and grain not in ("month", "month_site"):
                # month-end stock: take the last month inside each group, never a sum over months
                by = [key.replace("d.", "") for key in keys]
                part = ", ".join(by) or "1"
                rows = con.execute(f"""
                    WITH w AS (SELECT DISTINCT d.year, d.quarter, d.month_start, wide.* EXCLUDE (month_start) FROM wide JOIN gold.dim_date d ON d.date = wide.month_start WHERE headcount IS NOT NULL)
                    SELECT {''.join(b + ', ' for b in by)} {e} FROM (SELECT * FROM w QUALIFY month_start = MAX(month_start) OVER (PARTITION BY {part})) {'GROUP BY ' + ', '.join(by) if by else ''}""").fetchall()
            elif e:
                rows = con.execute(f"""SELECT {''.join(key + ', ' for key in keys)} {e} FROM wide JOIN gold.dim_date d ON d.date = wide.month_start
                                       {'GROUP BY ' + ', '.join(keys) if keys else ''}""").fetchall()
            else:
                rows = special(con, k["check"], grain)
            for *key, value in rows:
                if value is not None:
                    out[(k["name"], grain, *map(str, key))] = float(value)
    return out


def special(con, check: str, grain: str) -> list[tuple]:
    if check in SPECIAL and grain in ("month", "month_site"):
        site = ", site_id" if grain == "month_site" else ""
        return con.execute(MONTHLY.format(site=site, on="AND was.site_id = now.site_id" if site else "", value=SPECIAL[check])).fetchall()
    if check == "revenue_ytd" and grain in ("month", "month_site"):
        site = ", site_id" if grain == "month_site" else ""
        part = "year(month_start)" + site
        # a site without a posting this month still has a year to date, so the running sum is over all months in the calendar
        return con.execute(f"""
            WITH cal AS (SELECT DISTINCT month_start FROM gold.dim_date WHERE is_closed_month), s AS (SELECT DISTINCT site_id FROM wide WHERE revenue IS NOT NULL),
                 g AS (SELECT cal.month_start{site}, SUM(revenue) AS r FROM cal CROSS JOIN s LEFT JOIN wide USING (month_start, site_id) GROUP BY ALL)
            SELECT strftime(month_start, '%Y-%m'){site}, SUM(r) OVER (PARTITION BY {part} ORDER BY month_start) FROM g""").fetchall()
    if check == "production_per_day":
        keys = [k.replace("site_id", "f.site_id") for k in GRAINS[grain]]
        return con.execute(f"SELECT {''.join(k + ', ' for k in keys)} SUM(produced_boe) / COUNT(DISTINCT f.date) FROM gold.fact_production f JOIN gold.dim_date d ON d.date = f.date"
                           + (" GROUP BY " + ", ".join(keys) if keys else "")).fetchall()
    if check == "trir_12m":
        # the window ends with the last closed month of each group, and it needs hours in all twelve months
        by = [key.replace("d.", "") for key in GRAINS[grain]]
        same_site = "AND w.site_id = e.site_id" if "site_id" in by else ""
        return con.execute(f"""
            WITH s AS (SELECT DISTINCT site_id FROM wide WHERE exposure_hours IS NOT NULL),
                 e AS (SELECT {''.join(b + ', ' for b in by)} MAX(month_start) AS last FROM gold.dim_date CROSS JOIN s WHERE is_closed_month {'GROUP BY ' + ', '.join(by) if by else ''})
            SELECT {''.join('e.' + b + ', ' for b in by)} 1e6 * SUM(COALESCE(w.recordables, 0)) / SUM(w.exposure_hours)
            FROM e JOIN wide w ON w.month_start BETWEEN e.last - INTERVAL 11 MONTH AND e.last {same_site}
            GROUP BY ALL HAVING COUNT(DISTINCT w.month_start) FILTER (w.exposure_hours IS NOT NULL) = 12""").fetchall()
    if check == "rules_passed" and grain == "total":
        return con.execute("SELECT 1.0 * COUNT(*) FILTER (status = 'Pass') / COUNT(*) FROM gold.fact_quality_result").fetchall()
    return []

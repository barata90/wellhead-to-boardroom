# Fabric notebook source

# METADATA ********************

# META {
# META   "kernel_info": {
# META     "name": "synapse_pyspark"
# META   },
# META   "dependencies": {
# META     "lakehouse": {
# META       "default_lakehouse": "2071b560-791e-5614-81f9-bd65d32bba03",
# META       "default_lakehouse_name": "W2B_Lakehouse",
# META       "default_lakehouse_workspace_id": "00000000-0000-0000-0000-000000000000"
# META     },
# META     "environment": {
# META       "environmentId": "0d14b6ed-9e4a-5503-8040-54af960987b1",
# META       "workspaceId": "00000000-0000-0000-0000-000000000000"
# META     }
# META   }
# META }

# MARKDOWN ********************

# # Will the part arrive in time?
# The usual answer is the average lead time of delivered orders. That average is biased: the orders still
# missing are the slow ones, and they are not in it yet. In statistics an open order is a *censored*
# observation. We do not know its lead time, only that it is longer than the days waited so far.
#
# The Kaplan-Meier estimator uses both kinds of order. Lead time is measured as a ratio of the promised
# time, so a 20-day gasket and a 140-day impeller from the same supplier can be read together.
#
# For an open line that has already waited, the question is conditional: given that it is not here on day
# $t$, what is the chance that it arrives by the need-by date? That is $1 - S(need)/S(t)$.

# CELL ********************

# MAGIC %run nb_00_shared

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# CELL ********************

import numpy as np
import pandas as pd

lines = (spark.table("gold.fact_po_line").filter("line_type = 'Stock'")
         .select("po_no", "po_item", "supplier_id", "material_id", "site_id", "is_critical", "po_date", "promised_date", "need_by_date", "received_date").toPandas())
for c in ("po_date", "promised_date", "need_by_date", "received_date"):
    lines[c] = pd.to_datetime(lines[c])
lines["promised_days"] = (lines.promised_date - lines.po_date).dt.days.clip(lower=1)


def survival(ratio: np.ndarray, arrived: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Kaplan-Meier: share of orders still missing after each ratio of the promised time."""
    order = np.argsort(ratio, kind="stable")
    ratio, arrived = ratio[order], arrived[order]
    times = np.unique(ratio[arrived])
    waiting = len(ratio) - np.searchsorted(ratio, times, side="left")
    events = np.searchsorted(ratio[arrived], times, side="right") - np.searchsorted(ratio[arrived], times, side="left")
    return times, np.cumprod(1 - events / waiting)


def missing_after(curve: tuple[np.ndarray, np.ndarray], ratio: float) -> float:
    times, s = curve
    i = np.searchsorted(times, ratio, side="right") - 1
    return 1.0 if i < 0 else float(s[i])


def curves(as_of: pd.Timestamp, min_lines: int = 20) -> dict:
    """One curve per supplier from what was known on `as_of`, and one for everybody as a fallback."""
    known = lines[lines.po_date <= as_of].copy()
    arrived = (known.received_date <= as_of).to_numpy()
    end = known.received_date.where(arrived, as_of)
    known["ratio"] = (end - known.po_date).dt.days / known.promised_days
    known["arrived"] = arrived
    out = {None: survival(known.ratio.to_numpy(), arrived)}
    for supplier, g in known.groupby("supplier_id"):
        if g.arrived.sum() >= min_lines:
            out[supplier] = survival(g.ratio.to_numpy(), g.arrived.to_numpy())
    return out


def on_time_chance(row, as_of: pd.Timestamp, book: dict) -> float:
    curve = book.get(row.supplier_id, book[None])
    waited = (as_of - row.po_date).days / row.promised_days
    needed = (row.need_by_date - row.po_date).days / row.promised_days
    if needed <= waited:
        return 0.0
    still = missing_after(curve, waited)
    return 0.0 if still == 0 else 1 - missing_after(curve, needed) / still

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# MARKDOWN ********************

# ## Open critical spares today

# CELL ********************

today = pd.Timestamp(AS_OF)
book = curves(today)
open_lines = lines[lines.is_critical & lines.received_date.isna() & lines.need_by_date.notna()].copy()
open_lines["chance_on_time"] = [on_time_chance(r, today, book) for r in open_lines.itertuples()]
open_lines["as_of"] = today
risk = open_lines[["as_of", "po_no", "po_item", "supplier_id", "material_id", "site_id", "po_date", "promised_date", "need_by_date", "chance_on_time"]].copy()
for c in ("as_of", "po_date", "promised_date", "need_by_date"):
    risk[c] = risk[c].dt.date
write_table(spark.createDataFrame(risk), "gold.fact_spare_risk")
print(f"{len(risk)} open critical lines with a need-by date, {int((risk.chance_on_time < .5).sum())} more likely late than not")

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# MARKDOWN ********************

# ## Would it have worked?
# The same forecast is made as if it were the last day of each month, using only what was known that day, and
# then compared with what happened. The yardstick is what planners do today: take the promised date, add the
# supplier's average delay so far, and see whether that is before the need-by date.
#
# The Brier score is the mean squared distance between the stated chance and the outcome. Lower is better.

# CELL ********************

rows = []
for day in pd.date_range("2025-06-30", today - pd.Timedelta(days=30), freq="ME"):
    book = curves(day)
    delivered = lines[lines.received_date <= day]
    delay = (delivered.received_date - delivered.promised_date).dt.days.groupby(delivered.supplier_id).mean()
    waiting = lines[lines.is_critical & (lines.po_date <= day) & ~(lines.received_date <= day) & (lines.need_by_date > day) & (lines.need_by_date <= today)]
    for r in waiting.itertuples():
        expected = r.promised_date + pd.Timedelta(days=float(delay.get(r.supplier_id, 0)))
        rows.append((day.date(), r.po_no, r.po_item, r.supplier_id, float(on_time_chance(r, day, book)), float(expected <= r.need_by_date), bool(r.received_date <= r.need_by_date)))
test = pd.DataFrame(rows, columns=["as_of", "po_no", "po_item", "supplier_id", "chance_on_time", "rule_of_thumb", "arrived_in_time"])
write_table(spark.createDataFrame(test), "gold.fact_spare_backtest")

outcome = test.arrived_in_time.astype(float)
print(f"{len(test)} forecasts over {test.as_of.nunique()} month-ends, {1 - outcome.mean():.0%} arrived too late")
print(f"Brier score: survival curve {((test.chance_on_time - outcome) ** 2).mean():.3f}, average delay {((test.rule_of_thumb - outcome) ** 2).mean():.3f}, always the base rate {outcome.var(ddof=0):.3f}")

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

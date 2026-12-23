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

# # Meter balance: which meter is lying?
# Twelve meters measure one plant, and mass has to balance at five points. The readings never agree exactly.
#
# National accountants have the same problem: production, income and spending estimates of one economy that
# do not match. Stone, Champernowne and Meade solved it in 1942 by adjusting each estimate in proportion to
# how uncertain it is, until everything adds up. Process engineers call the same least-squares step
# *data reconciliation*.
#
# With readings $x$, covariance $V$ and balance equations $Ax=0$, the adjusted flows are
# $\hat{x} = x - VA^T(AVA^T)^{-1}Ax$. A meter that keeps needing the same correction is drifting.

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

METERS = ["FT-2101", "FT-2102", "FT-2103", "FT-2104", "FT-2105", "FT-2106", "FT-2107", "FT-2108", "FT-2109", "FT-2110", "FT-2111", "FT-2112"]
#             inlet wet raw  wat lean lpg stab cond sales fuel flare weigh
A = np.array([[1, -1, -1, -1,  0,  0,  0,  0,  0,  0,  0,  0],    # inlet separator
              [0,  1,  0,  0, -1, -1,  1,  0,  0,  0,  0,  0],    # gas plant, stabiliser gas is recycled
              [0,  0,  1,  0,  0,  0, -1, -1,  0,  0,  0,  0],    # condensate stabiliser
              [0,  0,  0,  0,  1,  0,  0,  0, -1, -1, -1,  0],    # gas export
              [0,  0,  0,  0,  0,  1,  0,  0,  0,  0,  0, -1]],   # LPG to trucks
             dtype=float)

readings = spark.table("silver.meter_reading").toPandas()
x = readings.pivot(index="read_date", columns="meter", values="tonnes")[METERS].astype(float)
share = readings.groupby("meter")["uncertainty"].first()[METERS].to_numpy()


def reconcile(row: np.ndarray) -> tuple[np.ndarray, np.ndarray, float]:
    """Adjusted flows, standardised correction per meter, and the global chi-square statistic."""
    missing = np.isnan(row)
    level = np.where(missing, typical, row)
    sd = np.where(missing, 10.0, share / 1.96) * level      # a missing reading gets almost no weight
    V = np.diag(sd ** 2)
    S = np.linalg.inv(A @ V @ A.T)
    residual = A @ level
    correction = -V @ A.T @ S @ residual
    spread = np.sqrt(np.diag(V @ A.T @ S @ A @ V))
    z = np.where(missing, 0.0, correction / np.where(spread > 0, spread, 1))
    return level + correction, z, float(residual @ S @ residual)


typical = x.median().to_numpy()
solved = [reconcile(r) for r in x.to_numpy()]
flows = pd.DataFrame([s[0] for s in solved], index=x.index, columns=METERS)
z = pd.DataFrame([s[1] for s in solved], index=x.index, columns=METERS)

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# MARKDOWN ********************

# ## From daily noise to a decision
# One day proves nothing. A CUSUM adds up small, repeated corrections in one direction and raises a flag when
# the sum passes a limit. Slack `k = 0.5` ignores shifts under half a standard deviation. The limit `h = 8` is
# set on 2025 data so that a healthy plant is left alone.
#
# A meter's sum starts again after its calibration. When a calibration finds a real error, every sum starts
# again, because the neighbours had been carrying part of that meter's correction.

# CELL ********************

K, H = 0.5, 8.0
calibrations = spark.table("silver.meter_calibration").collect()
calibrated = {(r.meter, r.calibrated_on) for r in calibrations}
repaired = {r.calibrated_on for r in calibrations if abs(r.found_error_pct) >= 0.5}


def cusum(meter: str) -> pd.DataFrame:
    high = low = 0.0
    out = []
    for day, value in z[meter].items():
        if (meter, day) in calibrated or day in repaired:
            high = low = 0.0
        high, low = max(0.0, high + value - K), max(0.0, low - value - K)
        out.append((high, low))
    return pd.DataFrame(out, index=z.index, columns=["high", "low"])

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# MARKDOWN ********************

# ## Which one, and how much
# A drifting meter drags its neighbours along, so several can cross the limit. The first to cross is the
# suspect. Its true flow is then estimated **without** it, from the rest of the plant: solve again with
# that reading marked as missing. The gap between estimate and reading is the quantity that was not billed.

# CELL ********************

rows = []
for i, meter in enumerate(METERS):
    track = cusum(meter)
    blind = x.to_numpy().copy()
    blind[:, i] = np.nan
    without = np.array([reconcile(r)[0][i] for r in blind])
    rows.append(pd.DataFrame({"read_date": x.index, "meter": meter, "tonnes": x[meter].to_numpy(), "reconciled_tonnes": flows[meter].to_numpy(),
                              "estimate_without_meter": without, "z": z[meter].to_numpy(), "cusum_high": track.high.to_numpy(), "cusum_low": track.low.to_numpy(),
                              "is_flagged": (track.max(axis=1) > H).to_numpy()}))
balance = pd.concat(rows, ignore_index=True)
names = readings.drop_duplicates("meter")[["meter", "stream"]]
write_table(spark.createDataFrame(balance.merge(names, on="meter")), "gold.fact_meter_balance")

first = balance[balance.is_flagged].groupby("meter").read_date.min().sort_values()
print(first.to_string())

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

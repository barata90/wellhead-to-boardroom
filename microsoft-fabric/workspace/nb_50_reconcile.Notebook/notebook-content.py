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

# # Reconciliation to SAP
# `ZCL_W2B_CONTROL_TOTALS` counts rows and sums debits **inside SAP** and the totals travel with the data.
# Silver and gold have to reproduce them for every company code and period, to the cent.
#
# Debits are used because a balanced ledger sums to zero: a lost document would not change a zero.

# CELL ********************

# MAGIC %run nb_00_shared

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# CELL ********************

def totals(table: str, layer: str) -> DataFrame:
    return (spark.table(table).groupBy("company_code", "fiscal_year", "period")
            .agg(F.count("*").alias("row_count"), F.sum(F.when(F.col("debit_credit") == "S", F.col("amount_local")).otherwise(0)).cast("decimal(20,2)").alias("debit_local"))
            .withColumn("layer", F.lit(layer)))


sap = (spark.table("silver.control_total").filter("object = 'JOURNAL_ITEM'")
       .select(F.col("org_unit").alias("company_code"), "fiscal_year", "period", F.col("row_count").alias("sap_rows"), F.col("debit_local").alias("sap_debit")))
layers = totals("silver.journal", "silver").unionByName(totals("gold.fact_journal", "gold"))

grid = sap.crossJoin(layers.select("layer").distinct())
check = (grid.join(layers, ["company_code", "fiscal_year", "period", "layer"], "full")
             .withColumn("row_difference", F.coalesce("row_count", F.lit(0)) - F.coalesce("sap_rows", F.lit(0)))
             .withColumn("debit_difference", F.coalesce("debit_local", F.lit(0)) - F.coalesce("sap_debit", F.lit(0)))
             .withColumn("run_id", F.lit(RUN_ID)))
write_table(check, "ops.reconciliation")

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# CELL ********************

off = spark.table("ops.reconciliation").filter("row_difference <> 0 OR debit_difference <> 0").collect()
print(f"{check.count()} comparisons, {len(off)} differences")
if off:
    raise RuntimeError("Does not reconcile to SAP: " + "; ".join(
        f"{r.layer} {r.company_code} {r.fiscal_year}/{r.period}: {r.row_difference:+d} rows, {r.debit_difference:+,.2f}" for r in off[:5]))

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

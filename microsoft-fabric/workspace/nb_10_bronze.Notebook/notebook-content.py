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

# # Bronze: what arrived, exactly as it arrived
# SAP data lands through a **Datasphere replication flow** on the CDS extraction views in `sap-s4hana/`,
# and Fabric mirrors it into OneLake. The flow adds `__operation_type`, `__sequence_number` and
# `__timestamp`.
#
# Other sources come in three ways: files from their own system, two Excel files kept by finance (dataflow
# `df_reference_files`) and the truck loading system (open mirroring, `LPG_loading`). The last two arrive as
# tables in the `dbo` schema.
#
# Bronze changes nothing. It adds where a row came from and when, so any later number can be walked back.
#
# ODP over RFC is not used anywhere: SAP blocks it for non-SAP callers. See `docs/decisions/001-extraction-path.md`.

# CELL ********************

# MAGIC %run nb_00_shared

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# CELL ********************

SAP = ["journal_item", "purchase_order_item", "po_schedule_line", "po_history", "requirement", "maintenance_order", "malfunction",
       "equipment", "material", "material_plant", "supplier", "gl_account", "cost_center", "plant", "exchange_rate", "control_total"]
OTHER = ["production_daily", "deferment_log", "truck_tickets", "meter_daily", "meter_calibration", "hse_hours", "hse_events", "employees", "overtime",
         "budget", "gl_reporting_map", "conversion_factor", "steward_correction"]


def read_source(system: str, entity: str) -> DataFrame:
    table = f"dbo.{system}_{entity}"
    if spark.catalog.tableExists(table):
        return spark.read.table(table)
    return spark.read.parquet(f"{FILES}/landing/{system}/{entity}.parquet")


def ingest(system: str, entity: str) -> int:
    df = (read_source(system, entity)
               .withColumn("_source", F.lit(f"{system}/{entity}"))
               .withColumn("_ingested_at", F.current_timestamp())
               .withColumn("_run_id", F.lit(RUN_ID)))
    write_table(df, f"bronze.{system}_{entity}")
    return df.count()


counts = {f"{system}_{entity}": ingest(system, entity) for system, names in (("sap", SAP), ("other", OTHER)) for entity in names}

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# CELL ********************

rows = spark.createDataFrame([(RUN_ID, k, v) for k, v in counts.items()], "run_id string, entity string, row_count long")
write_table(rows, "ops.ingest_log")
print(f"{len(counts)} entities, {sum(counts.values()):,} rows")

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

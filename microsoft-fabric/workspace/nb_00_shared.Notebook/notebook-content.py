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

# # Shared setup
# Every notebook starts with `%run nb_00_shared`. It holds the paths, the run id and five small
# helpers, so the layer notebooks contain transformations and nothing else.

# CELL ********************

import os
from datetime import date, datetime, timezone

from pyspark.sql import DataFrame, Window
from pyspark.sql import functions as F

# In Fabric this is the lakehouse Files area. CI points it at a local folder.
FILES = os.environ.get("W2B_FILES", "Files")
AS_OF = date.fromisoformat(os.environ.get("W2B_AS_OF", "2026-11-30"))
RUN_ID = os.environ.get("W2B_RUN_ID") or datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

for schema in ("bronze", "silver", "gold", "quarantine", "ops"):
    spark.sql(f"CREATE SCHEMA IF NOT EXISTS {schema}")

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# CELL ********************

def write_table(df: DataFrame, name: str) -> None:
    """Replace a Delta table in one transaction. Readers keep the old version until it commits."""
    df.write.format("delta").mode("overwrite").option("overwriteSchema", "true").saveAsTable(name)


def latest(df: DataFrame, *keys: str) -> DataFrame:
    """Newest image of every key from a replication stream, without deleted records.

    Handles inserts, updates and a batch that was delivered twice with the same few lines.
    """
    newest = Window.partitionBy(*keys).orderBy(F.col("__sequence_number").desc())
    return (df.withColumn("_rank", F.row_number().over(newest))
              .filter((F.col("_rank") == 1) & (F.col("__operation_type") != "D"))
              .drop("_rank", "__operation_type", "__sequence_number", "__timestamp"))


def sap_date(column: str):
    """DATS to date. SAP writes an empty date as eight zeros."""
    return F.to_date(F.when(F.col(column) != "00000000", F.col(column)), "yyyyMMdd")


def short_id(column: str):
    """Internal SAP key to the number people know: leading zeros removed, blank becomes null."""
    number = F.regexp_replace(F.trim(F.col(column)), "^0+", "")
    return F.when(number != "", number)


def set_aside(df: DataFrame, bad, source: str, reason: str, key: str) -> DataFrame:
    """Move rows that break a rule to quarantine.rejected, with the reason, and return the rest.

    Nothing disappears quietly: rows in = rows published + rows in quarantine.
    """
    flagged = df.withColumn("_bad", F.coalesce(bad, F.lit(False)))
    rejected = (flagged.filter("_bad").select(
        F.lit(RUN_ID).alias("run_id"), F.lit(source).alias("source"), F.lit(reason).alias("reason"),
        F.col(key).cast("string").alias("row_key"), F.to_json(F.struct(*df.columns)).alias("payload")))
    rejected.write.format("delta").mode("append").saveAsTable("quarantine.rejected")
    return flagged.filter("NOT _bad").drop("_bad")


def get_secret(name: str) -> str:
    """Secrets live in Azure Key Vault. Fabric reads them as the workspace identity, never from code."""
    vault = os.environ.get("W2B_KEY_VAULT", "https://kv-w2b-dev.vault.azure.net/")
    return notebookutils.credentials.getSecret(vault, name)

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

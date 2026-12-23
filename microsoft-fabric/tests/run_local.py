"""Run the Fabric notebooks outside Fabric, on open-source Spark with Delta Lake.

The notebooks are executed as they are committed. Only what Fabric itself provides is replaced:
`spark`, `notebookutils`, and the `%run` command.

    python microsoft-fabric/tests/run_local.py                    # whole pipeline
    python microsoft-fabric/tests/run_local.py --export data/lake # also write every table as Parquet
"""
from __future__ import annotations

import argparse
import os
import re
import shutil
import sys
import time
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ITEMS = ROOT / "microsoft-fabric" / "workspace"
PIPELINE = ["nb_10_bronze", "nb_20_silver", "nb_30_gold", "nb_40_quality_gate", "nb_50_reconcile", "nb_60_meter_balance", "nb_70_spare_risk"]


def code_cells(name: str) -> list[str]:
    text = (ITEMS / f"{name}.Notebook" / "notebook-content.py").read_text()
    blocks = re.split(r"^# (METADATA|MARKDOWN|CELL) \*{20}\n", text, flags=re.M)
    return [body.strip("\n") for kind, body in zip(blocks[1::2], blocks[2::2]) if kind == "CELL"]


def run_notebook(name: str, scope: dict) -> dict:
    for cell in code_cells(name):
        included = re.match(r"^(?:# MAGIC )?%run (\w+)\s*$", cell)
        if included:
            run_notebook(included.group(1), scope)
        else:
            exec(compile(cell, f"{name}.Notebook", "exec"), scope)  # noqa: S102 - running our own notebooks is the point
    return scope


def session(warehouse: Path):
    from delta import configure_spark_with_delta_pip
    from pyspark.sql import SparkSession

    builder = (SparkSession.builder.master("local[2]").appName("w2b")
               .config("spark.sql.extensions", "io.delta.sql.DeltaSparkSessionExtension").config("spark.sql.catalog.spark_catalog", "org.apache.spark.sql.delta.catalog.DeltaCatalog")
               .config("spark.sql.warehouse.dir", str(warehouse)).config("spark.ui.enabled", "false").config("spark.sql.shuffle.partitions", "4").config("spark.default.parallelism", "4")
               .config("spark.databricks.delta.snapshotPartitions", "2").config("spark.sql.session.timeZone", "UTC").config("spark.driver.memory", "4g").config("spark.log.level", "ERROR")
               .config("spark.sql.execution.arrow.pyspark.enabled", "true"))
    return configure_spark_with_delta_pip(builder).getOrCreate()


def scope_for(spark) -> dict:
    secrets = types.SimpleNamespace(getSecret=lambda vault, name: os.environ[f"SECRET_{name.upper().replace('-', '_')}"])
    return {"spark": spark, "notebookutils": types.SimpleNamespace(credentials=secrets), "display": lambda df: df.show(20, False), "__name__": "__notebook__"}


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--landing", default=str(ROOT / "data"))
    p.add_argument("--warehouse", default="/tmp/w2b-warehouse")
    p.add_argument("--export")
    p.add_argument("--only", nargs="*", default=PIPELINE)
    a = p.parse_args()
    os.environ.setdefault("W2B_FILES", a.landing)
    os.environ.setdefault("W2B_RULES", str(ROOT / "quality" / "rules.yml"))
    os.environ.setdefault("W2B_RUN_ID", "20261201T020000Z")
    os.environ.setdefault("PYSPARK_PYTHON", sys.executable)
    shutil.rmtree(a.warehouse, ignore_errors=True)
    os.chdir("/tmp")
    spark = session(Path(a.warehouse))
    spark.sparkContext.setLogLevel("ERROR")
    started = time.time()
    for name in a.only:
        t = time.time()
        print(f"--- {name}", flush=True)
        run_notebook(name, scope_for(spark))
        print(f"    {time.time() - t:.1f}s", flush=True)
    if a.export:
        out = Path(a.export)
        out = out if out.is_absolute() else ROOT / out
        shutil.rmtree(out, ignore_errors=True)
        for schema in ("silver", "gold", "quarantine", "ops"):
            for t in spark.catalog.listTables(schema):
                (out / schema).mkdir(parents=True, exist_ok=True)
                spark.table(f"{schema}.{t.name}").toPandas().to_parquet(out / schema / f"{t.name}.parquet", index=False)
        print("exported to", out)
    print(f"pipeline finished in {time.time() - started:.0f}s")
    spark.stop()


if __name__ == "__main__":
    sys.exit(main())

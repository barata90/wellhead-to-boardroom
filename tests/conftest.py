import os
import sys
from pathlib import Path

import duckdb
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python"))
os.environ.setdefault("W2B_AS_OF", "2026-11-30")


@pytest.fixture(scope="session")
def lake():
    """The exported lakehouse as DuckDB views, under the same schema names as in Fabric."""
    con = duckdb.connect()
    for schema in ("silver", "gold", "quarantine", "ops"):
        con.execute(f"CREATE SCHEMA {schema}")
        for f in (ROOT / "data" / "lake" / schema).glob("*.parquet"):
            con.execute(f"CREATE VIEW {schema}.{f.stem} AS SELECT * FROM '{f}'")
    return con


@pytest.fixture(scope="session")
def contract():
    from w2b.contract import load

    return load()

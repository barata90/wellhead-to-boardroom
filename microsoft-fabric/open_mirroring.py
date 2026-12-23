"""Feeds the truck loading system into Fabric by open mirroring.

The bay system has no connector. This small program runs next to it, writes Parquet files into the landing zone of the
mirrored database LPG_loading and lets Fabric keep the table current. The rules of the landing zone are few and strict:

  * one folder per table with a `_metadata.json` that names the key columns
  * files are numbered 00000000000000000001.parquet and upward, without gaps
  * the last column is `__rowMarker__`: 0 insert, 1 update, 2 delete, 4 update or insert
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

INSERT, UPDATE, DELETE, UPSERT = 0, 1, 2, 4


class LandingZone:
    def __init__(self, root: Path, table: str, keys: list[str]):
        self.folder, self.keys = Path(root) / table, keys
        self.folder.mkdir(parents=True, exist_ok=True)
        metadata = self.folder / "_metadata.json"
        if not metadata.exists():
            metadata.write_text(json.dumps({"keyColumns": keys}))
        elif json.loads(metadata.read_text())["keyColumns"] != keys:
            raise ValueError("the key of a mirrored table cannot change; drop the folder and load again")

    def write(self, rows: pd.DataFrame, marker: int = UPSERT) -> Path | None:
        """Adds one file. Sending the same rows twice is harmless, because the default marker is update or insert."""
        if rows.empty:
            return None
        if rows[self.keys].isna().any(axis=None):
            raise ValueError("a key column is empty")
        numbers = [int(p.stem) for p in self.folder.glob("[0-9]*.parquet")]
        target = self.folder / f"{max(numbers, default=0) + 1:020d}.parquet"
        draft = target.with_name("_" + target.name)  # names that start with an underscore are ignored, so no half-written file is read
        rows.drop_duplicates(self.keys, keep="last").assign(__rowMarker__=marker).to_parquet(draft, index=False)
        draft.rename(target)
        return target


def replay(folder: Path) -> pd.DataFrame:
    """What the mirrored table looks like after Fabric has read the folder. Used by the tests."""
    keys = json.loads((folder / "_metadata.json").read_text())["keyColumns"]
    table: dict[tuple, dict] = {}
    for path in sorted(folder.glob("[0-9]*.parquet")):
        for row in pd.read_parquet(path).to_dict("records"):
            marker, key = row.pop("__rowMarker__"), tuple(row[k] for k in keys)
            if marker == DELETE:
                table.pop(key, None)
            else:
                table[key] = row
    return pd.DataFrame(list(table.values()))

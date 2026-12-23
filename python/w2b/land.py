"""SAP tables -> ABAP and CDS views -> landing files, the way a Datasphere replication flow leaves them.

1. Load the synthetic tables into a database that holds the SAP table definitions and the CDS views.
2. Run the ABAP classes on it (control totals, the need-by check, late spares).
3. Read every extraction view and write Parquet with the three columns a replication flow adds:
   __operation_type, __sequence_number, __timestamp.
4. Add the everyday defects of the non-SAP sources and record each one in data/truth/defects.csv.

    python -m w2b.land
"""
from __future__ import annotations

import json
import os
import re
import sqlite3
import subprocess
from datetime import date, datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

from . import world as w
from .generate import DATA, ROOT, dats

SAP = ROOT / "sap-s4hana"
BUILD = SAP / "build"
LANDING = DATA / "landing"
INITIAL_LOAD = datetime(2026, 7, 1, 0, 30)

# extraction view -> landing entity, and the field that says when a record last changed
ENTITIES = {
    "JournalItem": ("journal_item", "LastChangeDateTime"), "PurchaseOrderItem": ("purchase_order_item", "PurchaseOrderDate"), "POScheduleLine": ("po_schedule_line", None),
    "POHistory": ("po_history", "PostingDate"), "Requirement": ("requirement", None), "MaintenanceOrder": ("maintenance_order", "CreationDate"), "Malfunction": ("malfunction", "NotificationCreationDate"),
    "Equipment": ("equipment", None), "Material": ("material", None), "MaterialPlant": ("material_plant", None), "Supplier": ("supplier", None), "GLAccount": ("gl_account", None),
    "CostCenter": ("cost_center", None), "Plant": ("plant", None), "ExchangeRate": ("exchange_rate", None), "ControlTotal": ("control_total", None),
}


def node(*args: str, **env: str) -> None:
    subprocess.run(["node", *args], cwd=SAP, check=True, env=os.environ | env)


def cds_names() -> dict[str, dict[str, str]]:
    """Field names as written in the CDS sources; the database only knows lower case."""
    out = {}
    for f in (SAP / "src" / "extraction").glob("*.ddls.asddls"):
        text = f.read_text()
        entity = re.search(r"define view entity ZI_W2B_(\w+)", text).group(1)
        out[entity] = {m.lower(): m for m in re.findall(r"\bas (\w+)\s*(?:,|\n|$)", text.split("{", 1)[1])}
    return out


def run_sap() -> dict:
    BUILD.mkdir(exist_ok=True)
    empty, filled, after, report = (BUILD / n for n in ("empty.sqlite", "filled.sqlite", "after.sqlite", "abap.json"))
    node("tools/run_in_node.mjs", "schema", str(empty))
    filled.write_bytes(empty.read_bytes())
    con = sqlite3.connect(filled)
    for f in sorted((DATA / "sap").glob("*.parquet")):
        df = pd.read_parquet(f)
        known = {r[1].upper() for r in con.execute(f"pragma table_info('{f.stem.lower()}')")}
        cols = [c for c in df.columns if c in known]
        con.executemany(f"insert into {f.stem} ({','.join(chr(34) + c.lower() + chr(34) for c in cols)}) values ({','.join('?' * len(cols))})", df[cols].itertuples(index=False, name=None))
    con.commit()
    con.close()
    s = w.SEAL
    order = {"lifnr": s.supplier, "promised": dats(s.promised), "need_by": dats(s.need_by), "key_date": dats(s.po_date)}
    node("tools/run_in_node.mjs", "run", str(after), str(report), W2B_DB=str(filled), W2B_ORDER=json.dumps(order))
    return json.loads(report.read_text())


def extract(rng: np.random.Generator) -> dict[str, int]:
    out = LANDING / "sap"
    out.mkdir(parents=True, exist_ok=True)
    names, counts = cds_names(), {}
    con = sqlite3.connect(BUILD / "after.sqlite")
    for entity, (target, changed) in ENTITIES.items():
        df = pd.read_sql_query(f"select * from zi_w2b_{entity.lower()}", con)
        df.columns = [names[entity][c] for c in df.columns]
        counts[entity] = len(df)
        df = envelope(df, changed)
        if entity == "JournalItem":
            df = replay(df)
        if entity == "POScheduleLine":
            df = reschedules(df, rng)
        df.sort_values("__sequence_number").to_parquet(out / f"{target}.parquet", index=False)
    con.close()
    return counts


def envelope(df: pd.DataFrame, changed: str | None) -> pd.DataFrame:
    """L = initial load, I = insert that came later through the delta queue."""
    stamp = pd.Series(INITIAL_LOAD, index=df.index)
    if changed:
        raw = df[changed].astype("int64").astype(str)
        when = pd.to_datetime(raw.str.ljust(14, "0"), format="%Y%m%d%H%M%S", errors="coerce")
        stamp = when.where(when > INITIAL_LOAD, INITIAL_LOAD)
    df = df.assign(__operation_type=np.where(stamp > INITIAL_LOAD, "I", "L"), __timestamp=stamp.dt.strftime("%Y-%m-%dT%H:%M:%SZ"))
    order = stamp.sort_values(kind="stable").index
    df.loc[order, "__sequence_number"] = np.arange(1, len(df) + 1)
    return df.astype({"__sequence_number": "int64"})


def replay(df: pd.DataFrame) -> pd.DataFrame:
    """The connector restarted on 17 August 2026 and delivered that day's batch twice."""
    day = df[df["__timestamp"].str.startswith("2026-08-17")]
    again = day.assign(__operation_type="U", __sequence_number=day["__sequence_number"] + 0.5)
    note("journal_item", "batch delivered twice", again.CompanyCode + "/" + again.FiscalYear + "/" + again.AccountingDocument + "/" + again.LedgerGLLineItem)
    both = pd.concat([df, again]).sort_values("__sequence_number")
    return both.assign(__sequence_number=np.arange(1, len(both) + 1))


def reschedules(df: pd.DataFrame, rng: np.random.Generator) -> pd.DataFrame:
    """Lines that a buyer moved arrive as an update after the original record."""
    moved = df[df.ScheduleLineDeliveryDate != df.SchedLineStscDeliveryDate]
    before = moved.assign(ScheduleLineDeliveryDate=moved.SchedLineStscDeliveryDate, __sequence_number=moved["__sequence_number"] - 0.5)
    later = moved["__timestamp"].map(lambda s: (datetime.fromisoformat(s[:-1]) + timedelta(days=int(rng.integers(5, 120)))).strftime("%Y-%m-%dT%H:%M:%SZ"))
    df.loc[moved.index, "__operation_type"] = "U"
    df.loc[moved.index, "__timestamp"] = later
    both = pd.concat([df, before]).sort_values("__sequence_number", kind="stable")
    return both.assign(__sequence_number=np.arange(1, len(both) + 1))


# ---- non-SAP sources ----------------------------------------------------------------------------------
DEFECTS: list[dict] = []


def note(source: str, defect: str, keys) -> None:
    DEFECTS.extend({"source": source, "defect": defect, "key": str(k)} for k in keys)


def land_other(rng: np.random.Generator) -> None:
    out = LANDING / "other"
    out.mkdir(parents=True, exist_ok=True)
    src = {f.stem: pd.read_parquet(f) for f in sorted((DATA / "other").glob("*.parquet"))}

    t = src["truck_tickets"]
    bad = t.sample(23, random_state=7).index
    t.loc[bad, "NET_T"] = (t.loc[bad, "GROSS_T"] - t.loc[bad, "TARE_T"] + rng.choice([-9.0, 9.0, 0.9, -0.9], len(bad))).round(2)
    note("truck_tickets", "net weight does not equal gross minus tare", t.loc[bad, "TICKET"])
    twice = t.drop(bad).sample(14, random_state=8)
    src["truck_tickets"] = pd.concat([t, twice]).sort_values(["TICKET"], kind="stable").reset_index(drop=True)
    note("truck_tickets", "ticket sent twice", twice.TICKET)

    p = src["production_daily"]
    days = [date(2025, 11, 3) + timedelta(days=i) for i in range(5)]
    mask = (p.PLANT == "3100") & (p.PRODUCT == "Associated gas") & p.PROD_DATE.isin(days)
    p.loc[mask, "FLARED_MMSCF"] = (p.loc[mask, "FLARED_MMSCF"] * 1000).round(1)
    note("production_daily", "flare logged in thousand scf, not million", p.loc[mask, "PROD_DATE"])

    h = src["hse_hours"]
    mask_hours = (h.PLANT == "3100") & (h.WORKFORCE == "Contractor") & (h.MONTH == date(2025, 6, 1))
    h.loc[mask_hours, "HOURS"] = h.loc[mask_hours, "HOURS"] * 10
    note("hse_hours", "extra zero in hours worked", ["RIM/Contractor/2025-06"])

    d = src["deferment_log"]
    small = d[d.EQUIPMENT_TAG == "K-303"].index[:3]
    d.loc[small, "EQUIPMENT_TAG"] = "K303"
    extra = pd.DataFrame([{"DEFER_DATE": date(2025, 5, 14), "PLANT": "2100", "REASON": "Compressor outage", "EQUIPMENT_TAG": "K-399", "GAS_MMSCF": 1.2}])
    src["deferment_log"] = pd.concat([d, extra], ignore_index=True)
    note("deferment_log", "equipment tag typed without its dash", [f"{x}" for x in d.loc[small, "DEFER_DATE"]])
    note("deferment_log", "equipment tag does not exist", ["K-399"])

    m = src["meter_daily"]
    gone = m[(m.METER.isin(["FT-2104", "FT-2110"])) & m.READ_DATE.isin([date(2025, 4, 9), date(2025, 9, 21), date(2026, 5, 2)])].index
    m.loc[gone, "TONNES"] = np.nan
    note("meter_daily", "reading missing", [f"{a}/{b}" for a, b in zip(m.loc[gone, "METER"], m.loc[gone, "READ_DATE"])])

    e = src["employees"]
    dup = e.sample(4, random_state=3)
    src["employees"] = pd.concat([e, dup]).sort_values("PERNR", kind="stable").reset_index(drop=True)
    note("employees", "person sent twice", dup.PERNR)

    # reference data that business owners maintain: reporting lines, conversion factors, approved corrections
    src["gl_reporting_map"] = pd.DataFrame([{"RACCT": a, "CATEGORY": c, "STATEMENT": s, "OWNER": "Financial controller"} for a, _, c, s in w.ACCOUNTS])
    src["conversion_factor"] = pd.DataFrame([{"PRODUCT": p, "UOM": v[1], "BOE_PER_UNIT": round(v[3], 6), "OWNER": "Hydrocarbon accounting"} for p, v in w.PRODUCTS.items()])
    wrong = float(h.loc[mask_hours, "HOURS"].iloc[0])
    src["steward_correction"] = pd.DataFrame([{"SOURCE": "hse_hours", "ROW_KEY": "3100/Contractor/2025-06-01", "FIELD": "HOURS", "VALUE_FROM": wrong, "VALUE_TO": wrong / 10,
                                               "REASON": "Extra zero typed, confirmed against gate logs", "APPROVED_BY": "HSE data steward", "APPROVED_ON": date(2025, 7, 4)}])

    for name, df in src.items():
        df.to_parquet(out / f"{name}.parquet", index=False)


def main() -> None:
    rng = np.random.default_rng(w.SEED + 1)
    abap = run_sap()
    counts = extract(rng)
    land_other(rng)
    pd.DataFrame(DEFECTS).to_csv(DATA / "truth" / "defects.csv", index=False)
    (ROOT / "evidence").mkdir(exist_ok=True)
    seal_line = [r for r in abap["lateSpares"]["20260226"] if r["matnr"] == w.SEAL.material]
    json.dump({"cdsRows": counts, "needByCheck": abap["needByCheck"], "sealOnTripEve": seal_line, "controlTotals": abap["controlTotals"],
               "openCriticalMissingNeedBy": sum(r["misses_need_by"] == "X" and not r["received"].strip("0 ") for r in abap["lateSpares"]["20261130"])},
              open(ROOT / "evidence" / "abap_run.json", "w"), indent=1)
    print("CDS views:", counts)
    print("need-by check on", w.SEAL.po_date, abap["needByCheck"])
    print("seal on the eve of the trip", seal_line)
    print("defects planted:", pd.DataFrame(DEFECTS).groupby(["source", "defect"]).size().to_dict())


if __name__ == "__main__":
    main()

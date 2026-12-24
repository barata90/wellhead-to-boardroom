"""Build the synthetic S/4HANA tables and the non-SAP sources, with a ground-truth list of planted defects.

SAP tables keep SAP names, key formats (leading zeros) and quirks: DATS strings, inverted dates in
TCURR-GDATU, debit/credit signs in ACDOCA, and two delivery dates in EKET (EINDT moves when a buyer
reschedules, SLFDT keeps the original promise).

    python -m w2b.generate            # writes data/sap/*.parquet, data/other/*.parquet, data/truth/*.csv
"""
from __future__ import annotations

from datetime import date, datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

from . import world as w

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"

FX_BASE = {"USD": 1.0, "AED": 1 / w.AED_PER_USD, "EUR": 1.09, "GBP": 1.27}
CURRENCY_OF_COUNTRY = {"GB": "GBP", "IT": "EUR", "DE": "EUR", "FR": "EUR", "AE": "AED"}


def dats(d: date | None) -> str:
    return "00000000" if d is None else d.strftime("%Y%m%d")


def month_starts() -> list[date]:
    out, y, m = [], w.START.year, w.START.month
    while date(y, m, 1) <= w.END:
        out.append(date(y, m, 1))
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def month_end(d: date) -> date:
    n = date(d.year + (d.month == 12), d.month % 12 + 1, 1)
    return min(n - timedelta(days=1), w.END)


class Builder:
    def __init__(self, seed: int = w.SEED):
        self.seed = seed
        self.rng = np.random.default_rng(seed)
        self.days = [w.START + timedelta(days=i) for i in range((w.END - w.START).days + 1)]
        self.sap: dict[str, pd.DataFrame] = {}
        self.other: dict[str, pd.DataFrame] = {}
        self.journal: list[dict] = []
        self._doc_no: dict[tuple, int] = {}
        self.event_ids: dict[str, str] = {}

    # ---- helpers ----------------------------------------------------------------------------
    def split(self, total: float, n: int, sigma: float = 0.7) -> np.ndarray:
        """Split a total into n positive parts that add up exactly to the cent."""
        x = self.rng.lognormal(0, sigma, max(n, 1))
        cents = np.floor(x / x.sum() * round(total * 100)).astype(np.int64)
        cents[0] += round(total * 100) - cents.sum()
        return cents / 100.0

    def fx(self, cur: str, d: date) -> float:
        """USD per one unit of `cur`, monthly rate."""
        if cur in ("USD", "AED"):
            return FX_BASE[cur]
        return float(self._fx_table[(cur, date(d.year, d.month, 1))])

    def post(self, blart: str, budat: date, bukrs: str, lines: list[tuple[str, float, dict]], waers: str = "USD",
             text: str = "", entered: datetime | None = None) -> str:
        """Post one balanced document. `lines` holds (account text, USD amount, extra fields)."""
        start = {"WE": 5000000000, "RE": 5100000000, "WA": 4900000000, "SA": 100000000, "KR": 1900000000, "RV": 1800000000}[blart]
        key = (bukrs, budat.year, blart)
        self._doc_no[key] = self._doc_no.get(key, start) + 1
        belnr = f"{self._doc_no[key]:010d}"
        local = "AED" if bukrs == "1000" else "USD"
        to_local = w.AED_PER_USD if local == "AED" else 1.0
        rate = self.fx(waers, budat)
        ksl = np.round([a for _, a, _ in lines], 2)
        ksl[-1] = round(ksl[-1] - ksl.sum(), 2)
        hsl = np.round(ksl * to_local, 2)
        hsl[-1] = round(hsl[-1] - hsl.sum(), 2)
        stamp = entered or datetime(budat.year, budat.month, budat.day, 6, 0) + timedelta(minutes=int(self.rng.integers(0, 720)))
        for i, (gl, _, extra) in enumerate(lines):
            self.journal.append({
                "RCLNT": w.CLIENT, "RLDNR": w.LEDGER, "RBUKRS": bukrs, "GJAHR": f"{budat.year}", "BELNR": belnr, "DOCLN": f"{i + 1:06d}",
                "BLART": blart, "BUDAT": dats(budat), "POPER": f"{budat.month:03d}", "RACCT": w.GL[gl],
                "RCNTR": extra.get("KOSTL", ""), "WERKS": extra.get("WERKS", ""), "LIFNR": extra.get("LIFNR", ""),
                "MATNR": extra.get("MATNR", ""), "AUFNR": extra.get("AUFNR", ""), "EBELN": extra.get("EBELN", ""), "EBELP": extra.get("EBELP", "00000"),
                "DRCRK": "S" if ksl[i] >= 0 else "H", "WSL": round(ksl[i] / rate, 2), "RWCUR": waers, "HSL": hsl[i], "RHCUR": local,
                "KSL": ksl[i], "RKCUR": w.GROUP_CURRENCY, "SGTXT": (extra.get("TEXT") or text)[:50], "TIMESTAMP": int(stamp.strftime("%Y%m%d%H%M%S")),
            })
        return belnr

    # ---- master data --------------------------------------------------------------------------
    def master(self) -> None:
        r = self.rng
        self.sap["T001"] = pd.DataFrame([{"MANDT": w.CLIENT, "BUKRS": b, "BUTXT": n, "WAERS": c, "LAND1": l} for b, n, c, l in w.COMPANY_CODES])
        self.sap["T001W"] = pd.DataFrame([{"MANDT": w.CLIENT, "WERKS": p, "NAME1": n, "LAND1": "AE", "BWKEY": p} for p, n, *_ in w.PLANTS])
        self.sap["T001K"] = pd.DataFrame([{"MANDT": w.CLIENT, "BWKEY": p, "BUKRS": b} for p, _, b, *_ in w.PLANTS])
        cc = w.COST_CENTRES
        self.sap["CSKS"] = pd.DataFrame([{"MANDT": w.CLIENT, "KOKRS": "SB01", "KOSTL": k, "DATBI": "99991231", "DATAB": "20200101",
                                          "BUKRS": w.COMPANY_OF_PLANT[p], "WERKS": p, "ABTEI": dep} for k, _, dep, p in cc])
        self.sap["CSKT"] = pd.DataFrame([{"MANDT": w.CLIENT, "SPRAS": "E", "KOKRS": "SB01", "KOSTL": k, "DATBI": "99991231", "LTEXT": n} for k, n, *_ in cc])
        self.sap["SKA1"] = pd.DataFrame([{"MANDT": w.CLIENT, "KTOPL": "SBCA", "SAKNR": a, "XBILK": "X" if s == "Balance sheet" else "", "KTOKS": s[:4].upper()} for a, _, _, s in w.ACCOUNTS])
        self.sap["SKAT"] = pd.DataFrame([{"MANDT": w.CLIENT, "SPRAS": "E", "KTOPL": "SBCA", "SAKNR": a, "TXT50": t} for a, t, *_ in w.ACCOUNTS])
        self.sap["LFA1"] = pd.DataFrame([{"MANDT": w.CLIENT, "LIFNR": f"{100000 + i:010d}", "NAME1": n, "LAND1": c, "KTOKK": "KRED", "BRSCH": cat[:4].upper()}
                                         for i, n, c, cat, *_ in w.SUPPLIERS])
        self.suppliers = {f"{100000 + i:010d}": {"name": n, "country": c, "category": cat, "median": m, "sigma": s} for i, n, c, cat, m, s in w.SUPPLIERS}
        self.by_category: dict[str, list[str]] = {}
        for k, v in self.suppliers.items():
            self.by_category.setdefault(v["category"], []).append(k)

        # exchange rates, with SAP's inverted date (GDATU = 99999999 - yyyymmdd)
        self._fx_table: dict[tuple, float] = {}
        rows = []
        for cur in ("EUR", "GBP"):
            level = FX_BASE[cur]
            for m in month_starts():
                level *= float(np.exp(r.normal(0, 0.009)))
                self._fx_table[(cur, m)] = round(level, 5)
                rows.append((cur, m, round(level, 5)))
        rows += [("AED", m, round(FX_BASE["AED"], 5)) for m in month_starts()]
        self.sap["TCURR"] = pd.DataFrame([{"MANDT": w.CLIENT, "KURST": "M", "FCURR": c, "TCURR": "USD", "GDATU": f"{99999999 - int(dats(m)):08d}", "UKURS": u} for c, m, u in rows])

        # materials
        mats, n = [], 10_000_100
        for grp, (_, cats, lead, price, crit, nouns) in w.MATERIAL_GROUPS.items():
            for _ in range({"CONS": 30, "PIPE": 42, "CHEM": 26, "SAFE": 26, "FILT": 28}.get(grp, 36)):
                n += int(r.integers(3, 29))
                size = r.choice(["2IN", "3IN", "4IN", "6IN", "8IN", "10IN", "TYPE A", "TYPE B", "MK2", "SERIES 40"])
                lo, hi = price
                mats.append({"MATNR": f"{n:018d}", "MATKL": grp, "MAKTX": f"{r.choice(nouns)} {size}", "PLIFZ": int(r.integers(*lead)),
                             "PRICE": round(float(np.exp(r.uniform(np.log(lo), np.log(hi)))), 2), "CRIT": bool(r.random() < crit), "cats": cats})
        s = w.SEAL
        mats.append({"MATNR": s.material, "MATKL": "SEAL", "MAKTX": s.material_text, "PLIFZ": (s.promised - s.po_date).days, "PRICE": s.price_usd, "CRIT": True, "cats": ["Seals"]})
        self.materials = pd.DataFrame(mats).drop_duplicates("MATNR", keep="last").reset_index(drop=True)
        self.materials["supplier"] = [r.choice(self.by_category[r.choice(c)]) for c in self.materials["cats"]]
        self.materials.loc[self.materials.MATNR == s.material, "supplier"] = s.supplier
        m = self.materials
        self.sap["MARA"] = pd.DataFrame({"MANDT": w.CLIENT, "MATNR": m.MATNR, "MTART": "ERSA", "MATKL": m.MATKL, "MEINS": "EA"})
        self.sap["MAKT"] = pd.DataFrame({"MANDT": w.CLIENT, "MATNR": m.MATNR, "SPRAS": "E", "MAKTX": m.MAKTX.str[:40]})
        self.sap["MARC"] = pd.concat([pd.DataFrame({"MANDT": w.CLIENT, "MATNR": m.MATNR, "WERKS": p, "DISMM": "VB", "PLIFZ": m.PLIFZ,
                                                    "MAABC": np.where(m.CRIT, "A", "C")}) for p in ("2100", "3100")], ignore_index=True)

    def equipment(self) -> None:
        r, rows = self.rng, []

        def add(tag, name, cls, plant, floc, crit):
            rows.append({"TAG": tag, "NAME": name, "CLASS": cls, "WERKS": plant, "TPLNR": floc, "ABCKZ": crit})

        for t in (1, 2, 3):
            f = f"HAZ-T{t}"
            add(f"K-30{t}", f"SALES GAS COMPRESSOR TRAIN {t}", "Compressor", "2100", f"{f}-COMP", "A")
            add(f"KT-30{t}", f"GAS TURBINE DRIVER TRAIN {t}", "Turbine", "2100", f"{f}-COMP", "A")
            for i in range(1, 7):
                add(f"E-3{t}{i}", f"HEAT EXCHANGER {t}{i}", "Exchanger", "2100", f"{f}-HEAT", "B")
            for i in range(1, 6):
                add(f"V-3{t}{i}", f"SEPARATOR {t}{i}", "Vessel", "2100", f"{f}-SEP", "B")
            for i in range(1, 9):
                add(f"P-3{t}{i}", f"PROCESS PUMP {t}{i}", "Pump", "2100", f"{f}-PUMP", "B" if i < 4 else "C")
            for i in range(1, 11):
                add(f"XV-3{t}{i:02d}", f"SHUTDOWN VALVE {t}{i:02d}", "Valve", "2100", f"{f}-VALV", "B" if i < 5 else "C")
        for i in range(1, 5):
            add(f"G-40{i}", f"POWER GENERATOR {i}", "Generator", "2100", "HAZ-UT-POWR", "A" if i < 3 else "B")
        for i in range(1, 7):
            add(f"LB-50{i}", f"LPG LOADING BAY {i}", "Loading bay", "2100", "HAZ-LPG-LOAD", "B")
        for i in range(1, 13):
            add(f"FT-21{i:02d}", f"FLOW METER {i:02d}", "Meter", "2100", "HAZ-MET", "A" if i in (8, 9) else "B")
        for i in range(1, 25):
            add(f"ESP-{i:02d}", f"SUBMERSIBLE PUMP WELL R-{i:02d}", "ESP", "3100", f"RIM-W{i:02d}", "B")
        for i in range(1, 11):
            add(f"P-60{i:02d}", f"TRANSFER PUMP {i}", "Pump", "3100", "RIM-CPF-PUMP", "B" if i < 4 else "C")
        for i in range(1, 7):
            add(f"V-61{i}", f"TEST SEPARATOR {i}", "Vessel", "3100", "RIM-CPF-SEP", "B")
        for i in range(1, 5):
            add(f"H-62{i}", f"CRUDE HEATER {i}", "Heater", "3100", "RIM-CPF-HEAT", "B")
        for i in range(1, 4):
            add(f"G-63{i}", f"FIELD GENERATOR {i}", "Generator", "3100", "RIM-UT-POWR", "A" if i == 1 else "B")
        eq = pd.DataFrame(rows)
        eq["EQUNR"] = [f"{10_000_000 + 7 * i + int(r.integers(0, 6)):018d}" for i in range(len(eq))]
        eq["ILOAN"] = [f"{i + 1:012d}" for i in range(len(eq))]
        self.equip = eq
        self.sap["EQUI"] = pd.DataFrame({"MANDT": w.CLIENT, "EQUNR": eq.EQUNR, "EQTYP": "M", "EQART": eq.CLASS.str.upper().str[:10], "INVNR": eq.TAG})
        types = eq.CLASS.drop_duplicates()
        self.sap["T370K_T"] = pd.DataFrame({"MANDT": w.CLIENT, "SPRAS": "E", "EQART": types.str.upper().str[:10], "EARTX": types.str[:20]})
        self.sap["EQKT"] = pd.DataFrame({"MANDT": w.CLIENT, "EQUNR": eq.EQUNR, "SPRAS": "E", "EQKTX": eq.NAME.str[:40]})
        self.sap["EQUZ"] = pd.DataFrame({"MANDT": w.CLIENT, "EQUNR": eq.EQUNR, "DATBI": "99991231", "EQLFN": "001", "ILOAN": eq.ILOAN})
        self.sap["ILOA"] = pd.DataFrame({"MANDT": w.CLIENT, "ILOAN": eq.ILOAN, "TPLNR": eq.TPLNR, "SWERK": eq.WERKS, "ABCKZ": eq.ABCKZ})
        self.equnr = dict(zip(eq.TAG, eq.EQUNR))

    # ---- maintenance ----------------------------------------------------------------------------
    MTBF = {"Compressor": 150, "Turbine": 210, "Pump": 260, "Exchanger": 900, "Vessel": 1500, "Valve": 1100, "Generator": 190,
            "Loading bay": 240, "Meter": 500, "ESP": 520, "Heater": 380}
    REPAIR_H = {"Compressor": 9, "Turbine": 12, "Pump": 14, "Exchanger": 30, "Vessel": 36, "Valve": 10, "Generator": 11, "Loading bay": 8, "Meter": 5, "ESP": 70, "Heater": 16}
    PM_CYCLE = {"Compressor": 30, "Turbine": 60, "Pump": 90, "Exchanger": 180, "Vessel": 365, "Valve": 180, "Generator": 30, "Loading bay": 60, "Meter": 90, "ESP": 180, "Heater": 90}

    def maintenance(self) -> None:
        r, orders = self.rng, []
        for _, e in self.equip.iterrows():
            cycle = self.PM_CYCLE[e.CLASS]
            d = w.START + timedelta(days=int(r.integers(0, cycle)))
            while d <= w.END + timedelta(days=30):
                created = max(w.START, d - timedelta(days=int(r.integers(10, 25))))
                slip = int(r.choice([0, 1, 2, 3, 5, 9, 16, 30], p=[.30, .18, .13, .10, .11, .08, .06, .04]))
                if created <= w.END:
                    done = d + timedelta(days=slip)
                    orders.append(dict(kind="PM02", eq=e, created=created, due=d, done=done if done <= w.END else None, hours=0.0, start=None, end=None,
                                       text=f"PM {cycle}D {e.TAG}"))
                d += timedelta(days=cycle)
            t = datetime(w.START.year, 1, 1) + timedelta(days=float(r.exponential(self.MTBF[e.CLASS])))
            while t.date() <= w.END:
                hours = float(np.clip(r.lognormal(np.log(self.REPAIR_H[e.CLASS]), 0.6), 1.0, 400))
                planted = e.TAG == w.SEAL.equipment and date(2025, 12, 1) <= t.date() <= date(2026, 5, 15)
                if not planted:
                    end = t + timedelta(hours=hours)
                    orders.append(dict(kind="PM01", eq=e, created=t.date(), due=t.date() + timedelta(days=5), done=end.date() if end.date() <= w.END else None,
                                       hours=hours, start=t, end=end if end.date() <= w.END else None, text=f"BREAKDOWN {e.TAG}"))
                t += timedelta(days=float(r.exponential(self.MTBF[e.CLASS])) + hours / 24)
        s = w.SEAL
        ev = self.equip[self.equip.TAG == s.equipment].iloc[0]
        t0 = datetime(s.trip.year, s.trip.month, s.trip.day, 3, 40)
        t1 = datetime(s.back_online.year, s.back_online.month, s.back_online.day, 5, 10)
        orders.append(dict(kind="PM01", eq=ev, created=s.leak_alarm, due=s.need_by, done=s.back_online, hours=(t1 - t0).total_seconds() / 3600,
                           start=t0, end=t1, text=f"{s.equipment} DRY GAS SEAL FAILURE", event=True))
        # the planned inspection the seal had been bought for
        orders.append(dict(kind="PM02", eq=ev, created=date(2025, 10, 27), due=s.need_by, done=s.back_online, hours=0.0, start=None, end=None,
                           text=f"{s.equipment} PLANNED SEAL CHANGE", planned=True))
        k303 = self.equip[self.equip.TAG == "K-303"].iloc[0]
        orders.append(dict(kind="PM02", eq=k303, created=date(2025, 9, 30), due=s.last_spare_used, done=s.last_spare_used, hours=0.0, start=None, end=None,
                           text="K-303 DRY GAS SEAL CHANGE", shelf=True))
        orders.sort(key=lambda o: (o["created"], o["eq"].TAG, o["kind"]))
        for i, o in enumerate(orders):
            o["AUFNR"] = f"{4_000_100 + i:012d}"
            o["QMNUM"] = f"{10_000_100 + i:012d}" if o["kind"] == "PM01" else ""
            if o.get("event"):
                self.event_ids |= {"maintenance_order": o["AUFNR"], "notification": o["QMNUM"]}
            if o.get("planned"):
                self.event_ids["planned_order"] = o["AUFNR"]
            if o.get("shelf"):
                self.event_ids["shelf_order"] = o["AUFNR"]
        self.orders = orders
        cc = {"2100": "0000210020", "3100": "0000310020"}
        self.sap["AUFK"] = pd.DataFrame([{"MANDT": w.CLIENT, "AUFNR": o["AUFNR"], "AUART": o["kind"], "AUTYP": "30", "BUKRS": w.COMPANY_OF_PLANT[o["eq"].WERKS],
                                          "WERKS": o["eq"].WERKS, "ERDAT": dats(o["created"]), "IDAT2": dats(o["done"]), "KTEXT": o["text"][:40], "KOSTV": cc[o["eq"].WERKS]} for o in orders])
        self.sap["AFIH"] = pd.DataFrame([{"MANDT": w.CLIENT, "AUFNR": o["AUFNR"], "EQUNR": o["eq"].EQUNR, "PRIOK": "1" if o["kind"] == "PM01" else "3",
                                          "QMNUM": o["QMNUM"], "WARPL": "" if o["kind"] == "PM01" else f"{int(o['eq'].EQUNR[-7:]):012d}"} for o in orders])
        self.sap["AFKO"] = pd.DataFrame([{"MANDT": w.CLIENT, "AUFNR": o["AUFNR"], "GSTRP": dats(o["due"] - timedelta(days=2)), "GLTRP": dats(o["due"]), "GETRI": dats(o["done"])} for o in orders])
        bd = [o for o in orders if o["kind"] == "PM01"]
        self.sap["QMEL"] = pd.DataFrame([{"MANDT": w.CLIENT, "QMNUM": o["QMNUM"], "QMART": "M1", "QMTXT": o["text"][:40], "QMDAT": dats(o["created"]), "PRIOK": "1", "AUFNR": o["AUFNR"]} for o in bd])
        self.sap["QMIH"] = pd.DataFrame([{"MANDT": w.CLIENT, "QMNUM": o["QMNUM"], "EQUNR": o["eq"].EQUNR, "MSAUS": "X", "AUSVN": dats(o["start"].date()), "AUZTV": o["start"].strftime("%H%M%S"),
                                          "AUSBS": dats(o["end"].date()) if o["end"] else "00000000", "AUZTB": o["end"].strftime("%H%M%S") if o["end"] else "000000",
                                          "EAUSZT": round(o["hours"], 2) if o["end"] else 0.0} for o in bd])

    # ---- production ------------------------------------------------------------------------------
    def production(self) -> None:
        r, n = self.rng, len(self.days)

        def ar1(phi, sd):
            e, x = r.normal(0, sd, n), np.zeros(n)
            for i in range(1, n):
                x[i] = phi * x[i - 1] + e[i]
            return 1 + x

        deferral: list[dict] = []
        gas_loss = np.zeros(n)
        idx = {d: i for i, d in enumerate(self.days)}
        base_gas = w.PRODUCTS["Sales gas"][2]
        lost_per_hour = (base_gas - w.SEAL.remaining_gas_capacity) / 24

        def spread(start: datetime, end: datetime, per_hour: float, reason: str, tag: str):
            t = start
            while t < end:
                nxt = min(end, datetime(t.year, t.month, t.day) + timedelta(days=1))
                if t.date() in idx:
                    loss = per_hour * (nxt - t).total_seconds() / 3600
                    gas_loss[idx[t.date()]] += loss
                    deferral.append({"DEFER_DATE": t.date(), "PLANT": "2100", "REASON": reason, "EQUIPMENT_TAG": tag, "GAS_MMSCF": round(loss, 3)})
                t = nxt

        for o in self.orders:
            if o.get("event"):
                rental = datetime(w.SEAL.rental_from.year, w.SEAL.rental_from.month, w.SEAL.rental_from.day)
                spread(o["start"], rental, lost_per_hour, "Compressor outage", o["eq"].TAG)
                spread(rental, o["end"], lost_per_hour - w.SEAL.rental_gas_capacity / 24, "Compressor outage", o["eq"].TAG)
            elif o["kind"] == "PM01" and o["eq"].CLASS in ("Compressor", "Turbine") and o["end"]:
                spread(o["start"], o["end"], lost_per_hour, "Compressor outage", o["eq"].TAG)
            elif o["kind"] == "PM01" and o["eq"].CLASS == "Generator" and o["eq"].WERKS == "2100" and o["end"] and r.random() < .35:
                spread(o["start"], min(o["end"], o["start"] + timedelta(hours=6)), 2.1, "Power interruption", o["eq"].TAG)
        spread(datetime(2025, 10, 11), datetime(2025, 10, 17), 124 / 24, "Planned turnaround", "K-302")
        self.deferral = deferral

        gas = np.clip(base_gas * ar1(.8, .006) - gas_loss, 120, None)
        ratio = gas / base_gas
        cond = 11500 * ratio * ar1(.7, .006)
        lpg = 780 * ratio * ar1(.7, .008)
        oil = 21000 * np.exp(-0.00011 * np.arange(n)) * ar1(.85, .007)
        esp_down = np.zeros(n)
        for o in self.orders:
            if o["kind"] == "PM01" and o["eq"].CLASS == "ESP" and o["end"]:
                a, b = o["start"].date(), o["end"].date()
                for d in self.days[idx[a]: idx.get(b, n - 1) + 1]:
                    esp_down[idx[d]] += 620 * min(1, o["hours"] / 24 / max(1, (b - a).days + 1))
        oil = oil - esp_down
        assoc = 18 * oil / 21000
        flare = np.clip(1.15 * ar1(.6, .06), .4, None)
        s = w.SEAL
        for d in self.days:
            if s.trip <= d < s.back_online:
                k = (d - s.trip).days
                flare[idx[d]] += 14.0 if k < 2 else (3.4 + float(r.normal(0, .3)))
        rim_flare = np.clip(.62 * ar1(.6, .07), .2, None)
        rows = []
        for i, d in enumerate(self.days):
            gl = gas_loss[i]
            for product, vol, dvol in (("Sales gas", gas[i], gl), ("Condensate", cond[i], 11500 * gl / base_gas), ("LPG", lpg[i], 780 * gl / base_gas)):
                rows.append({"PROD_DATE": d, "PLANT": "2100", "PRODUCT": product, "UOM": w.PRODUCTS[product][1], "VOLUME": round(vol, 3), "DEFERRED": round(dvol, 3),
                             "FLARED_MMSCF": round(flare[i], 3) if product == "Sales gas" else 0.0})
            for product, vol, dvol in (("Crude oil", oil[i], esp_down[i]), ("Associated gas", assoc[i], 18 * esp_down[i] / 21000)):
                rows.append({"PROD_DATE": d, "PLANT": "3100", "PRODUCT": product, "UOM": w.PRODUCTS[product][1], "VOLUME": round(vol, 3), "DEFERRED": round(dvol, 3),
                             "FLARED_MMSCF": round(rim_flare[i], 3) if product == "Associated gas" else 0.0})
        self.prod = pd.DataFrame(rows)
        self.other["production_daily"] = self.prod.copy()
        self.other["deferment_log"] = pd.DataFrame(deferral)

        # LPG leaves by truck, weighed in and out
        t, k = [], 0
        for i, d in enumerate(self.days):
            left = lpg[i]
            while left > 8:
                net = round(min(left, float(r.normal(29.4, .5))), 2)
                tare = round(float(r.normal(17.6, .35)), 2)
                k += 1
                t.append({"TICKET": f"LT{k:07d}", "LOAD_DATE": d, "BAY": f"LB-50{int(r.integers(1, 7))}", "GROSS_T": round(net + tare, 2), "TARE_T": tare, "NET_T": net})
                left -= net
        self.other["truck_tickets"] = pd.DataFrame(t)

        # plant meters, tonnes per day; true flows close exactly, readings carry random error and one drift
        sg, ce = gas * 21.5, cond * .1191
        lp = lpg.copy()
        fg, fl, wt = 14 * 21.5 * ratio * ar1(.5, .01), flare * 21.5, 240 * ratio * ar1(.5, .02)
        lean = sg + fg + fl
        stab = ce * .062 * ar1(.5, .01)
        raw = ce + stab
        wet = lean + lp - stab
        inlet = wet + raw + wt
        flows = [("FT-2101", "Inlet", inlet, .020), ("FT-2102", "Wet gas", wet, .015), ("FT-2103", "Raw condensate", raw, .015), ("FT-2104", "Produced water", wt, .030),
                 ("FT-2105", "Lean gas", lean, .010), ("FT-2106", "LPG product", lp, .010), ("FT-2107", "Stabiliser gas", stab, .030), ("FT-2108", "Condensate export", ce, .0035),
                 ("FT-2109", "Sales gas export", sg, .005), ("FT-2110", "Fuel gas", fg, .015), ("FT-2111", "Flare", fl, .050), ("FT-2112", "LPG weighbridge", lp, .003)]
        dr, out, truth = w.DRIFT, [], []
        for tag, name, x, u in flows:
            read = x * (1 + r.normal(0, u / 1.96, n))
            if tag == dr.meter:
                for i, d in enumerate(self.days):
                    if dr.start <= d < dr.recalibrated:
                        read[i] *= 1 + dr.drift_per_day * ((d - dr.start).days + 1)
            for i, d in enumerate(self.days):
                out.append({"READ_DATE": d, "METER": tag, "STREAM": name, "TONNES": round(read[i], 2), "UNCERTAINTY": u})
                truth.append({"READ_DATE": d, "METER": tag, "TRUE_TONNES": round(x[i], 3)})
        self.other["meter_daily"] = pd.DataFrame(out)
        cal = [{"METER": dr.meter, "CALIBRATED_ON": dr.recalibrated, "FOUND_ERROR_PCT": round(100 * dr.drift_per_day * (dr.recalibrated - dr.start).days, 2)}]
        found = np.random.default_rng(self.seed + 2)
        for j, (tag, *_rest) in enumerate(flows):
            cal += [{"METER": tag, "CALIBRATED_ON": d, "FOUND_ERROR_PCT": round(float(found.normal(0, .08)), 2)}
                    for d in (date(2025, 3, 3) + timedelta(days=4 * j), date(2025, 9, 1) + timedelta(days=4 * j), date(2026, 3, 30) + timedelta(days=4 * j))]
        self.other["meter_calibration"] = pd.DataFrame(cal).sort_values(["CALIBRATED_ON", "METER"]).reset_index(drop=True)
        self.meter_truth = pd.DataFrame(truth)

    # ---- purchasing --------------------------------------------------------------------------------
    def purchasing(self) -> None:
        r, m = self.rng, self.materials
        weights = np.where(m.CRIT, .55, 1.0) * np.where(m.MATKL.isin(["CONS", "PIPE", "FILT", "SAFE", "CHEM"]), 1.5, 1.0)
        weights = np.where(m.MATNR == w.SEAL.material, 0, weights)
        weights = weights / weights.sum()
        open_orders = {p: [o for o in self.orders if o["eq"].WERKS == p] for p in ("2100", "3100")}
        due = {p: np.array([o["due"].toordinal() for o in open_orders[p]]) for p in open_orders}
        pos: list[dict] = []
        for d in self.days:
            for _ in range(int(r.poisson(5.2 if d.weekday() not in (5, 6) else 1.0))):
                plant = "2100" if r.random() < .64 else "3100"
                first = m.iloc[int(r.choice(len(m), p=weights))]
                pool = m[(m.supplier == first.supplier) & (m.MATNR != w.SEAL.material)]
                take = pool.sample(min(len(pool), int(r.choice([1, 2, 3, 4], p=[.42, .30, .18, .10]))), random_state=int(r.integers(1 << 31)))
                pos.append({"date": d, "plant": plant, "supplier": first.supplier, "items": take, "event": False})
        s = w.SEAL
        pos.append({"date": s.po_date, "plant": "2100", "supplier": s.supplier, "items": m[m.MATNR == s.material], "event": True})
        # earlier purchases of the same seal type family, so the supplier has a history to learn from
        pos.sort(key=lambda p: (p["date"], p["event"]))
        ekko, ekpo, eket, ekbe, resb = [], [], [], [], []
        rs = 0
        for i, p in enumerate(pos):
            ebeln = f"{4500010100 + i}"
            sup = self.suppliers[p["supplier"]]
            waers = "USD" if p["event"] else CURRENCY_OF_COUNTRY.get(sup["country"], "USD")
            ekko.append({"MANDT": w.CLIENT, "EBELN": ebeln, "BUKRS": w.COMPANY_OF_PLANT[p["plant"]], "BSART": "NB", "BEDAT": dats(p["date"]), "LIFNR": p["supplier"], "EKORG": "SB01",
                         "EKGRP": f"{int(r.integers(1, 7)):03d}", "WAERS": waers, "INCO1": r.choice(["DAP", "CIF", "FCA", "EXW"])})
            for j, it in enumerate(p["items"].itertuples()):
                ebelp = f"{(j + 1) * 10:05d}"
                qty = 1 if p["event"] else int(max(1, r.geometric(.075 if it.PRICE < 800 else .11 if it.PRICE < 3000 else .27 if it.PRICE < 12000 else .55)))
                price = it.PRICE / self.fx(waers, p["date"])
                netpr = round(price * float(r.normal(1, .03)), 2) if not p["event"] else s.price_usd
                promised_days = max(3, int(round(it.PLIFZ * float(r.uniform(.9, 1.12)))))
                if p["event"]:
                    promised, actual, need = s.promised, s.received, s.need_by
                else:
                    promised = p["date"] + timedelta(days=promised_days)
                    slack = 1.0 if sup["category"] in ("Seals", "Rotating", "Bearings") else .945
                    ratio = sup["median"] * slack * float(np.exp(r.normal(0, sup["sigma"] * (1.25 if it.CRIT else 1))))
                    actual = p["date"] + timedelta(days=max(1, int(round(promised_days * ratio))))
                    need = None
                    if r.random() < (.62 if it.CRIT else .30):
                        need = promised + timedelta(days=int(r.integers(-3, 26)))
                closed = actual <= w.END
                # buyers often move the delivery date once a line is known to be late; SLFDT keeps the promise
                eindt = promised
                if (actual > promised and r.random() < .62 and not p["event"]) and (promised + timedelta(days=2) <= w.END):
                    eindt = min(actual, w.END + timedelta(days=int(r.integers(5, 40)))) if closed else promised + timedelta(days=int(r.integers(7, 35)))
                ekpo.append({"MANDT": w.CLIENT, "EBELN": ebeln, "EBELP": ebelp, "LOEKZ": "", "MATNR": it.MATNR, "TXZ01": it.MAKTX[:40], "WERKS": p["plant"], "MATKL": it.MATKL, "MENGE": qty, "MEINS": "EA",
                             "NETPR": netpr, "PEINH": 1, "NETWR": round(netpr * qty, 2), "KNTTP": "", "PSTYP": "0", "ELIKZ": "X" if closed else ""})
                parts = [(actual, qty)]
                if closed and qty > 1 and r.random() < .22:
                    a = int(r.integers(1, qty))
                    parts = [(max(p["date"], actual - timedelta(days=int(r.integers(3, 15)))), a), (actual, qty - a)]
                eket.append({"MANDT": w.CLIENT, "EBELN": ebeln, "EBELP": ebelp, "ETENR": "0001", "EINDT": dats(eindt), "SLFDT": dats(promised), "MENGE": qty,
                             "WEMNG": sum(q for g, q in parts if g <= w.END)})
                order = ""
                if need is not None:
                    if p["event"]:
                        order = self.event_ids["planned_order"]
                    else:
                        arr = due[p["plant"]]
                        order = open_orders[p["plant"]][int(np.argmin(np.abs(arr - need.toordinal())))]["AUFNR"]
                    rs += 1
                    resb.append({"MANDT": w.CLIENT, "RSNUM": f"{rs:010d}", "RSPOS": "0001", "MATNR": it.MATNR, "WERKS": p["plant"], "BDTER": dats(need), "BDMNG": qty, "AUFNR": order,
                                 "EBELN": ebeln, "EBELP": ebelp})
                ref = {"EBELN": ebeln, "EBELP": ebelp, "LIFNR": p["supplier"], "MATNR": it.MATNR, "WERKS": p["plant"]}
                bukrs = w.COMPANY_OF_PLANT[p["plant"]]
                for g, q in parts:
                    if g > w.END:
                        continue
                    usd = round(netpr * q * self.fx(waers, g), 2)
                    doc = self.post("WE", g, bukrs, [("Materials inventory", usd, ref), ("GR/IR clearing", -usd, ref)], waers, text=f"GR {it.MAKTX}")
                    ekbe.append({"MANDT": w.CLIENT, "EBELN": ebeln, "EBELP": ebelp, "ZEKKN": "00", "VGABE": "1", "GJAHR": f"{g.year}", "BELNR": doc, "BUZEI": "0001", "BEWTP": "E", "BWART": "101",
                                 "BUDAT": dats(g), "MENGE": q, "DMBTR": usd, "WRBTR": round(netpr * q, 2), "WAERS": waers, "SHKZG": "S"})
                    if p["event"]:
                        self.event_ids["goods_receipt"] = doc
                    inv = g + timedelta(days=int(r.integers(2, 26)))
                    if inv <= w.END and r.random() < .985:
                        var = usd * (1 + (float(r.normal(0, .02)) if r.random() < .05 else 0))
                        doc = self.post("RE", inv, bukrs, [("GR/IR clearing", var, ref), ("Trade payables", -var, ref)], waers, text=f"INV {it.MAKTX}")
                        ekbe.append({"MANDT": w.CLIENT, "EBELN": ebeln, "EBELP": ebelp, "ZEKKN": "00", "VGABE": "2", "GJAHR": f"{inv.year}", "BELNR": doc, "BUZEI": "0001", "BEWTP": "Q", "BWART": "",
                                     "BUDAT": dats(inv), "MENGE": q, "DMBTR": round(var, 2), "WRBTR": round(var / self.fx(waers, inv), 2), "WAERS": waers, "SHKZG": "S"})
                if p["event"]:
                    self.event_ids["purchase_order"] = ebeln
        self._po = {"EKKO": ekko, "EKPO": ekpo, "EKET": eket, "EKBE": ekbe}
        self.sap["RESB"] = pd.DataFrame(resb)
        self._next_po = 4500010100 + len(pos)

    # ---- costs ----------------------------------------------------------------------------------------
    def service_po(self, d: date, plant: str, account: str, usd: float, supplier: str, text: str, kostl: str, aufnr: str = "") -> None:
        """A service order with its acceptance (cost) and, later, its invoice."""
        r = self.rng
        ebeln, ebelp = f"{self._next_po}", "00010"
        self._next_po += 1
        ordered = max(w.START, d - timedelta(days=int(r.integers(4, 30))))
        waers = CURRENCY_OF_COUNTRY.get(self.suppliers[supplier]["country"], "USD")
        amount = round(usd / self.fx(waers, d), 2)
        bukrs = w.COMPANY_OF_PLANT[plant]
        self._po["EKKO"].append({"MANDT": w.CLIENT, "EBELN": ebeln, "BUKRS": bukrs, "BSART": "FO", "BEDAT": dats(ordered), "LIFNR": supplier, "EKORG": "SB01", "EKGRP": "007", "WAERS": waers, "INCO1": ""})
        self._po["EKPO"].append({"MANDT": w.CLIENT, "EBELN": ebeln, "EBELP": ebelp, "LOEKZ": "", "MATNR": "", "TXZ01": text[:40], "WERKS": plant, "MATKL": "SERV", "MENGE": 1, "MEINS": "AU",
                                 "NETPR": amount, "PEINH": 1, "NETWR": amount, "KNTTP": "F" if aufnr else "K", "PSTYP": "9", "ELIKZ": "X"})
        self._po["EKET"].append({"MANDT": w.CLIENT, "EBELN": ebeln, "EBELP": ebelp, "ETENR": "0001", "EINDT": dats(d), "SLFDT": dats(d), "MENGE": 1, "WEMNG": 1})
        ref = {"EBELN": ebeln, "EBELP": ebelp, "LIFNR": supplier, "WERKS": plant}
        cost = ref | {"KOSTL": kostl, "AUFNR": aufnr}
        doc = self.post("WE", d, bukrs, [(account, usd, cost), ("GR/IR clearing", -usd, ref)], waers, text=text)
        self._po["EKBE"].append({"MANDT": w.CLIENT, "EBELN": ebeln, "EBELP": ebelp, "ZEKKN": "01", "VGABE": "1", "GJAHR": f"{d.year}", "BELNR": doc, "BUZEI": "0001", "BEWTP": "E", "BWART": "101",
                                 "BUDAT": dats(d), "MENGE": 1, "DMBTR": round(usd, 2), "WRBTR": amount, "WAERS": waers, "SHKZG": "S"})
        inv = d + timedelta(days=int(r.integers(5, 32)))
        if inv <= w.END and r.random() < .98:
            doc = self.post("RE", inv, bukrs, [("GR/IR clearing", usd, ref), ("Trade payables", -usd, ref)], waers, text=f"INV {text}")
            self._po["EKBE"].append({"MANDT": w.CLIENT, "EBELN": ebeln, "EBELP": ebelp, "ZEKKN": "01", "VGABE": "2", "GJAHR": f"{inv.year}", "BELNR": doc, "BUZEI": "0001", "BEWTP": "Q", "BWART": "",
                                     "BUDAT": dats(inv), "MENGE": 1, "DMBTR": round(usd, 2), "WRBTR": round(usd / self.fx(waers, inv), 2), "WAERS": waers, "SHKZG": "S"})

    def costs(self) -> None:
        r = self.rng
        cc_ops = {"2100": "0000210010", "3100": "0000310010"}
        cc_mnt = {"2100": ["0000210020", "0000210030"], "3100": ["0000310020"]}
        cc_log = {"2100": "0000210050", "3100": "0000310030"}
        cc_hse = {"2100": "0000210060", "3100": "0000310040"}
        orders = {p: [o for o in self.orders if o["eq"].WERKS == p] for p in ("2100", "3100")}
        starts = {p: np.array([o["created"].toordinal() for o in orders[p]]) for p in orders}
        cat = self.by_category
        texts = {"Maintenance services": ["CREW CALL OUT", "INSPECTION CAMPAIGN", "SCAFFOLDING", "VIBRATION SURVEY", "WELDING CREW", "TECHNICAL ASSISTANCE"],
                 "Equipment rental": ["CRANE RENTAL", "AIR COMPRESSOR RENTAL", "GENSET RENTAL", "FORKLIFT RENTAL"], "Logistics and trucking": ["LPG HAULAGE", "CREW TRANSPORT", "CUSTOMS CLEARANCE", "YARD HANDLING"],
                 "Expedited freight": ["AIR FREIGHT", "COURIER"], "HSE and environment": ["WASTE DISPOSAL", "AIR MONITORING", "SAFETY TRAINING"]}
        season = lambda m: 1 + .025 * np.sin(2 * np.pi * (m.month - 4) / 12)
        for m in month_starts():
            last = month_end(m)
            span = (last - m).days + 1
            growth = 1.02 if m.year == 2026 else 1.0
            for plant in ("2100", "3100"):
                bukrs = w.COMPANY_OF_PLANT[plant]
                for account, k in w.RUN_RATE[plant].items():
                    sd = .16 if account in ("Expedited freight", "Equipment rental") else .045
                    total = round(k * 1000 * growth * season(m) * float(np.exp(r.normal(0, sd))), 2)
                    if account in ("Operations labour", "Overtime"):
                        parts = self.split(total, 24 if account == "Operations labour" else 10, .4)
                        for usd in parts:
                            kostl = r.choice([cc_ops[plant], *cc_mnt[plant], cc_log[plant], cc_hse[plant]], p=[.5, .2, .1, .12, .08] if plant == "2100" else [.55, .25, .12, .08])
                            self.post("SA", last, bukrs, [(account, usd, {"KOSTL": kostl, "WERKS": plant}), ("Accrued payroll", -usd, {"WERKS": plant})], text=f"PAYROLL {m:%m.%Y}")
                    elif account in ("Maintenance materials", "Chemicals"):
                        groups = ["CHEM"] if account == "Chemicals" else ["SEAL", "BEAR", "VALV", "ROTA", "INST", "ELEC", "PIPE", "FILT", "CONS"]
                        pool = self.materials[self.materials.MATKL.isin(groups) & (self.materials.MATNR != w.SEAL.material)]
                        for usd in self.split(total, 150 if account == "Maintenance materials" else 45):
                            d = m + timedelta(days=int(r.integers(0, span)))
                            it = pool.iloc[int(r.integers(len(pool)))]
                            aufnr = ""
                            if account == "Maintenance materials":
                                near = np.flatnonzero(np.abs(starts[plant] - d.toordinal()) <= 12)
                                if len(near):
                                    aufnr = orders[plant][int(r.choice(near))]["AUFNR"]
                            ref = {"MATNR": it.MATNR, "WERKS": plant}
                            kostl = r.choice(cc_mnt[plant]) if account == "Maintenance materials" else cc_ops[plant]
                            self.post("WA", d, bukrs, [(account, usd, ref | {"KOSTL": kostl, "AUFNR": aufnr}), ("Materials inventory", -usd, ref)], text=f"ISSUE {it.MAKTX}")
                    elif account == "Fuel and power":
                        for usd in self.split(total, 4, .2):
                            sup = cat["Energy"][0]
                            self.post("KR", last, bukrs, [(account, usd, {"KOSTL": "0000210040" if plant == "2100" else cc_ops[plant], "WERKS": plant, "LIFNR": sup}),
                                                          ("Trade payables", -usd, {"LIFNR": sup, "WERKS": plant})], "AED", text=f"POWER SUPPLY {m:%m.%Y}")
                    else:
                        n = {"Maintenance services": 38, "Equipment rental": 9, "Logistics and trucking": 22, "Expedited freight": 3, "HSE and environment": 9}[account]
                        sup_cat = {"Maintenance services": "Services", "Equipment rental": "Rental", "Logistics and trucking": "Logistics", "Expedited freight": "Logistics", "HSE and environment": "Safety"}[account]
                        kostl = {"Maintenance services": None, "Equipment rental": cc_ops[plant], "Logistics and trucking": cc_log[plant], "Expedited freight": cc_log[plant], "HSE and environment": cc_hse[plant]}[account]
                        for usd in self.split(total, n):
                            d = m + timedelta(days=int(r.integers(0, span)))
                            aufnr = ""
                            if account == "Maintenance services":
                                near = np.flatnonzero(np.abs(starts[plant] - d.toordinal()) <= 12)
                                aufnr = orders[plant][int(r.choice(near))]["AUFNR"] if len(near) else ""
                            self.service_po(d, plant, account, usd, r.choice(cat[sup_cat]), r.choice(texts[account]), kostl or r.choice(cc_mnt[plant]), aufnr)
            for account, k in w.RUN_RATE["1000"].items():
                total = round(k * 1000 * growth * float(np.exp(r.normal(0, .05))), 2)
                if account == "Head office salaries":
                    for usd in self.split(total, 10, .4):
                        kostl = r.choice([c[0] for c in w.COST_CENTRES if c[3] == "1000"])
                        self.post("SA", last, "1000", [(account, usd, {"KOSTL": kostl, "WERKS": "1000"}), ("Accrued payroll", -usd, {"WERKS": "1000"})], "AED", text=f"PAYROLL {m:%m.%Y}")
                else:
                    sup = cat[{"Professional fees": "Professional", "IT and licences": "IT", "Travel": "Logistics"}[account]][0]
                    kostl = {"Professional fees": "0000100010", "IT and licences": "0000100040", "Travel": "0000100050"}[account]
                    for usd in self.split(total, 8):
                        d = m + timedelta(days=int(r.integers(0, span)))
                        self.post("KR", d, "1000", [(account, usd, {"KOSTL": kostl, "WERKS": "1000", "LIFNR": sup}), ("Trade payables", -usd, {"LIFNR": sup, "WERKS": "1000"})], "AED", text=account.upper())
        self.event_costs()

    def event_costs(self) -> None:
        """What the late seal added to March and April 2026, posted to the breakdown order."""
        o, r, s = self.event_ids["maintenance_order"], self.rng, w.SEAL
        mech, ops, log = "0000210020", "0000210010", "0000210050"
        self.service_po(date(2026, 3, 5), "2100", "Equipment rental", 148_000.0, "0000100024", "RENTAL COMPRESSOR MOBILISATION", ops, o)
        for day, n in ((date(2026, 3, 13), 7), (date(2026, 3, 20), 7), (date(2026, 3, 24), 4)):
            self.service_po(day, "2100", "Equipment rental", 28_500.0 * n, "0000100024", f"RENTAL COMPRESSOR {n} DAYS", ops, o)
        self.service_po(date(2026, 3, 27), "2100", "Equipment rental", 92_000.0, "0000100024", "RENTAL COMPRESSOR DEMOBILISATION", ops, o)
        self.service_po(date(2026, 3, 6), "2100", "Maintenance services", 118_400.0, "0000100042", "OEM SEAL SPECIALIST STANDBY", mech, o)
        self.service_po(date(2026, 3, 21), "2100", "Maintenance services", 204_750.0, "0000100042", "SEAL CHANGE AND ALIGNMENT CREW", mech, o)
        self.service_po(date(2026, 3, 12), "2100", "Maintenance services", 66_300.0, "0000100028", "SHAFT INSPECTION AND BALANCING", mech, o)
        self.service_po(date(2026, 3, 18), "2100", "Expedited freight", 96_200.0, "0000100022", "CHARTER AIR FREIGHT SEAL", log, o)
        for m, usd in ((date(2026, 2, 28), 21_600.0), (date(2026, 3, 31), 163_800.0)):
            for part in self.split(usd, 6, .3):
                self.post("SA", m, "2000", [("Overtime", part, {"KOSTL": mech, "WERKS": "2100", "AUFNR": o}), ("Accrued payroll", -part, {"WERKS": "2100"})], text=f"OVERTIME {s.equipment}")
        # the last seal on the shelf went into K-303 a week before the order; the late one went into K-301
        for day, order in ((s.last_spare_used, self.event_ids["shelf_order"]), (s.received, o)):
            self.post("WA", day, "2000", [("Maintenance materials", s.price_usd, {"KOSTL": mech, "WERKS": "2100", "AUFNR": order, "MATNR": s.material}),
                                          ("Materials inventory", -s.price_usd, {"WERKS": "2100", "MATNR": s.material})], text=f"ISSUE {s.material_text}")

    def revenue(self) -> None:
        r = self.rng
        price = {p: v[4] for p, v in w.PRODUCTS.items()}
        level = {p: 1.0 for p in price}
        cond = self.other["meter_daily"]
        cond = cond[cond.METER == w.DRIFT.meter].set_index("READ_DATE").TONNES
        by = {(p, d): v for p, d, v in zip(self.prod.PRODUCT, self.prod.PROD_DATE, self.prod.VOLUME)}
        self.price_log = []
        for m in month_starts():
            for p in level:
                level[p] *= float(np.exp(r.normal(0, .004 if "gas" in p.lower() else .022)))
            last = month_end(m)
            cuts = sorted({min(last, m + timedelta(days=x)) for x in (7, 15, 23, 40)})
            a = m
            for b in cuts:
                days = [a + timedelta(days=i) for i in range((b - a).days + 1)]
                for p, (plant, *_rest) in w.PRODUCTS.items():
                    # condensate is invoiced on the export meter, so a meter that reads low invoices low
                    vol = sum(float(cond[d]) / .1191 for d in days) if p == "Condensate" else sum(by[(p, d)] for d in days)
                    unit = round(price[p] * level[p], 4)
                    usd = round(vol * unit, 2)
                    self.price_log.append({"PRODUCT": p, "FROM": a, "TO": b, "UNIT_PRICE_USD": unit})
                    self.post("RV", b, w.COMPANY_OF_PLANT[plant], [("Trade receivables", usd, {"WERKS": plant}), (w.REVENUE_ACCOUNT[p], -usd, {"WERKS": plant})], text=f"{p.upper()} {a:%d.%m}-{b:%d.%m.%Y}")
                a = b + timedelta(days=1)

    # ---- people and safety ---------------------------------------------------------------------------------
    def people(self) -> None:
        r = np.random.default_rng(self.seed + 13)
        fam = {"2100": [("Operations", 170, .22, 6200), ("Maintenance", 150, .14, 5900), ("HSE", 28, .39, 6900), ("Logistics", 52, .12, 4300)],
               "3100": [("Operations", 118, .19, 6100), ("Maintenance", 84, .13, 5800), ("HSE", 17, .35, 6800), ("Logistics", 33, .12, 4200)],
               "1000": [("Finance", 34, .44, 8800), ("Procurement", 19, .42, 7900), ("Human resources", 14, .64, 7600), ("Digital and IT", 23, .35, 8600), ("Executive", 9, .56, 24000)]}
        emp, n = [], 0
        for plant, groups in fam.items():
            for family, count, share, pay in groups:
                for _ in range(int(count * 1.22)):
                    n += 1
                    hire = w.START - timedelta(days=int(r.integers(30, 3600))) if r.random() < .82 else w.START + timedelta(days=int(r.integers(0, 690)))
                    leave = None
                    if r.random() < .22:
                        leave = max(hire, w.START) + timedelta(days=int(r.integers(40, 720)))
                    emp.append({"PERNR": f"{20000 + n:08d}", "PLANT": plant, "JOB_FAMILY": family, "UAE_NATIONAL": bool(r.random() < share + (.05 if hire > w.START else 0)),
                                "HIRE_DATE": hire, "LEAVE_DATE": leave if leave and leave <= w.END else None, "BASE_SALARY_USD": round(float(pay * np.exp(r.normal(0, .22))), 0)})
        self.other["employees"] = pd.DataFrame(emp)
        ot = []
        for m in month_starts():
            last = month_end(m)
            for e in emp:
                if e["HIRE_DATE"] <= last and (e["LEAVE_DATE"] is None or e["LEAVE_DATE"] >= m) and e["JOB_FAMILY"] in ("Operations", "Maintenance", "Logistics"):
                    base = {"Operations": 7.5, "Maintenance": 8.5, "Logistics": 6.0}[e["JOB_FAMILY"]]
                    extra = 17.5 if (e["PLANT"] == "2100" and e["JOB_FAMILY"] == "Maintenance" and m == date(2026, 3, 1)) else 0
                    h = float(np.clip(r.gamma(1.6, base / 1.6) + (r.gamma(4, extra / 4) if extra else 0), 0, 90))
                    if h >= .5:
                        ot.append({"PERNR": e["PERNR"], "MONTH": m, "OVERTIME_HOURS": round(h, 1)})
        self.other["overtime"] = pd.DataFrame(ot)

        hours, inc, k = [], [], 0
        for m in month_starts():
            last = month_end(m)
            for plant, own, con in (("2100", 82_000, 118_000), ("3100", 51_000, 74_000), ("1000", 17_000, 2_500)):
                boost = 1.10 if (plant == "2100" and m == date(2026, 3, 1)) else 1.0
                for kind, base in (("Employee", own), ("Contractor", con)):
                    h = round(base * boost * float(np.exp(r.normal(0, .035))) * ((last - m).days + 1) / 30.4)
                    hours.append({"MONTH": m, "PLANT": plant, "WORKFORCE": kind, "HOURS": h})
                    mult = 1.35 if kind == "Contractor" else .8
                    event = 2.1 if (plant == "2100" and kind == "Contractor" and m == date(2026, 3, 1)) else 1.0
                    for typ, rate in (("Near miss", 24), ("First aid", 5.5), ("Medical treatment", .62), ("Restricted work", .27), ("Lost time injury", .16), ("Spill", .9)):
                        for _ in range(int(r.poisson(rate * mult * event * h / 1e6))):
                            k += 1
                            inc.append({"INCIDENT": f"HSE-{k:05d}", "EVENT_DATE": m + timedelta(days=int(r.integers(0, (last - m).days + 1))), "PLANT": plant, "TYPE": typ, "WORKFORCE": kind})
        self.other["hse_hours"] = pd.DataFrame(hours)
        self.other["hse_events"] = pd.DataFrame(inc).sort_values(["EVENT_DATE", "INCIDENT"]).reset_index(drop=True)

    def budget(self) -> None:
        r, rows = self.rng, []
        for m in month_starts():
            g = 1.02 if m.year == 2026 else 1.0
            for plant, accts in w.RUN_RATE.items():
                for a, k in accts.items():
                    rows.append({"MONTH": m, "PLANT": plant, "RACCT": w.GL[a], "BUDGET_USD": round(k * 1000 * g * (1 + .025 * np.sin(2 * np.pi * (m.month - 4) / 12)) * float(r.normal(1.005, .004)), 0)})
        self.other["budget"] = pd.DataFrame(rows)

    # ---- all ---------------------------------------------------------------------------------------------------
    def build(self) -> "Builder":
        self.master()
        self.equipment()
        self.maintenance()
        self.production()
        self.purchasing()
        self.costs()
        self.revenue()
        self.people()
        self.budget()
        for k, v in self._po.items():
            self.sap[k] = pd.DataFrame(v)
        self.sap["ACDOCA"] = pd.DataFrame(self.journal)
        return self


def write(b: Builder, out: Path = DATA) -> None:
    for sub in ("sap", "other", "truth"):
        (out / sub).mkdir(parents=True, exist_ok=True)
    for name, df in b.sap.items():
        df.to_parquet(out / "sap" / f"{name}.parquet", index=False)
    for name, df in b.other.items():
        df.to_parquet(out / "other" / f"{name}.parquet", index=False)
    b.meter_truth.to_parquet(out / "truth" / "meter_truth.parquet", index=False)
    pd.DataFrame(b.price_log).to_parquet(out / "truth" / "prices.parquet", index=False)
    pd.Series(b.event_ids).rename("value").rename_axis("key").reset_index().to_csv(out / "truth" / "event_ids.csv", index=False)


if __name__ == "__main__":
    import time

    t = time.time()
    built = Builder().build()
    write(built)
    total = 0
    for k, v in {**built.sap, **built.other}.items():
        total += len(v)
        print(f"{k:18s} {len(v):>8,d}")
    print(f"{total:,d} rows in {time.time() - t:.1f}s", built.event_ids)

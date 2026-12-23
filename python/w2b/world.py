"""The fictional company: sites, accounts, suppliers, materials and the one event the story follows.

Sambuk Energy does not exist. Every name, price and volume below is invented. The shape
(a gas plant, an oil field, a head office, SAP S/4HANA as the system of record) is typical
of a mid-size upstream operator.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date

SEED = 20261130
START = date(2025, 1, 1)
END = date(2026, 11, 30)
CLIENT = "100"
LEDGER = "0L"
GROUP_CURRENCY = "USD"
AED_PER_USD = 3.6725  # official peg

# ---- organisation -----------------------------------------------------------------------------
COMPANY_CODES = [
    # BUKRS, name, local currency, country
    ("1000", "Sambuk Energy", "AED", "AE"),
    ("2000", "Hazm Operating Company", "USD", "AE"),
    ("3000", "Rimal Operating Company", "USD", "AE"),
]
PLANTS = [
    # WERKS, name, BUKRS, site id used in reporting, type
    ("1000", "Head Office", "1000", "HQO", "Office"),
    ("2100", "Hazm Gas Plant", "2000", "HAZ", "Gas processing"),
    ("3100", "Rimal Field", "3000", "RIM", "Oil production"),
]
SITE_OF_PLANT = {p[0]: p[3] for p in PLANTS}
COMPANY_OF_PLANT = {p[0]: p[2] for p in PLANTS}

COST_CENTRES = [
    # KOSTL, name, department, WERKS
    ("0000210010", "Gas operations", "Operations", "2100"),
    ("0000210020", "Mechanical maintenance", "Maintenance", "2100"),
    ("0000210030", "Instrument and electrical", "Maintenance", "2100"),
    ("0000210040", "Utilities and power", "Operations", "2100"),
    ("0000210050", "LPG loading and logistics", "Supply chain", "2100"),
    ("0000210060", "HSE Hazm", "HSE", "2100"),
    ("0000310010", "Field operations", "Operations", "3100"),
    ("0000310020", "Field maintenance", "Maintenance", "3100"),
    ("0000310030", "Field logistics", "Supply chain", "3100"),
    ("0000310040", "HSE Rimal", "HSE", "3100"),
    ("0000100010", "Finance and accounting", "Finance", "1000"),
    ("0000100020", "Procurement", "Supply chain", "1000"),
    ("0000100030", "Human resources", "HR", "1000"),
    ("0000100040", "Digital and IT", "IT", "1000"),
    ("0000100050", "Executive office", "Executive", "1000"),
]

# ---- chart of accounts --------------------------------------------------------------------------
ACCOUNTS = [
    # SAKNR, text, reporting category, statement line
    ("0041000100", "Sales gas revenue", "Sales gas", "Revenue"),
    ("0041000200", "Condensate revenue", "Condensate", "Revenue"),
    ("0041000300", "LPG revenue", "LPG", "Revenue"),
    ("0041000400", "Crude oil revenue", "Crude oil", "Revenue"),
    ("0065010000", "Operations labour", "Labour", "Lifting cost"),
    ("0065020000", "Maintenance materials", "Materials", "Lifting cost"),
    ("0065030000", "Maintenance services", "Services", "Lifting cost"),
    ("0065040000", "Chemicals", "Chemicals", "Lifting cost"),
    ("0065050000", "Fuel and power", "Energy", "Lifting cost"),
    ("0065060000", "Logistics and trucking", "Logistics", "Lifting cost"),
    ("0065070000", "Equipment rental", "Rental", "Lifting cost"),
    ("0065080000", "HSE and environment", "HSE", "Lifting cost"),
    ("0065090000", "Expedited freight", "Expediting", "Lifting cost"),
    ("0065100000", "Overtime", "Overtime", "Lifting cost"),
    ("0066010000", "Head office salaries", "Salaries", "G&A"),
    ("0066020000", "Professional fees", "Professional fees", "G&A"),
    ("0066030000", "IT and licences", "IT", "G&A"),
    ("0066040000", "Travel", "Travel", "G&A"),
    ("0011000000", "Bank", "Bank", "Balance sheet"),
    ("0012100000", "Trade receivables", "Receivables", "Balance sheet"),
    ("0013100000", "Materials inventory", "Inventory", "Balance sheet"),
    ("0021100000", "Trade payables", "Payables", "Balance sheet"),
    ("0021120000", "GR/IR clearing", "GR/IR", "Balance sheet"),
    ("0022000000", "Accrued payroll", "Payroll accrual", "Balance sheet"),
]
GL = {a[1]: a[0] for a in ACCOUNTS}

# Monthly run-rate by account, USD thousand. Calibrated so lifting cost sits near 4.3 USD per boe.
RUN_RATE = {
    "2100": {"Operations labour": 2450, "Overtime": 140, "Maintenance materials": 1150, "Maintenance services": 1750,
             "Chemicals": 620, "Fuel and power": 780, "Logistics and trucking": 1020, "Equipment rental": 330,
             "HSE and environment": 260, "Expedited freight": 25},
    "3100": {"Operations labour": 1350, "Overtime": 70, "Maintenance materials": 640, "Maintenance services": 1150,
             "Chemicals": 410, "Fuel and power": 520, "Logistics and trucking": 480, "Equipment rental": 210,
             "HSE and environment": 150, "Expedited freight": 15},
    "1000": {"Head office salaries": 1240, "Professional fees": 330, "IT and licences": 410, "Travel": 95},
}

# ---- production ---------------------------------------------------------------------------------
MSCF_PER_BOE = 6.0       # 6 thousand scf of gas = 1 boe
BOE_PER_TONNE_LPG = 7.6  # energy basis
PRODUCTS = {
    # product: (WERKS, unit, daily base volume, boe per unit, base price USD per unit)
    "Sales gas": ("2100", "MMscf", 372.0, 1000 / MSCF_PER_BOE, 2500.0),
    "Condensate": ("2100", "bbl", 11500.0, 1.0, 65.0),
    "LPG": ("2100", "t", 780.0, BOE_PER_TONNE_LPG, 450.0),
    "Crude oil": ("3100", "bbl", 21000.0, 1.0, 68.0),
    "Associated gas": ("3100", "MMscf", 18.0, 1000 / MSCF_PER_BOE, 2500.0),
}
REVENUE_ACCOUNT = {"Sales gas": "Sales gas revenue", "Associated gas": "Sales gas revenue",
                   "Condensate": "Condensate revenue", "LPG": "LPG revenue", "Crude oil": "Crude oil revenue"}


# ---- the event ----------------------------------------------------------------------------------
@dataclass(frozen=True)
class SealEvent:
    """One dry gas seal for one compressor, ordered in time and delivered late."""

    equipment: str = "K-301"
    material: str = "000000000010004711"
    material_text: str = "DRY GAS SEAL CARTRIDGE TANDEM 8IN"
    supplier: str = "0000100017"
    supplier_name: str = "Halvorsen Seal Works"
    price_usd: float = 186_000.0
    po_date: date = date(2025, 10, 28)
    promised: date = date(2026, 2, 6)
    need_by: date = date(2026, 2, 20)
    received: date = date(2026, 3, 19)
    leak_alarm: date = date(2026, 2, 24)
    trip: date = date(2026, 2, 27)
    back_online: date = date(2026, 3, 22)
    last_spare_used: date = date(2025, 10, 21)
    # Compression left while one of three machines is down, MMscf/d; a rental package adds some back.
    remaining_gas_capacity: float = 280.0
    rental_from: date = date(2026, 3, 6)
    rental_gas_capacity: float = 30.0


SEAL = SealEvent()


@dataclass(frozen=True)
class MeterDrift:
    """Condensate export meter reads low until it is recalibrated."""

    meter: str = "FT-2108"
    start: date = date(2026, 7, 6)
    recalibrated: date = date(2026, 9, 14)
    drift_per_day: float = -0.0004  # -0.04 % of reading per day


DRIFT = MeterDrift()

# ---- suppliers ----------------------------------------------------------------------------------
# id suffix, name, country, category, median of (actual / promised lead time), sigma of the log ratio
SUPPLIERS = [
    (11, "Brannoch Valves", "GB", "Valves", 0.98, 0.10), (12, "Ostrava Flange Works", "CZ", "Piping", 1.00, 0.12),
    (13, "Tessaro Instruments", "IT", "Instrumentation", 0.96, 0.11), (14, "Marrowby Chemicals", "GB", "Chemicals", 0.94, 0.08),
    (15, "Kelvedon Electric", "GB", "Electrical", 1.01, 0.13), (16, "Corvane Rotating Equipment", "DE", "Rotating", 1.05, 0.16),
    (17, "Halvorsen Seal Works", "NO", "Seals", 1.27, 0.17), (18, "Pellworm Compressors", "DE", "Rotating", 1.08, 0.15),
    (19, "Dunmere Safety", "GB", "Safety", 0.93, 0.09), (20, "Quillan Filtration", "FR", "Filters", 0.97, 0.10),
    (21, "Ardenfell Bearings", "SE", "Bearings", 1.04, 0.14), (22, "Sable Point Logistics", "AE", "Logistics", 1.00, 0.06),
    (23, "Zahr Al Rimal Trucking", "AE", "Logistics", 1.00, 0.06), (24, "Mistral Rentals", "AE", "Rental", 1.00, 0.05),
    (25, "Wadi Nahar Contracting", "AE", "Services", 1.02, 0.09), (26, "Ferrous & Finch Fabrication", "IN", "Piping", 1.06, 0.15),
    (27, "Lodestar Calibration", "AE", "Instrumentation", 0.95, 0.08), (28, "Khatt Inspection Services", "AE", "Services", 0.98, 0.07),
    (29, "Vantry Industrial Gases", "AE", "Chemicals", 0.92, 0.07), (30, "Oakhurst Pump Company", "US", "Rotating", 1.09, 0.17),
    (31, "Selmark Gaskets", "IN", "Seals", 1.03, 0.13), (32, "Thornbury Controls", "GB", "Instrumentation", 1.02, 0.12),
    (33, "Bayt Al Adad Tools", "AE", "Consumables", 0.95, 0.08), (34, "Norrland Steel", "SE", "Piping", 1.01, 0.12),
    (35, "Riverton Wellhead", "US", "Valves", 1.07, 0.16), (36, "Castellane Coatings", "FR", "Chemicals", 0.99, 0.10),
    (37, "Juniper Cable", "KR", "Electrical", 0.98, 0.10), (38, "Meridew Heat Transfer", "KR", "Static", 1.04, 0.14),
    (39, "Al Marsad Environmental", "AE", "Safety", 0.97, 0.07), (40, "Haldane Hydraulics", "GB", "Rotating", 1.03, 0.13),
    (41, "Sirocco Turnarounds", "AE", "Services", 1.01, 0.08), (42, "Pavonis Turbine Services", "GB", "Services", 1.05, 0.11),
    (43, "Greywater Treatment Co", "AE", "Chemicals", 0.96, 0.08), (44, "Tidewell Artificial Lift", "US", "Rotating", 1.06, 0.15),
    (45, "Umm Suqra Catering", "AE", "Services", 1.00, 0.04), (46, "Arbour IT Solutions", "AE", "IT", 1.00, 0.05),
    (47, "Fennimore Advisory", "GB", "Professional", 1.00, 0.05), (48, "Lumen Peak Power", "AE", "Energy", 1.00, 0.03),
]

MATERIAL_GROUPS = {
    # MATKL: (label, supplier categories, promised lead days, price range USD, share critical, noun list)
    "SEAL": ("Seals and gaskets", ["Seals"], (45, 120), (180, 9_500), 0.30,
             ["MECHANICAL SEAL SINGLE", "MECHANICAL SEAL DOUBLE", "SPIRAL WOUND GASKET", "O-RING KIT VITON", "SEAL FACE SET SIC", "RING JOINT GASKET"]),
    "BEAR": ("Bearings", ["Bearings"], (40, 95), (220, 7_800), 0.25,
             ["TILT PAD JOURNAL BEARING", "THRUST BEARING", "ROLLER BEARING", "BALL BEARING DEEP GROOVE"]),
    "VALV": ("Valves", ["Valves"], (50, 110), (350, 14_000), 0.15,
             ["BALL VALVE CL600", "GATE VALVE CL300", "CHECK VALVE CL600", "CONTROL VALVE TRIM KIT", "PSV SPRING SET"]),
    "ROTA": ("Rotating equipment spares", ["Rotating"], (70, 150), (900, 48_000), 0.35,
             ["PUMP IMPELLER", "PUMP SHAFT SLEEVE", "COMPRESSOR VALVE KIT", "COUPLING DISC PACK", "ESP MOTOR SECTION", "ESP PUMP STAGE SET"]),
    "INST": ("Instrumentation", ["Instrumentation"], (30, 80), (140, 6_400), 0.12,
             ["PRESSURE TRANSMITTER", "TEMPERATURE ELEMENT RTD", "FLOW TRANSMITTER", "VIBRATION PROBE", "GAS DETECTOR HEAD"]),
    "ELEC": ("Electrical", ["Electrical"], (30, 85), (90, 5_200), 0.10,
             ["CONTACTOR 400V", "MCC BUCKET", "CABLE GLAND EXD", "UPS BATTERY SET", "MOTOR PROTECTION RELAY"]),
    "PIPE": ("Piping and fittings", ["Piping"], (25, 75), (45, 3_900), 0.04,
             ["PIPE SPOOL CS", "WELD NECK FLANGE", "ELBOW 90 LR", "REDUCING TEE", "STUD BOLT SET B7"]),
    "FILT": ("Filters", ["Filters"], (20, 55), (60, 2_600), 0.10,
             ["COALESCER ELEMENT", "LUBE OIL FILTER", "INLET AIR FILTER", "AMINE FILTER CARTRIDGE"]),
    "CHEM": ("Chemicals", ["Chemicals"], (14, 40), (300, 9_000), 0.05,
             ["CORROSION INHIBITOR IBC", "DEMULSIFIER IBC", "MONOETHYLENE GLYCOL", "MOLECULAR SIEVE", "SCALE INHIBITOR IBC"]),
    "SAFE": ("Safety equipment", ["Safety"], (14, 45), (25, 1_900), 0.05,
             ["SCBA CYLINDER", "H2S PERSONAL MONITOR", "FIRE EXTINGUISHER CO2", "COVERALL FR", "SAFETY HARNESS"]),
    "CONS": ("Consumables", ["Consumables"], (7, 30), (10, 650), 0.0,
             ["GRINDING DISC", "WELDING ELECTRODE E7018", "HAND TOOL SET", "LUBRICATING GREASE", "SHRINK SLEEVE"]),
}

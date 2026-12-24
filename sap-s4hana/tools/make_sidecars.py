"""Write the abapGit metadata files that sit next to the sources, and the test-only DDIC tables.

`src/` can be pulled into an ABAP system with abapGit. `test/ddic/` holds cut-down copies of the
SAP standard tables so the same ABAP can run outside SAP in CI. They are never imported.
"""
from __future__ import annotations

import re
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[1]
SRC, DDIC = ROOT / "src", ROOT / "test" / "ddic"


def wrap(serializer: str, body: str) -> str:
    return (f'<?xml version="1.0" encoding="utf-8"?>\n<abapGit version="v1.0.0" serializer="LCL_OBJECT_{serializer}" serializer_version="v1.0.0">\n'
            f' <asx:abap xmlns:asx="http://www.sap.com/abapxml" version="1.0">\n  <asx:values>\n{body}  </asx:values>\n </asx:abap>\n</abapGit>\n')


def tag(name: str, value: str, depth: int) -> str:
    return f"{' ' * depth}<{name}>{escape(value)}</{name}>\n"


def label(text: str) -> str:
    m = re.search(r"@EndUserText\.label:\s*'([^']+)'", text)
    return m.group(1) if m else ""


def doc(path: Path) -> str:
    m = re.search(r'^"! (.+)$', path.read_text(), re.M)
    return (m.group(1).rstrip(".") if m else "")[:60]


# ---- DDIC -----------------------------------------------------------------------------------------
TYPES = {"CLNT": ("C", 3), "CHAR": ("C", None), "NUMC": ("N", None), "DATS": ("D", 8), "TIMS": ("T", 6), "CUKY": ("C", 5), "UNIT": ("C", 3), "CURR": ("P", None),
         "QUAN": ("P", None), "DEC": ("P", None), "INT4": ("X", 10), "LANG": ("C", 1)}


def field(name: str, spec: str, key: bool) -> str:
    kind, *rest = spec.split(":")
    length, dec = (rest + ["", ""])[:2]
    length = int(length or TYPES[kind][1])
    inttype = TYPES[kind][0]
    intlen = {"P": (length + 2) // 2, "X": 4}.get(inttype, length * 2)
    out = "    <DD03P>\n" + tag("FIELDNAME", name, 5)
    if key:
        out += tag("KEYFLAG", "X", 5)
    out += tag("ADMINFIELD", "0", 5) + tag("INTTYPE", inttype, 5) + tag("INTLEN", f"{intlen:06d}", 5)
    if key:
        out += tag("NOTNULL", "X", 5)
    out += tag("DATATYPE", kind, 5) + tag("LENG", f"{length:06d}", 5)
    if dec:
        out += tag("DECIMALS", f"{int(dec):06d}", 5)
    if kind in ("QUAN", "CURR"):  # reference field that carries the unit or the currency
        ref = {"QUAN": ("EKPO", "MEINS"), "CURR": ("EKKO", "WAERS")}[kind]
        out = out.replace("     <ADMINFIELD>", tag("REFTABLE", ref[0], 5) + tag("REFFIELD", ref[1], 5) + "     <ADMINFIELD>")
    return out + tag("MASK", f"  {kind}", 5) + "    </DD03P>\n"


def table(name: str, text: str, keys: dict[str, str], fields: dict[str, str]) -> str:
    body = "   <DD02V>\n" + tag("TABNAME", name, 4) + tag("DDLANGUAGE", "E", 4) + tag("TABCLASS", "TRANSP", 4)
    if "MANDT" in keys or "RCLNT" in keys:
        body += tag("CLIDEP", "X", 4)
    body += tag("DDTEXT", text, 4) + tag("MASTERLANG", "E", 4) + tag("CONTFLAG", "A", 4) + tag("EXCLASS", "1", 4) + "   </DD02V>\n"
    body += "   <DD09L>\n" + tag("TABNAME", name, 4) + tag("AS4LOCAL", "A", 4) + tag("TABKAT", "0", 4) + tag("TABART", "APPL1", 4) + tag("BUFALLOW", "N", 4) + "   </DD09L>\n"
    body += "   <DD03P_TABLE>\n" + "".join(field(k, v, True) for k, v in keys.items()) + "".join(field(k, v, False) for k, v in fields.items()) + "   </DD03P_TABLE>\n"
    return wrap("TABL", body)


C, N = "CHAR:{}".format, "NUMC:{}".format
M = {"MANDT": "CLNT"}
STANDARD = {
    "ACDOCA": ("Universal Journal Entry Line Items", {"RCLNT": "CLNT", "RLDNR": C(2), "RBUKRS": C(4), "GJAHR": N(4), "BELNR": C(10), "DOCLN": C(6)},
               {"BLART": C(2), "BUDAT": "DATS", "POPER": N(3), "RACCT": C(10), "RCNTR": C(10), "WERKS": C(4), "LIFNR": C(10), "MATNR": C(40), "AUFNR": C(12), "EBELN": C(10), "EBELP": N(5),
                "DRCRK": C(1), "WSL": "CURR:23:2", "RWCUR": "CUKY", "HSL": "CURR:23:2", "RHCUR": "CUKY", "KSL": "CURR:23:2", "RKCUR": "CUKY", "SGTXT": C(50), "TIMESTAMP": "DEC:15:0"}),
    "EKKO": ("Purchasing Document Header", M | {"EBELN": C(10)}, {"BUKRS": C(4), "BSART": C(4), "BEDAT": "DATS", "LIFNR": C(10), "EKORG": C(4), "EKGRP": C(3), "WAERS": "CUKY", "INCO1": C(3)}),
    "EKPO": ("Purchasing Document Item", M | {"EBELN": C(10), "EBELP": N(5)},
             {"LOEKZ": C(1), "MATNR": C(40), "TXZ01": C(40), "WERKS": C(4), "MATKL": C(9), "MENGE": "QUAN:13:3", "MEINS": "UNIT", "NETPR": "CURR:11:2", "PEINH": "DEC:5:0", "NETWR": "CURR:13:2",
              "KNTTP": C(1), "PSTYP": C(1), "ELIKZ": C(1)}),
    "EKET": ("Scheduling Agreement Schedule Lines", M | {"EBELN": C(10), "EBELP": N(5), "ETENR": N(4)}, {"EINDT": "DATS", "SLFDT": "DATS", "MENGE": "QUAN:13:3", "WEMNG": "QUAN:13:3"}),
    "EKBE": ("History per Purchasing Document", M | {"EBELN": C(10), "EBELP": N(5), "ZEKKN": N(2), "VGABE": C(1), "GJAHR": N(4), "BELNR": C(10), "BUZEI": N(4)},
             {"BEWTP": C(1), "BWART": C(3), "BUDAT": "DATS", "MENGE": "QUAN:13:3", "DMBTR": "CURR:13:2", "WRBTR": "CURR:13:2", "WAERS": "CUKY", "SHKZG": C(1)}),
    "RESB": ("Reservation/dependent requirements", M | {"RSNUM": N(10), "RSPOS": N(4)}, {"MATNR": C(40), "WERKS": C(4), "BDTER": "DATS", "BDMNG": "QUAN:13:3", "AUFNR": C(12), "EBELN": C(10), "EBELP": N(5)}),
    "LFA1": ("Supplier Master (General Section)", M | {"LIFNR": C(10)}, {"NAME1": C(35), "LAND1": C(3), "KTOKK": C(4), "BRSCH": C(4)}),
    "MARA": ("General Material Data", M | {"MATNR": C(40)}, {"MTART": C(4), "MATKL": C(9), "MEINS": "UNIT"}),
    "MAKT": ("Material Descriptions", M | {"MATNR": C(40), "SPRAS": "LANG"}, {"MAKTX": C(40)}),
    "MARC": ("Plant Data for Material", M | {"MATNR": C(40), "WERKS": C(4)}, {"DISMM": C(2), "PLIFZ": "DEC:3:0", "MAABC": C(1)}),
    "SKA1": ("G/L Account Master (Chart of Accounts)", M | {"KTOPL": C(4), "SAKNR": C(10)}, {"XBILK": C(1), "KTOKS": C(4)}),
    "SKAT": ("G/L Account Master Record (Texts)", M | {"SPRAS": "LANG", "KTOPL": C(4), "SAKNR": C(10)}, {"TXT50": C(50)}),
    "CSKS": ("Cost Center Master Data", M | {"KOKRS": C(4), "KOSTL": C(10), "DATBI": "DATS"}, {"DATAB": "DATS", "BUKRS": C(4), "WERKS": C(4), "ABTEI": C(12)}),
    "CSKT": ("Cost Center Texts", M | {"SPRAS": "LANG", "KOKRS": C(4), "KOSTL": C(10), "DATBI": "DATS"}, {"LTEXT": C(40)}),
    "T001": ("Company Codes", M | {"BUKRS": C(4)}, {"BUTXT": C(25), "WAERS": "CUKY", "LAND1": C(3)}),
    "T001K": ("Valuation area", M | {"BWKEY": C(4)}, {"BUKRS": C(4)}),
    "T001W": ("Plants/Branches", M | {"WERKS": C(4)}, {"NAME1": C(30), "LAND1": C(3), "BWKEY": C(4)}),
    "TCURR": ("Exchange Rates", M | {"KURST": C(4), "FCURR": "CUKY", "TCURR": "CUKY", "GDATU": C(8)}, {"UKURS": "DEC:9:5"}),
    "EQUI": ("Equipment master data", M | {"EQUNR": C(18)}, {"EQTYP": C(1), "EQART": C(10), "INVNR": C(25)}),
    "T370K_T": ("Language-Dependent Texts for Object Type", M | {"SPRAS": "LANG", "EQART": C(10)}, {"EARTX": C(20)}),
    "EQKT": ("Equipment Short Texts", M | {"EQUNR": C(18), "SPRAS": "LANG"}, {"EQKTX": C(40)}),
    "EQUZ": ("Equipment time segment", M | {"EQUNR": C(18), "DATBI": "DATS", "EQLFN": N(3)}, {"ILOAN": C(12)}),
    "ILOA": ("PM Object Location and Account Assignment", M | {"ILOAN": C(12)}, {"TPLNR": C(30), "SWERK": C(4), "ABCKZ": C(1)}),
    "AUFK": ("Order master data", M | {"AUFNR": C(12)}, {"AUART": C(4), "AUTYP": N(2), "BUKRS": C(4), "WERKS": C(4), "ERDAT": "DATS", "IDAT2": "DATS", "KTEXT": C(40), "KOSTV": C(10)}),
    "AFIH": ("Maintenance order header", M | {"AUFNR": C(12)}, {"EQUNR": C(18), "PRIOK": C(1), "QMNUM": C(12), "WARPL": C(12)}),
    "AFKO": ("Order header data PP orders", M | {"AUFNR": C(12)}, {"GSTRP": "DATS", "GLTRP": "DATS", "GETRI": "DATS"}),
    "QMEL": ("Quality Notification", M | {"QMNUM": C(12)}, {"QMART": C(2), "QMTXT": C(40), "QMDAT": "DATS", "PRIOK": C(1), "AUFNR": C(12)}),
    "QMIH": ("Quality message - maintenance data excerpt", M | {"QMNUM": C(12)}, {"EQUNR": C(18), "MSAUS": C(1), "AUSVN": "DATS", "AUZTV": "TIMS", "AUSBS": "DATS", "AUZTB": "TIMS", "EAUSZT": "DEC:9:2"}),
}
CTRL = ("Wellhead to boardroom: control totals", M | {"OBJECT": C(20), "ORG_UNIT": C(4), "GJAHR": N(4), "POPER": N(3)},
        {"ROW_COUNT": "INT4", "DEBIT_LOCAL": "DEC:23:2", "DEBIT_GROUP": "DEC:23:2", "CURRENCY": "CUKY"})
MESSAGES = {"001": "&1 usually delivers &2 days late: expect &3, needed by &4", "002": "No open GR/IR items for this selection", "003": "No authorization to display company code &1"}


def main() -> None:
    n = 0
    for f in sorted(SRC.rglob("*")):
        name = f.name.split(".")[0].upper()
        out, body = None, ""
        if f.name.endswith(".ddls.asddls"):
            out = f.with_name(f.name.replace(".asddls", ".xml"))
            out.write_text(wrap("DDLS", "   <DDLS>\n" + tag("DDLNAME", name, 4) + tag("DDLANGUAGE", "E", 4) + tag("DDTEXT", label(f.read_text()), 4) + tag("SOURCE_TYPE", "W", 4) + "   </DDLS>\n"))
        elif f.name.endswith(".dcls.asdcls"):
            out = f.with_name(f.name.replace(".asdcls", ".xml"))
            out.write_text(wrap("DCLS", "   <DCLS>\n" + tag("DCLNAME", name, 4) + tag("DCLLANGUAGE", "E", 4) + tag("DDTEXT", label(f.read_text()), 4) + "   </DCLS>\n"))
        elif f.name.endswith((".ddlx.asddlxs", ".srvd.srvdsrv")):
            kind = "DDLX" if "ddlx" in f.name else "SRVD"
            out = f.with_name(f.name.rsplit(".", 1)[0] + ".xml")
            body = f"   <{kind}>\n    <METADATA>\n" + tag("NAME", name, 5) + tag("TYPE", "DDLX/EX" if kind == "DDLX" else "SRVD/SRV", 5) + tag("DESCRIPTION", label(f.read_text()) or "Field labels and layout", 5)
            body += tag("LANGUAGE", "EN", 5) + tag("MASTER_LANGUAGE", "EN", 5) + tag("ABAP_LANGUAGE_VERSION", "X", 5) + (tag("SRVD_SOURCE_TYPE", "S", 5) if kind == "SRVD" else "") + f"    </METADATA>\n   </{kind}>\n"
            out.write_text(wrap(kind, body))
        elif f.name.endswith(".clas.abap"):
            out = f.with_suffix(".xml")
            tests = f.with_name(f.name.replace(".abap", ".testclasses.abap")).exists()
            body = "   <VSEOCLASS>\n" + tag("CLSNAME", name, 4) + tag("LANGU", "E", 4) + tag("DESCRIPT", doc(f), 4) + tag("STATE", "1", 4) + tag("CLSCCINCL", "X", 4) + tag("FIXPT", "X", 4) + tag("UNICODE", "X", 4)
            out.write_text(wrap("CLAS", body + (tag("WITH_UNIT_TESTS", "X", 4) if tests else "") + "   </VSEOCLASS>\n"))
        elif f.name.endswith(".prog.abap"):
            out = f.with_suffix(".xml")
            texts = [("I", "B01", "Selection"), ("R", "", "GR/IR clearing against order history"), ("S", "P_BUKRS", "        Company code"), ("S", "P_DATE", "        Open on"),
                     ("S", "P_DIFF", "        Differences only"), ("S", "P_RACCT", "        Clearing account"), ("S", "S_LIFNR", "        Supplier")]
            body = "   <PROGDIR>\n" + tag("NAME", name, 4) + tag("SUBC", "1", 4) + tag("RLOAD", "E", 4) + tag("FIXPT", "X", 4) + tag("UCCHECK", "X", 4) + "   </PROGDIR>\n   <TPOOL>\n"
            for i, k, t in texts:
                body += "    <item>\n" + tag("ID", i, 5) + (tag("KEY", k, 5) if k else "") + tag("ENTRY", t, 5) + tag("LENGTH", str(max(len(t), 20)), 5) + "    </item>\n"
            out.write_text(wrap("PROG", body + "   </TPOOL>\n"))
        n += out is not None
    (SRC / "logic" / "zw2b_ctrl.tabl.xml").write_text(table("ZW2B_CTRL", *CTRL))
    body = "   <T100A>\n" + tag("ARBGB", "ZW2B", 4) + tag("MASTERLANG", "E", 4) + tag("STEXT", "Wellhead to boardroom", 4) + "   </T100A>\n   <T100>\n"
    for k, t in MESSAGES.items():
        body += "    <T100>\n" + tag("SPRSL", "E", 5) + tag("ARBGB", "ZW2B", 5) + tag("MSGNR", k, 5) + tag("TEXT", t, 5) + "    </T100>\n"
    (SRC / "logic" / "zw2b.msag.xml").write_text(wrap("MSAG", body + "   </T100>\n"))
    for folder, text in ((SRC, "Wellhead to boardroom"), (SRC / "extraction", "CDS views for extraction"), (SRC / "consumption", "CDS views and services for use"), (SRC / "logic", "Control totals, checks, report")):
        (folder / "package.devc.xml").write_text(wrap("DEVC", "   <DEVC>\n" + tag("CTEXT", text, 4) + "   </DEVC>\n"))
    DDIC.mkdir(parents=True, exist_ok=True)
    for name, spec in STANDARD.items():
        (DDIC / f"{name.lower()}.tabl.xml").write_text(table(name, *spec))
    print(f"{n} objects, {len(STANDARD)} test tables")


if __name__ == "__main__":
    main()

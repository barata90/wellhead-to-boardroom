"""Turns the contract and kpi/report.yml into a NusaBI report file (format 10)."""
from __future__ import annotations

import json
import re

import yaml

SQL_TYPES = {"date": ("DATE", "date"), "int": ("INTEGER", "integer"), "decimal": ("DOUBLE", "decimal"), "bool": ("BOOLEAN", "boolean"), "text": ("VARCHAR", "text")}


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", name.lower().replace("%", " pct")).strip("_")


def layout() -> dict:
    from w2b.contract import ROOT

    return yaml.safe_load((ROOT / "kpi" / "report.yml").read_text())


def split(ref: str) -> tuple[str, str]:
    m = re.fullmatch(r"(.+)\[(.+)\]", ref)
    return m[1], m[2]


def column(ref: str) -> dict:
    table, name = split(ref)
    return {"kind": "column", "tableId": slug(table), "column": name}


def measure(name: str) -> dict:
    return {"kind": "measure", "measureId": "m_" + slug(name)}


def visual(v: dict) -> dict:
    kind, (x, y, w, h) = v["type"], v["at"]
    out = {"id": v["id"], "type": kind, "layout": {"x": x, "y": y, "w": w, "h": h}, "fields": {}, "options": {}}
    if "title" in v:
        out["title"] = v["title"]
    f, o = out["fields"], out["options"]
    if v.get("values"):
        f["values"] = [measure(m) for m in v["values"]]
    if kind == "slicer":
        f["field"] = [column(v["field"])]
        o["slicerMode"] = "dropdown"
        if v.get("single"):
            o["singleSelect"] = True
        if "sync" in v:
            o["syncGroup"] = v["sync"]
        if "pick" in v:
            out["selection"] = {"kind": "in", "values": v["pick"]}
    elif kind in ("line", "column", "bar", "area"):
        f["axis"] = [column(v["axis"])]
        if "legend" in v:
            f["legend"] = [column(v["legend"])]
        by_value = kind == "bar"
        o.update({"showLegend": len(v["values"]) > 1 or "legend" in v, "sort": "valueDesc" if by_value else "axisAsc", "maxCategories": v.get("top", 50)})
        if kind != "line":
            o["stacking"] = v.get("stacking", "clustered")
        if v.get("labels"):
            o["dataLabels"] = True
    elif kind == "waterfall":
        f["category"] = [column(v["category"])]
        o.update({"sort": "valueDesc", "maxCategories": 20, "dataLabels": True, "showTotal": True})
    elif kind == "matrix":
        f["rows"] = [column(c) for c in v["rows"]]
        if "columns" in v:
            f["columns"] = [column(c) for c in v["columns"]]
        o["totals"] = True
    elif kind == "table":
        f["columns"] = [column(c) for c in v["columns"]]
        o["totals"] = bool(v.get("values"))
    if "sort" in v:
        name, direction = v["sort"]
        by_column = name.endswith("]")
        o["tableSort"] = {"kind": "key" if by_column else "measure", "index": (v.get("columns") or v["rows"] if by_column else v["values"]).index(name), "dir": direction}
    if "only" in v:
        out["filters"] = [{"id": f"{v['id']}_f{i}", "field": {"tableId": slug(split(ref)[0]), "column": split(ref)[1]},
                           "filter": {"kind": "basic", "mode": "include", "values": values}, "locked": True} for i, (ref, values) in enumerate(v["only"].items())]
    formats = []
    if "heat" in v:
        formats.append({"id": v["id"] + "_heat", "target": measure(v["heat"]), "kind": "gradient", "apply": "background", "scope": {"values": True, "subtotals": False, "totals": False},
                        "gradient": {"min": {"kind": "auto"}, "mid": {"kind": "number", "value": 0}, "max": {"kind": "auto"}, "colors": ["blue", "neutral", "orange"], "blank": "none"}})
    if "bar" in v:
        formats.append({"id": v["id"] + "_bar", "target": measure(v["bar"]), "kind": "dataBar", "scope": {"values": True, "subtotals": False, "totals": False},
                        "bar": {"min": {"kind": "number", "value": 0}, "max": {"kind": "auto"}, "positive": "orange", "negative": "blue"}})
    if formats:
        out["conditionalFormats"] = formats
    return out


def report(c) -> str:
    from w2b.contract import FORMATS

    spec = layout()
    home = {"Finance": "Journal", "Operations": "Production", "Maintenance": "Maintenance order", "Supply chain": "PO line", "HSE": "Safety event", "People": "Workforce", "Data quality": "Quality rule"}
    tables = []
    for t in c.tables.values():
        # Pay data never reaches the public copy: the confidential column and its measure are left out.
        cols = [{"name": col.name, "sqlType": SQL_TYPES[col.type][0], "dataType": SQL_TYPES[col.type][1]} for col in t.columns.values() if not col.confidential]
        table = {"id": slug(t.name), "name": t.name, "sqlName": "tbl_" + slug(t.name), "rowCount": 0, "source": {"format": "parquet", "fileName": f"{t.name}.parquet"}, "columns": cols}
        hidden = [col.name for col in t.columns.values() if col.hidden and not col.confidential]
        if hidden:
            table["hiddenColumns"] = hidden
        sort = {col.name: col.sort for col in t.columns.values() if col.sort}
        if sort:
            table["sortBy"] = sort
        formats = {col.name: FORMATS[col.format][1] for col in t.columns.values() if col.format}
        if formats:
            table["formats"] = formats
        if t.date_column:
            table["dateTable"] = {"column": t.date_column}
        tables.append(table)
    links = [{"id": f"r_{i:02d}", "fromTableId": slug(r.many_table), "fromColumn": r.many_column, "toTableId": slug(r.one_table), "toColumn": r.one_column, "active": r.active}
             for i, r in enumerate(c.links, 1)]
    measures = [{"id": "m_" + slug(k["name"]), "name": k["name"], "tableId": slug(home[k["folder"]]), "expression": k["dax"], "format": FORMATS[k["format"]][1],
                 "description": f"{k['definition']} {k['rule']}"} for k in c.kpis if not k.get("confidential")]
    pages = [{"id": "pg_" + p["id"], "name": p["name"], "visuals": [visual(v) for v in p["visuals"]]} for p in spec["pages"]]
    return json.dumps({"format": "nusabi-report", "version": 10, "app": "NusaBI 0.1.0", "savedAt": "2026-12-01T02:00:00.000Z", "name": spec["name"],
                       "model": {"tables": tables, "relationships": links, "measures": measures},
                       "report": {"theme": {"mode": "light", "paletteId": "standar"}, "pages": pages, "filters": [], "geo": [], "bookmarks": []}}, indent=1, ensure_ascii=False) + "\n"

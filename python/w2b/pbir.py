"""Turns kpi/report.yml into a Power BI report in the PBIR format, the same layout NusaBI renders.

One JSON file per visual, so a review shows which visual changed. Every file names its public Microsoft schema,
and tests/test_powerbi.py validates it against that schema.
"""
from __future__ import annotations

import hashlib
import json

from w2b.nusabi import layout, split

BASE = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition"
MODEL, REPORT = "Sambuk Upstream.SemanticModel", "Sambuk Upstream.Report"
WIDTH, ROW, HEAD, GAP = 1440, 36, 64, 8
PALETTE = ["#3549C4", "#E0662F", "#0F9D8A", "#C28400", "#B0529A", "#4F7D1F"]
INK, SOFT, LINE = "#1D2A74", "#4A5591", "#D9DEEE"
TYPES = {"card": "cardVisual", "slicer": "slicer", "line": "lineChart", "bar": "clusteredBarChart", "waterfall": "waterfallChart", "matrix": "pivotTable", "table": "tableEx"}


def uid(*parts: str) -> str:
    return hashlib.sha256("/".join(("w2b", *parts)).encode()).hexdigest()[:20]


def lit(value) -> dict:
    if isinstance(value, bool):
        text = "true" if value else "false"
    elif isinstance(value, int):
        text = f"{value}L"
    elif isinstance(value, float):
        text = f"{value:g}D"
    else:
        text = "'" + value.replace("'", "''") + "'"
    return {"expr": {"Literal": {"Value": text}}}


def color(hex_code: str) -> dict:
    return {"solid": {"color": lit(hex_code)}}


def field(name: str) -> tuple[dict, str, str]:
    """'Site[Site]' is a column, anything else is a measure."""
    if name.endswith("]"):
        table, col = split(name)
        return {"Column": {"Expression": {"SourceRef": {"Entity": table}}, "Property": col}}, f"{table}.{col}", col
    return {"Measure": {"Expression": {"SourceRef": {"Entity": "Key measures"}}, "Property": name}}, f"Key measures.{name}", name


def well(names: list[str]) -> dict:
    out = []
    for i, name in enumerate(names):
        expr, ref, native = field(name)
        out.append({"field": expr, "queryRef": ref, "nativeQueryRef": native, **({"active": True} if name.endswith("]") and i == 0 else {})})
    return {"projections": out}


def is_in(name: str, values: list) -> dict:
    table, col = split(name)
    literals = [[lit(v)["expr"]] for v in values]
    return {"Version": 2, "From": [{"Name": "t", "Entity": table, "Type": 0}],
            "Where": [{"Condition": {"In": {"Expressions": [{"Column": {"Expression": {"SourceRef": {"Source": "t"}}, "Property": col}}], "Values": literals}}}]}


def sort_by(name: str, direction: str, default: bool = True) -> dict:
    return {"sort": [{"field": field(name)[0], "direction": direction}], "isDefaultSort": default}


def visual(page: str, v: dict, order: int) -> dict:
    kind = v["type"]
    x, y, w, h = v["at"]
    unit = WIDTH / 24
    state: dict = {}
    objects: dict = {}
    query: dict = {"queryState": state}
    visual_type = TYPES.get(kind, "")
    if kind == "column":
        visual_type = "columnChart" if v.get("stacking") == "stacked" else "clusteredColumnChart"

    if kind == "card":
        state["Data"] = well(v["values"])
        objects["value"] = [{"properties": {"fontSize": lit(26.0), "fontColor": color(INK)}, "selector": {"id": "default"}}]
        objects["label"] = [{"properties": {"show": lit(True), "fontSize": lit(11.0), "fontColor": color(SOFT)}, "selector": {"id": "default"}}]
        objects["outline"] = [{"properties": {"show": lit(False)}, "selector": {"id": "default"}}]
    elif kind == "slicer":
        state["Values"] = well([v["field"]])
        objects["data"] = [{"properties": {"mode": lit("Dropdown")}}]
        objects["selection"] = [{"properties": {"singleSelect": lit(bool(v.get("single")))}}]
        objects["header"] = [{"properties": {"show": lit(False)}}]
        if "pick" in v:
            objects["general"] = [{"properties": {"filter": {"filter": is_in(v["field"], v["pick"])}}}]
    elif kind in ("line", "column", "bar", "waterfall"):
        axis = v.get("axis") or v["category"]
        state["Category"] = well([axis])
        if "legend" in v:
            state["Series"] = well([v["legend"]])
        state["Y"] = well(v["values"])
        by_value = kind in ("bar", "waterfall")
        query["sortDefinition"] = sort_by(v["values"][0], "Descending") if by_value else sort_by(axis, "Ascending")
        plain = {"showAxisTitle": lit(False), "labelColor": color(SOFT)}
        objects["categoryAxis"] = [{"properties": plain}]
        objects["valueAxis"] = [{"properties": {**plain, "gridlineColor": color(LINE), **({"start": lit(0.0)} if kind == "column" and "stacking" not in v else {})}}]
        objects["legend"] = [{"properties": {"show": lit(len(v["values"]) > 1 or "legend" in v), "position": lit("Top")}}]
        if v.get("labels") or kind == "waterfall":
            objects["labels"] = [{"properties": {"show": lit(True), "color": color(INK)}}]
        if kind == "waterfall":
            objects["sentimentColors"] = [{"properties": {"increaseFill": color(PALETTE[1]), "decreaseFill": color(PALETTE[0]), "totalFill": color(SOFT)}}]
    elif kind == "matrix":
        state["Rows"] = well(v["rows"])
        if "columns" in v:
            state["Columns"] = well(v["columns"])
        state["Values"] = well(v["values"])
    elif kind == "table":
        state["Values"] = well(v["columns"] + v.get("values", []))
        objects["total"] = [{"properties": {"totals": lit(bool(v.get("values")))}}]
    if "sort" in v:
        query["sortDefinition"] = sort_by(v["sort"][0], {"asc": "Ascending", "desc": "Descending"}[v["sort"][1]], default=False)
    if "heat" in v:
        rule = {"linearGradient3": {"min": {"color": {"Literal": {"Value": f"'{PALETTE[0]}'"}}}, "mid": {"color": {"Literal": {"Value": "'#FFFFFF'"}}, "value": {"Literal": {"Value": "0D"}}},
                                    "max": {"color": {"Literal": {"Value": f"'{PALETTE[1]}'"}}}, "nullColoringStrategy": {"strategy": {"Literal": {"Value": "'noColor'"}}}}}
        objects["values"] = [{"properties": {"backColor": {"solid": {"color": {"expr": {"FillRule": {"Input": field(v["heat"])[0], "FillRule": rule}}}}}},
                              "selector": {"data": [{"dataViewWildcard": {"matchingOption": 1}}], "metadata": field(v["heat"])[1]}}]
    if "bar" in v:
        objects["columnFormatting"] = [{"properties": {"dataBars": {"positiveColor": color("#F3C6B0"), "negativeColor": color("#C3CAF0"), "axisColor": color(LINE), "reverseDirection": lit(False), "hideText": lit(False)}},
                                        "selector": {"metadata": field(v["bar"])[1]}}]

    title = v.get("title")
    container = {"title": [{"properties": {"show": lit(bool(title)), **({"text": lit(title), "fontSize": lit(12.0), "fontColor": color(INK)} if title else {})}}],
                 "background": [{"properties": {"show": lit(True), "color": color("#FFFFFF"), "transparency": lit(0.0)}}],
                 "border": [{"properties": {"show": lit(True), "color": color(LINE), "radius": lit(0.0)}}],
                 "general": [{"properties": {"altText": lit(title or v["values"][0])}}]}
    out = {"$schema": f"{BASE}/visualContainer/2.5.0/schema.json", "name": uid(page, v["id"]),
           "position": {"x": round(x * unit + GAP / 2, 2), "y": HEAD + y * ROW + GAP / 2, "z": order * 1000, "width": round(w * unit - GAP, 2), "height": h * ROW - GAP, "tabOrder": order * 1000},
           "visual": {"visualType": visual_type, "query": query, "objects": objects, "visualContainerObjects": container, "drillFilterOtherVisuals": True}}
    if "only" in v:
        out["filterConfig"] = {"filters": [{"name": uid(page, v["id"], ref), "field": field(ref)[0], "type": "Categorical", "filter": is_in(ref, values), "howCreated": "User"} for ref, values in v["only"].items()]}
    return out


def heading(page: dict) -> dict:
    run = lambda text, size, weight, ink: {"textRuns": [{"value": text, "textStyle": {"fontSize": size, "fontWeight": weight, "color": ink}}]}
    return {"$schema": f"{BASE}/visualContainer/2.5.0/schema.json", "name": uid(page["id"], "heading"),
            "position": {"x": 4, "y": 4, "z": 0, "width": WIDTH - 8, "height": HEAD - 8, "tabOrder": 0},
            "visual": {"visualType": "textbox", "objects": {"general": [{"properties": {"paragraphs": [run(page["name"], "16pt", "bold", INK), run(page["question"], "11pt", "normal", SOFT)]}}]}, "drillFilterOtherVisuals": True}}


def theme() -> dict:
    return {"name": "Sambuk ledger", "dataColors": PALETTE, "background": "#FFFFFF", "foreground": INK, "tableAccent": PALETTE[0], "good": "#0F9D8A", "neutral": "#C28400", "bad": "#C2261E",
            "textClasses": {"title": {"fontFace": "Segoe UI Semibold", "fontSize": 12, "color": INK}, "label": {"fontFace": "Segoe UI", "fontSize": 10, "color": SOFT}, "callout": {"fontFace": "Segoe UI Semibold", "fontSize": 26, "color": INK}}}


def files() -> dict[str, str]:
    from w2b.contract import ROOT  # noqa: F401  (keeps the import order explicit)

    spec = layout()
    dump = lambda o: json.dumps(o, indent=2, ensure_ascii=False) + "\n"
    platform = lambda kind, about: dump({"$schema": "https://developer.microsoft.com/json-schemas/fabric/gitIntegration/platformProperties/2.0.0/schema.json",
                                         "metadata": {"type": kind, "displayName": "Sambuk Upstream", "description": about}, "config": {"version": "2.0", "logicalId": str(__import__("uuid").uuid5(__import__("uuid").UUID("6f0c7a52-0d6b-4d0e-9d0b-5f3a0a4c2b10"), f"Sambuk Upstream.{kind}"))}})
    ids = [uid(p["id"]) for p in spec["pages"]]
    out = {
        "Sambuk Upstream.pbip": dump({"$schema": "https://developer.microsoft.com/json-schemas/fabric/pbip/pbipProperties/1.0.0/schema.json", "version": "1.0", "artifacts": [{"report": {"path": REPORT}}], "settings": {"enableAutoRecovery": True}}),
        f"{MODEL}/.platform": platform("SemanticModel", "Finance, operations, maintenance, supply chain, HSE and people on one star schema"),
        f"{MODEL}/definition.pbism": dump({"version": "4.2", "settings": {}}),
        f"{REPORT}/.platform": platform("Report", spec["name"]),
        f"{REPORT}/definition.pbir": dump({"$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definitionProperties/1.0.0/schema.json", "version": "4.0", "datasetReference": {"byPath": {"path": f"../{MODEL}"}}}),
        f"{REPORT}/definition/version.json": dump({"$schema": f"{BASE}/versionMetadata/1.0.0/schema.json", "version": "2.0.0"}),
        f"{REPORT}/definition/report.json": dump({"$schema": f"{BASE}/report/3.0.0/schema.json",
            "themeCollection": {"baseTheme": {"name": "CY24SU10", "reportVersionAtImport": {"visual": "1.8.95", "report": "2.0.95", "page": "1.3.95"}, "type": "SharedResources"},
                                "customTheme": {"name": "sambuk-ledger.json", "reportVersionAtImport": {"visual": "1.8.95", "report": "2.0.95", "page": "1.3.95"}, "type": "RegisteredResources"}},
            "resourcePackages": [{"name": "RegisteredResources", "type": "RegisteredResources", "items": [{"name": "sambuk-ledger.json", "path": "sambuk-ledger.json", "type": "CustomTheme"}]}],
            "settings": {"useStylableVisualContainerHeader": True, "exportDataMode": "AllowSummarized", "defaultDrillFilterOtherVisuals": True, "useEnhancedTooltips": True}}),
        f"{REPORT}/definition/pages/pages.json": dump({"$schema": f"{BASE}/pagesMetadata/1.0.0/schema.json", "pageOrder": ids, "activePageName": ids[0]}),
        f"{REPORT}/StaticResources/RegisteredResources/sambuk-ledger.json": dump(theme()),
    }
    for page, pid in zip(spec["pages"], ids):
        rows = max(v["at"][1] + v["at"][3] for v in page["visuals"])
        folder = f"{REPORT}/definition/pages/{pid}"
        out[f"{folder}/page.json"] = dump({"$schema": f"{BASE}/page/2.0.0/schema.json", "name": pid, "displayName": page["name"], "displayOption": "FitToWidth", "height": HEAD + rows * ROW + GAP, "width": WIDTH})
        for v in [heading(page)] + [visual(page["id"], v, i) for i, v in enumerate(page["visuals"], 1)]:
            out[f"{folder}/visuals/{v['name']}/visual.json"] = dump(v)
    return out

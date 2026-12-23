"""The Power BI project: valid against Microsoft's schemas, and every field a visual uses exists in the model."""
import json
import re
from pathlib import Path

from schemas import errors

ROOT = Path(__file__).resolve().parents[1]
PBI = ROOT / "power-bi"
REPORT = PBI / "Sambuk Upstream.Report"


def json_files():
    return [p for p in PBI.rglob("*") if p.is_file() and p.suffix in (".json", ".pbip", ".pbir", ".pbism") or p.name == ".platform"]


def test_every_file_matches_its_microsoft_schema():
    files = [p for p in json_files() if "$schema" in p.read_text() and "bin" not in p.parts and "obj" not in p.parts]
    assert len(files) > 50
    found = [e for p in files for e in errors(p)]
    assert not found, "\n".join(found[:20])


def model_fields(contract) -> set[str]:
    fields = {f"{t.name}.{c}" for t in contract.tables.values() for c in t.columns}
    return fields | {f"Key measures.{k['name']}" for k in contract.kpis}


def test_visuals_use_fields_that_exist(contract):
    known = model_fields(contract)
    used = set()
    for path in REPORT.rglob("visual.json"):
        used |= set(re.findall(r'"queryRef": "([^"]+)"', path.read_text()))
    assert len(used) > 40
    assert used <= known, used - known


def test_no_visual_shows_pay(contract):
    """The report is shared with people outside HR, so it must not even ask for the hidden column."""
    secret = {k["name"] for k in contract.kpis if k.get("confidential")} | {"Base salary USD"}
    text = "".join(p.read_text() for p in REPORT.rglob("*.json"))
    assert not [s for s in secret if s in text]


def test_visuals_do_not_overlap():
    for page in (REPORT / "definition" / "pages").iterdir():
        if page.is_dir():
            boxes = [json.loads(p.read_text())["position"] for p in page.rglob("visual.json")]
            for i, a in enumerate(boxes):
                for b in boxes[i + 1:]:
                    apart = a["x"] + a["width"] <= b["x"] or b["x"] + b["width"] <= a["x"] or a["y"] + a["height"] <= b["y"] or b["y"] + b["height"] <= a["y"]
                    assert apart, (page.name, a, b)


def test_every_measure_is_documented_and_formatted():
    tmdl = (PBI / "Sambuk Upstream.SemanticModel" / "definition" / "tables" / "Key measures.tmdl").read_text()
    documented = re.findall(r"^\t/// (.+)\n\tmeasure (.+?) =", tmdl, flags=re.M)
    assert len(documented) == 39 == len(re.findall(r"^\tmeasure ", tmdl, flags=re.M))
    assert tmdl.count("\n\t\tformatString: ") == 39 and tmdl.count("\n\t\tdisplayFolder: ") == 39


def test_relationships_filter_one_way():
    text = (PBI / "Sambuk Upstream.SemanticModel" / "definition" / "relationships.tmdl").read_text()
    assert "bothDirections" not in text and text.count("\nrelationship ") + text.startswith("relationship ") == 33


def test_pay_is_hidden_outside_hr():
    roles = {p.stem: p.read_text() for p in (PBI / "Sambuk Upstream.SemanticModel" / "definition" / "roles").glob("*.tmdl")}
    for name in ("Executive", "Site manager"):
        assert re.search(r"columnPermission 'Base salary USD' = none", roles[name]), name
    assert "metadataPermission: none" in roles["Supply chain"]
    assert "none" not in roles["HR business partner"]
    assert "USERPRINCIPALNAME()" in roles["Site manager"]

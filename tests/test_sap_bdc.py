"""The SAP Business Data Cloud layer: settings that match the ABAP side, a view that agrees with Fabric, valid data product documents."""
import re
from pathlib import Path

import pytest
import yaml
from schemas import errors

ROOT = Path(__file__).resolve().parents[1]
BDC = ROOT / "sap-business-data-cloud"
FLOW = yaml.safe_load((BDC / "replication-flow.yml").read_text())
CDS = {p.stem.split(".")[0].lower(): p.read_text() for p in (ROOT / "sap-s4hana" / "src" / "extraction").glob("*.ddls.asddls")}


def test_every_replicated_view_is_released_for_extraction():
    assert {o["view"].lower() for o in FLOW["objects"]} == set(CDS)
    for o in FLOW["objects"]:
        source = CDS[o["view"].lower()]
        assert re.search(r"@Analytics\.dataExtraction(\.enabled: true|: \{ enabled: true)", source), o["view"]
        assert o["delta"] == ("changeDataCapture" in source), f"{o['view']}: the flow and the view disagree about delta"


def test_keys_in_the_flow_are_the_keys_of_the_views():
    for o in FLOW["objects"]:
        keys = re.findall(r"^\s*key\s+.*?\bas\s+(\w+)|^\s*key\s+(?:\w+\.)?(\w+)\s*,", CDS[o["view"].lower()], flags=re.M | re.I)
        assert [a or b for a, b in keys] == o["key"], o["view"]


def test_bronze_reads_exactly_what_the_flow_writes():
    notebook = (ROOT / "microsoft-fabric" / "workspace" / "nb_10_bronze.Notebook" / "notebook-content.py").read_text()
    listed = re.search(r"^SAP = \[(.*?)\]", notebook, flags=re.S | re.M)[1]
    assert set(re.findall(r'"(\w+)"', listed)) == {o["target"] for o in FLOW["objects"]}


def test_mirroring_settings():
    target = FLOW["target"]
    assert (str(target["group_delta_by"]), target["file_type"], target["load_type"]) == ("None", "Parquet", "Initial and Delta")


def test_no_odp_over_rfc():
    text = "\n".join(p.read_text() for p in ROOT.joinpath("sap-business-data-cloud").rglob("*.yml"))
    assert "RODPS_" not in text and "ODP_" not in text and FLOW["source"]["container"] == "CDS_EXTRACTION"


@pytest.fixture(scope="module")
def commitment(lake):
    """Runs the Datasphere view on the landed files. Two HANA functions are defined as macros, the SQL text is untouched."""
    landing = ROOT / "data" / "landing" / "sap"
    lake.execute("CREATE OR REPLACE MACRO DAYS_BETWEEN(a, b) AS date_diff('day', a, b)")
    lake.execute("CREATE OR REPLACE MACRO TO_DATE(s, f) AS CAST(strptime(s, '%Y%m%d') AS DATE)")
    for o in FLOW["objects"]:
        keys = ", ".join(f'"{k}"' for k in o["key"])
        lake.execute(f"""CREATE OR REPLACE VIEW "{o['view']}" AS SELECT * FROM '{landing / (o['target'] + '.parquet')}'
                         QUALIFY ROW_NUMBER() OVER (PARTITION BY {keys} ORDER BY __sequence_number DESC) = 1""")
    sql = (BDC / "views" / "V_PURCHASE_ORDER_COMMITMENT.sql").read_text().replace(":P_KEY_DATE", "'20261130'")
    lake.execute(f"CREATE OR REPLACE TEMP TABLE commitment AS {sql}")
    return lake


def test_datasphere_and_fabric_agree_on_every_order_line(commitment):
    total, different = commitment.execute("""
        SELECT COUNT(*), COUNT(*) FILTER (WHERE f.po_no IS NULL OR c.po IS NULL OR c.late IS DISTINCT FROM f.days_late OR c.is_open IS DISTINCT FROM f.is_open
                                                OR c.misses IS DISTINCT FROM f.misses_need_by OR c.received IS DISTINCT FROM f.received_date)
        FROM (SELECT ltrim("PurchaseOrder", '0') AS po, CAST("PurchaseOrderItem" AS INT) AS item, "DaysLate" AS late, "IsOpen" = 'X' AS is_open, "MissesNeedByDate" = 'X' AS misses,
                     CAST(strptime("DeliveredDate", '%Y%m%d') AS DATE) AS received FROM commitment) c
        FULL JOIN gold.fact_po_line f ON f.po_no = c.po AND f.po_item = c.item""").fetchone()
    assert (total > 9000, different) == (True, 0)


def test_data_product_documents_are_valid():
    for name in ("purchase-order-commitment.csn.json", "ord-document.json"):
        assert not errors(BDC / "data-product" / name)


def test_data_product_describes_the_view(commitment):
    import json
    csn = json.loads((BDC / "data-product" / "purchase-order-commitment.csn.json").read_text())
    described = [e for e in csn["definitions"]["PurchaseOrderCommitmentService.PurchaseOrderCommitment"]["elements"] if not e.startswith("_")]
    assert described == [r[0] for r in commitment.execute("DESCRIBE commitment").fetchall()]


def test_the_same_plants_everywhere(contract):
    dac = yaml.safe_load((BDC / "data-access-control.yml").read_text())
    assert dac["criteria"] == [{"column": "PLANT", "applies_to": "Plant"}]
    dcl = "\n".join(p.read_text() for p in (ROOT / "sap-s4hana" / "src" / "extraction").glob("*.dcls.asdcls"))
    assert "M_BEST_WRK" in dcl
    assert "Access" in contract.roles["Site manager"]["rows"]

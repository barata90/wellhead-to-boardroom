"""Runs the real deployment script against a fake Fabric API and looks at what it would have created."""
import base64
import json
import re
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "microsoft-fabric"))
pytest.importorskip("fabric_cicd")
WORKSPACE = "11111111-1111-1111-1111-111111111111"


class Answer:
    def __init__(self, status=200, body=None):
        self.status_code, self._body, self.headers = status, body if body is not None else {}, {"Content-Type": "application/json"}
        self.text = json.dumps(self._body)
        self.content = self.text.encode()

    def json(self):
        return self._body


class FakeFabric:
    """Enough of the Fabric REST API for a deployment: items, definitions, endpoints, environments and shortcuts."""

    def __init__(self):
        self.items, self.definitions, self.shortcuts, self.order = {}, {}, [], []

    def request(self, method, url, headers=None, json=None, files=None, **_):
        path = re.sub(r"^https://[^/]+/v1", "", url).split("?")[0]
        rest = path.removeprefix(f"/workspaces/{WORKSPACE}")
        if method == "GET" and rest == "":
            return Answer(body={"id": WORKSPACE, "displayName": "W2B test", "capacityId": str(uuid.uuid4())})
        if method == "GET" and rest == "/items":
            return Answer(body={"value": list(self.items.values())})
        if method == "GET" and rest.endswith("/shortcuts"):
            return Answer(body={"value": []})
        if method == "POST" and rest.endswith("/shortcuts"):
            self.shortcuts.append(json)
            return Answer(201, json)
        if method == "POST" and rest == "/items":
            item = {"id": str(uuid.uuid4()), "type": json["type"], "displayName": json["displayName"], "description": json.get("description", ""), "folderId": json.get("folderId", "")}
            self.items[item["id"]] = item
            self.order.append(f"{item['type']}: {item['displayName']}")
            self.keep(item, json)
            return Answer(201, item)
        if method == "POST" and rest.endswith("/updateDefinition"):
            self.keep(self.items[rest.split("/")[2]], json)
            return Answer()
        kind = rest.strip("/").split("/")
        if method == "GET" and kind[0] in ("lakehouses", "warehouses"):
            host = {"lakehouses": "lake", "warehouses": "ware"}[kind[0]] + ".datawarehouse.fabric.microsoft.com"
            endpoint = {"provisioningStatus": "Success", "connectionString": host, "id": str(uuid.uuid4())}
            return Answer(body={"id": kind[1], "properties": {"sqlEndpointProperties": endpoint, "connectionString": host}})
        if kind[0] == "environments":
            return Answer(body={"value": [], "properties": {"publishDetails": {"state": "Success", "componentPublishInfo": {}}}, "publishDetails": {"state": "Success"}})
        return Answer(body={"value": []})

    def keep(self, item, body):
        parts = body.get("definition", {}).get("parts", [])
        self.definitions[(item["type"], item["displayName"])] = {p["path"]: base64.b64decode(p["payload"]).decode("utf-8", "replace") for p in parts}

    def id_of(self, kind, name):
        return next(i["id"] for i in self.items.values() if (i["type"], i["displayName"]) == (kind, name))


class Credential:
    def get_token(self, *_, **__):
        part = lambda d: base64.urlsafe_b64encode(json.dumps(d).encode()).decode().rstrip("=")
        expiry = datetime.now(timezone.utc) + timedelta(hours=1)
        return type("Token", (), {"token": f"{part({'alg': 'none'})}.{part({'exp': int(expiry.timestamp()), 'upn': 'release@sambuk.example'})}.x", "expires_on": int(expiry.timestamp())})()


@pytest.fixture(scope="module")
def fabric():
    import requests
    import deploy

    fake, original = FakeFabric(), requests.request
    requests.request = fake.request
    try:
        deploy.deploy("test", WORKSPACE, Credential())
    finally:
        requests.request = original
    return fake


def test_every_item_in_git_is_published(fabric):
    in_git = {json.loads(p.read_text())["metadata"]["type"] + ": " + json.loads(p.read_text())["metadata"]["displayName"]
              for folder in ("microsoft-fabric/workspace", "power-bi") for p in (ROOT / folder).rglob(".platform")}
    assert set(fabric.order) == in_git and len(in_git) >= 19


def test_storage_comes_before_code_and_the_pipeline_last(fabric):
    first_notebook = next(i for i, name in enumerate(fabric.order) if name.startswith("Notebook"))
    assert max(fabric.order.index("Lakehouse: W2B_Lakehouse"), fabric.order.index("Warehouse: W2B_Warehouse")) < first_notebook
    assert fabric.order[-1] == "DataPipeline: pl_daily"


def test_nothing_points_back_at_development(fabric):
    lakehouse = fabric.id_of("Lakehouse", "W2B_Lakehouse")
    for (kind, name), files in fabric.definitions.items():
        text = "\n".join(files.values())
        assert "dev-endpoint" not in text and "stw2bdev" not in text and "set-by-parameter-yml" not in text, (kind, name)
        if kind == "Notebook":
            assert f'"default_lakehouse": "{lakehouse}"' in text and f'"default_lakehouse_workspace_id": "{WORKSPACE}"' in text, name


def test_the_pipeline_runs_the_published_items(fabric):
    pipeline = json.loads(fabric.definitions[("DataPipeline", "pl_daily")]["pipeline-content.json"])
    published = {i["id"] for i in fabric.items.values()}
    activities = {a["name"]: a for a in pipeline["properties"]["activities"]}
    for a in activities.values():
        for key in ("notebookId", "dataflowId", "datasetId"):
            if key in a["typeProperties"]:
                assert a["typeProperties"][key] in published, a["name"]
    assert activities["Refresh semantic model"]["typeProperties"]["groupId"] == WORKSPACE
    assert activities["Publish ledger"]["linkedService"]["properties"]["typeProperties"]["endpoint"] == "ware.datawarehouse.fabric.microsoft.com"


def test_model_and_board_pack_read_the_warehouse_of_this_environment(fabric):
    for item, part in ((("SemanticModel", "Sambuk Upstream"), "expressions.tmdl"), (("PaginatedReport", "Board pack"), ".rdl")):
        text = next(v for k, v in fabric.definitions[item].items() if k.endswith(part))
        assert "ware.datawarehouse.fabric.microsoft.com" in text


def test_the_pipeline_waits_for_its_checks():
    """Every path from the first activity to the report goes through the quality gate and the reconciliation."""
    pipeline = json.loads((ROOT / "microsoft-fabric/workspace/pl_daily.DataPipeline/pipeline-content.json").read_text())
    before = {a["name"]: {d["activity"]: d["dependencyConditions"] for d in a["dependsOn"]} for a in pipeline["properties"]["activities"]}

    def needs(name):
        found = set()
        for parent, conditions in before[name].items():
            assert conditions == ["Succeeded"], (name, parent)
            found |= {parent} | needs(parent)
        return found

    assert {"Quality gate", "Reconcile with SAP", "Publish ledger"} <= needs("Refresh semantic model")
    assert before["Tell Power Automate it failed"] == {"Refresh semantic model": ["Failed", "Skipped"]}

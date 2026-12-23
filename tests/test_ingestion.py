"""Getting data in: OData with delta links, open mirroring, and what silver does with bad deliveries."""
import csv
import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "microsoft-fabric"))
sys.path.insert(0, str(ROOT / "microsoft-fabric" / "tests"))


# ---- OData -----------------------------------------------------------------------------------------------------

class S4:
    """A small OData V4 service: pages of two rows, delta links, one 503 and an expired link on request."""

    def __init__(self):
        self.plants = [{"Plant": p} for p in ("1000", "2100", "3100")]
        self.changes, self.busy, self.expired, self.seen = [], 1, False, []
        service = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                status, body, headers = service.answer(self.path, f"http://{self.headers['Host']}")
                self.send_response(status)
                for k, v in headers.items():
                    self.send_header(k, v)
                self.end_headers()
                self.wfile.write(json.dumps(body).encode())

            def log_message(self, *_):
                pass

        self.http = HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.http.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.http.server_port}/srv"

    def answer(self, path, host):
        self.seen.append(path)
        if self.busy:
            self.busy -= 1
            return 503, {}, {"Retry-After": "7"}
        if "deltatoken" in path:
            if self.expired:
                self.expired = False
                return 410, {}, {}
            rows, self.changes = self.changes, []
            return 200, {"value": rows, "@odata.deltaLink": f"{host}/srv/Plant?$deltatoken=2"}, {}
        start = int(path.split("$skiptoken=")[1]) if "skiptoken" in path else 0
        body = {"value": [dict(r) for r in self.plants[start:start + 2]]}
        if start + 2 < len(self.plants):
            body["@odata.nextLink"] = f"{host}/srv/Plant?$skiptoken={start + 2}"
        else:
            body["@odata.deltaLink"] = f"{host}/srv/Plant?$deltatoken=1"
        return 200, body, {}


@pytest.fixture
def source(tmp_path):
    import os
    import requests
    import time
    from run_local import code_cells

    scope = {"os": os, "json": json, "requests": requests, "time": time}
    cell = next(c for c in code_cells("nb_15_odata_delta") if "class ODataSource" in c)
    exec(compile(cell, "nb_15_odata_delta", "exec"), scope)
    service, waits = S4(), []
    client = scope["ODataSource"](service.url, "user", "secret", str(tmp_path / "state.json"), sleep=waits.append)
    yield service, client, waits
    service.http.shutdown()


def test_first_read_is_complete_and_waits_when_told(source):
    service, client, waits = source
    rows, full = client.changes("Plant")
    assert full and [r["Plant"] for r in rows] == ["1000", "2100", "3100"] and waits == [7.0]


def test_second_read_brings_only_changes_and_deletions(source):
    service, client, _ = source
    client.changes("Plant")
    service.changes = [{"Plant": "3200"}, {"Plant": "1000", "@removed": {"reason": "deleted"}}]
    rows, full = client.changes("Plant")
    assert not full and [(r["Plant"], r["__operation_type"]) for r in rows] == [("3200", "U"), ("1000", "D")]
    assert client.changes("Plant") == ([], False)


def test_an_expired_link_falls_back_to_a_full_read(source):
    service, client, _ = source
    client.changes("Plant")
    service.expired = True
    rows, full = client.changes("Plant")
    assert full and len(rows) == 3


# ---- open mirroring --------------------------------------------------------------------------------------------------

def test_mirrored_tickets_are_complete_and_unique(tmp_path):
    from open_mirroring import LandingZone, replay

    sent = pd.read_parquet(ROOT / "data" / "landing" / "other" / "truck_tickets.parquet")
    zone = LandingZone(tmp_path, "truck_tickets", ["TICKET"])
    for start in range(0, len(sent), 4000):
        zone.write(sent.iloc[start:start + 4000])
    zone.write(sent.tail(100))  # the last batch arrives again
    table = replay(tmp_path / "truck_tickets")
    assert table.TICKET.is_unique and set(table.TICKET) == set(sent.TICKET) and len(table) < len(sent)
    names = sorted(p.name for p in (tmp_path / "truck_tickets").glob("[0-9]*"))
    assert names == [f"{i:020d}.parquet" for i in range(1, len(names) + 1)]
    assert pd.read_parquet(tmp_path / "truck_tickets" / names[0]).columns[-1] == "__rowMarker__"


def test_a_ticket_without_a_number_is_refused(tmp_path):
    from open_mirroring import LandingZone

    with pytest.raises(ValueError):
        LandingZone(tmp_path, "truck_tickets", ["TICKET"]).write(pd.DataFrame({"TICKET": [None], "NET_T": [20.0]}))


# ---- planted defects ----------------------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def planted():
    out: dict[str, list[str]] = {}
    for r in csv.DictReader((ROOT / "data" / "truth" / "defects.csv").open()):
        out.setdefault(f"{r['source']}: {r['defect']}", []).append(r["key"])
    return out


def test_every_planted_defect_is_found(planted, lake):
    """The generator hides 147 defects in the deliveries and writes down where. Nothing may slip through."""
    one = lambda sql: lake.execute(sql).fetchone()[0]
    landing = ROOT / "data" / "landing"
    found = {
        "journal_item: batch delivered twice": one(f"SELECT COUNT(*) FROM '{landing}/sap/journal_item.parquet'") - one("SELECT COUNT(*) FROM silver.journal"),
        "truck_tickets: ticket sent twice": one(f"SELECT COUNT(*) FROM '{landing}/other/truck_tickets.parquet'") - one("SELECT COUNT(*) FROM silver.truck_ticket") - one("SELECT COUNT(*) FROM quarantine.rejected WHERE source = 'truck_tickets'"),
        "truck_tickets: net weight does not equal gross minus tare": one("SELECT COUNT(*) FROM quarantine.rejected WHERE source = 'truck_tickets'"),
        "production_daily: flare logged in thousand scf, not million": one("SELECT COUNT(DISTINCT prod_date) FROM silver.production WHERE unit_repaired"),
        "hse_hours: extra zero in hours worked": one("SELECT COUNT(*) FROM silver.hse_hours WHERE is_corrected"),
        "deferment_log: equipment tag typed without its dash": one("SELECT COUNT(*) FROM silver.deferment WHERE tag_repaired"),
        "deferment_log: equipment tag does not exist": one("SELECT COUNT(*) FROM quarantine.rejected WHERE source = 'deferment_log'"),
        "meter_daily: reading missing": one("SELECT COUNT(*) FROM silver.meter_reading WHERE tonnes IS NULL"),
        "employees: person sent twice": one(f"SELECT COUNT(*) FROM '{landing}/other/employees.parquet'") - one("SELECT COUNT(*) FROM silver.employee"),
    }
    assert found == {k: len(v) for k, v in planted.items()}


def test_nothing_disappears_quietly(lake):
    """Rows in = rows published + rows in quarantine + rows that were sent twice."""
    landed = lake.execute(f"SELECT COUNT(DISTINCT \"TICKET\") FROM '{ROOT}/data/landing/other/truck_tickets.parquet'").fetchone()[0]
    kept, aside = (lake.execute(q).fetchone()[0] for q in ("SELECT COUNT(*) FROM silver.truck_ticket", "SELECT COUNT(*) FROM quarantine.rejected WHERE source = 'truck_tickets'"))
    assert landed == kept + aside

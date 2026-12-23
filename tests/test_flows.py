"""The Power Automate flows, executed with fake connectors. Most tests are about what happens when something goes wrong."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "power-automate" / "simulator"))
from flowsim import ConnectorError, NoAnswer, run  # noqa: E402

RISKS = [{"[PO]": "4500012441/10", "[Material]": "SEAL FACE SET", "[Supplier]": "Halvorsen Seal Works", "[NeedBy]": "8 Nov 2026", "[Chance]": "0%"},
         {"[PO]": "4500012569/10", "[Material]": "SPIRAL WOUND GASKET", "[Supplier]": "Halvorsen Seal Works", "[NeedBy]": "4 Jan 2027", "[Chance]": "9%"}]


class Office:
    """Fake Power BI, SharePoint, Outlook, Teams and Approvals. Remembers everything it was asked to do."""

    def __init__(self, lists=None, rows=None, answer="Expedite the order", broken=()):
        self.lists, self.rows, self.answer, self.broken = lists or {}, rows if rows is not None else RISKS, answer, broken
        self.mails, self.posts, self.items, self.files, self.approvals, self.exports = [], [], [], [], [], []

    def connectors(self):
        def guarded(name, action):
            def call(p):
                if name in self.broken:
                    raise ConnectorError(f"{name}: 503 service unavailable")
                return action(p)
            return call

        def approve(p):
            self.approvals.append(p)
            if self.answer is None:
                raise NoAnswer
            return {"outcome": self.answer, "responses": [{"responder": {"displayName": "Maha K."}, "comments": "Air freight is fine"}]}

        def save(p):
            self.items.append(p)
            return {"ID": len(self.items)}

        return {n: guarded(n, a) for n, a in {
            "ExecuteDatasetQuery": lambda p: {"firstTableRows": self.rows},
            "GetItems": lambda p: {"value": self.lists.get(p["table"], [])},
            "PostItem": save, "PatchItem": save,
            "SendEmailV2": lambda p: self.mails.append(p),
            "PostMessageToConversation": lambda p: self.posts.append(p),
            "StartAndWaitForAnApproval": approve,
            "InitiateExportToFileForPaginatedReports": lambda p: self.exports.append(p) or {"$content-type": "application/pdf", "$content": "JVBERi0="},
            "CreateFile": lambda p: self.files.append(p) or {"{Link}": "https://sambuk.sharepoint.com/x"},
        }.items()}

    def told(self, address: str) -> list[str]:
        return [m["emailMessage/Subject"] for m in self.mails if m["emailMessage/To"].startswith(address)]


# ---- critical spare at risk ------------------------------------------------------------------------------------

def test_only_new_risks_are_asked_about():
    office = Office(lists={"Spare decisions": [{"Title": "4500012441/10"}]})
    r = run("CriticalSpareAtRisk", office.connectors())
    assert r.status == "Succeeded" and len(office.approvals) == 1
    assert "4500012569/10" in office.approvals[0]["WebhookApprovalCreationInput/details"]
    assert office.told("critical.spares") == ["Expedite order 4500012569/10"]
    decision = [i for i in office.items if i.get("item/Status") == "Expedite the order"]
    assert decision and decision[0]["item/DecidedBy"] == "Maha K."


def test_accepting_the_risk_is_recorded_and_nobody_is_mailed():
    office = Office(answer="Accept the risk")
    assert run("CriticalSpareAtRisk", office.connectors()).status == "Succeeded"
    assert not office.mails and sum(i.get("item/Status") == "Accept the risk" for i in office.items) == 2


def test_silence_is_escalated_after_two_days():
    office = Office(answer=None)
    r = run("CriticalSpareAtRisk", office.connectors())
    assert office.told("operations.manager") == ["No decision yet: SEAL FACE SET", "No decision yet: SPIRAL WOUND GASKET"]
    assert sum(i.get("item/Status") == "Escalated" for i in office.items) == 2
    assert r.status == "Succeeded"  # an unanswered question is a normal outcome, not a broken flow


def test_a_broken_model_is_reported_and_the_run_fails():
    office = Office(broken=("ExecuteDatasetQuery",))
    r = run("CriticalSpareAtRisk", office.connectors())
    assert r.status == "Failed" and "503" in r.message
    assert office.told("data-platform") == ["Critical spare at risk failed at Ask_the_semantic_model"]
    assert not office.approvals


def test_the_failure_is_logged_even_when_mail_is_down():
    office = Office(broken=("ExecuteDatasetQuery", "SendEmailV2"))
    r = run("CriticalSpareAtRisk", office.connectors())
    assert r.status == "Failed" and [i for i in office.items if i.get("item/Status") == "Failed"]


# ---- pipeline result ---------------------------------------------------------------------------------------------

def report(office, status, key="right"):
    body = {"runId": "r-1", "pipeline": "pl_daily", "status": status, "detail": "Quality gate closed", "startedAt": "2026-12-24T01:30:00Z"}
    return run("PipelineResult", office.connectors(), {"w2b_PipelineKey": "right"}, trigger={"headers": {"x-w2b-key": key}, "body": body})


def test_a_caller_without_the_key_is_refused():
    office = Office()
    r = report(office, "Failed", key="wrong")
    assert (r.response, r.status) == (401, "Cancelled") and not office.items and not office.mails


def test_an_empty_key_never_opens_the_door():
    office = Office()
    r = run("PipelineResult", office.connectors(), {"w2b_PipelineKey": ""}, trigger={"headers": {"x-w2b-key": ""}, "body": {"status": "Failed"}})
    assert r.response == 401


def test_the_first_failure_is_announced():
    office = Office(lists={"Pipeline runs": [{"Status": "Succeeded"}]})
    r = report(office, "Failed")
    assert r.response == 202 and len(office.posts) == 1 and office.told("data-platform") == ["pl_daily failed"]


def test_the_second_failure_in_a_row_is_only_written_down():
    office = Office(lists={"Pipeline runs": [{"Status": "Failed"}]})
    report(office, "Failed")
    assert not office.posts and not office.mails and len(office.items) == 1


def test_recovery_is_announced_once():
    office = Office(lists={"Pipeline runs": [{"Status": "Failed"}]})
    report(office, "Succeeded")
    assert len(office.posts) == 1 and "works again" in office.posts[0]["body/messageBody"]
    quiet = Office(lists={"Pipeline runs": [{"Status": "Succeeded"}]})
    report(quiet, "Succeeded")
    assert not quiet.posts


def test_mail_goes_out_when_teams_is_down():
    office = Office(broken=("PostMessageToConversation",))
    r = report(office, "Failed")
    assert "pl_daily failed" in office.told("data-platform") and r.response == 202


# ---- board pack -----------------------------------------------------------------------------------------------------

GOOD, CALENDAR = [{"[Blocked]": 0, "[LastPosting]": "2026-11-30"}], {"Closing calendar": [{"PublishOn": "2026-12-04"}]}


def publish(office):
    return run("PublishTheBoardPack", office.connectors(), now="2026-12-04T04:00:00+00:00")


def test_nothing_happens_on_an_ordinary_day():
    office = Office(rows=GOOD)
    assert publish(office).status == "Succeeded" and not office.exports and not office.mails


def test_the_pack_goes_to_the_board_after_approval():
    office = Office(lists=CALENDAR, rows=GOOD, answer="Approve")
    assert publish(office).status == "Succeeded"
    assert office.exports[0]["body/paginatedReportConfiguration/parameterValues"] == [{"name": "Month", "value": "2026-11-01"}]
    assert office.told("board") == ["Board pack 2026-11"] and office.mails[0]["emailMessage/Attachments"][0]["Name"] == "Board pack 2026-11.pdf"
    assert [f["folderPath"] for f in office.files] == ["/Board packs/Draft", "/Board packs/Sent"]


@pytest.mark.parametrize("rows", [[{"[Blocked]": 1, "[LastPosting]": "2026-11-30"}], [{"[Blocked]": 0, "[LastPosting]": "2026-10-31"}]], ids=["a check is blocked", "the month is not posted"])
def test_bad_data_never_reaches_the_cfo(rows):
    office = Office(lists=CALENDAR, rows=rows)
    publish(office)
    assert not office.exports and not office.approvals and office.told("data-platform") == ["Board pack held back"]


def test_a_rejection_goes_back_with_the_comment():
    office = Office(lists=CALENDAR, rows=GOOD, answer="Reject")
    publish(office)
    assert not office.told("board") and office.told("data-platform") == ["Board pack rejected"] and "Air freight" in office.mails[0]["emailMessage/Body"]


# ---- all flows ---------------------------------------------------------------------------------------------------------

def test_no_address_or_secret_is_typed_into_a_flow():
    for path in (ROOT / "power-automate" / "solution" / "Workflows").glob("*.json"):
        definition = json.loads(path.read_text())["properties"]["definition"]
        assert "@sambuk.example" not in json.dumps(definition["actions"]), path.name
        assert definition["parameters"].get("w2b_PipelineKey", {}).get("defaultValue", "") == ""


def test_every_flow_reports_its_own_failure():
    for path in (ROOT / "power-automate" / "solution" / "Workflows").glob("*.json"):
        actions = json.loads(path.read_text())["properties"]["definition"]["actions"]
        assert actions["When_something_fails"]["runAfter"] == {"Do_the_work": ["Failed", "TimedOut", "Skipped"]}


def test_a_skipped_branch_is_not_a_failure():
    """Found by this simulator: when an approval times out, the steps after it are skipped, and Power Automate counts a
    skipped last step behind a time-out as a failed run. The loop therefore ends in one common step."""
    office = Office(answer=None)
    r = run("CriticalSpareAtRisk", office.connectors())
    assert r.results["Record_the_decision"]["status"] == "Skipped" and r.results["Answered_or_escalated"]["status"] == "Succeeded"
    assert not office.told("data-platform")

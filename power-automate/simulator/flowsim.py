"""Runs a Power Automate flow definition on a laptop, with fake connectors.

It reads the same JSON that is imported into Power Automate and follows the rules of the Workflow Definition
Language that these flows use: run-after conditions, scopes, conditions, switches, loops, terminate, timeouts and
expressions. What it is for: testing the paths nobody clicks through by hand, such as "the approver never answers".
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable


class ConnectorError(Exception):
    """What a connector raises when the service refuses a call."""


class NoAnswer(Exception):
    """What a fake approval raises when nobody answers before the time limit."""


class Terminated(Exception):
    def __init__(self, status: str, message: str = ""):
        super().__init__(message)
        self.status, self.message = status, message


# ---- expressions -----------------------------------------------------------------------------------------

TOKEN = re.compile(r"\s*(?:(?P<string>'(?:[^']|'')*')|(?P<number>-?\d+(?:\.\d+)?)|(?P<name>[A-Za-z_][\w]*)|(?P<op>\?\[|\?\.|[()\[\],.]))")


class Expression:
    def __init__(self, text: str):
        self.tokens, at = [], 0
        while at < len(text):
            m = TOKEN.match(text, at)
            if not m:
                if text[at:].strip():
                    raise SyntaxError(f"cannot read {text[at:at + 40]!r}")
                break
            self.tokens.append((m.lastgroup, m[m.lastgroup]))
            at = m.end()
        self.at = 0
        self.tree = self.parse()
        if self.at != len(self.tokens):
            raise SyntaxError(f"left over: {self.tokens[self.at:]}")

    def peek(self):
        return self.tokens[self.at] if self.at < len(self.tokens) else (None, None)

    def take(self, expected=None):
        token = self.peek()
        if expected and token[1] != expected:
            raise SyntaxError(f"expected {expected}, found {token[1]}")
        self.at += 1
        return token

    def parse(self):
        kind, text = self.take()
        if kind == "string":
            node = ("value", text[1:-1].replace("''", "'"))
        elif kind == "number":
            node = ("value", float(text) if "." in text else int(text))
        elif kind == "name" and self.peek()[1] == "(":
            self.take("(")
            args = []
            while self.peek()[1] != ")":
                args.append(self.parse())
                if self.peek()[1] == ",":
                    self.take(",")
            self.take(")")
            node = ("call", text, args)
        elif kind == "name":
            node = ("value", {"true": True, "false": False, "null": None}[text])
        else:
            raise SyntaxError(f"unexpected {text}")
        while self.peek()[1] in ("[", "?[", ".", "?."):
            op = self.take()[1]
            if op.endswith("["):
                key = self.parse()
                self.take("]")
            else:
                key = ("value", self.take()[1])
            node = ("get", node, key, op.startswith("?"))
        return node


def braces(text: str) -> list[tuple[bool, str]]:
    """Splits 'a @{x} b' into text and expressions. Quotes inside an expression may contain braces."""
    parts, at = [], 0
    while (start := text.find("@{", at)) >= 0:
        depth, i, quoted = 1, start + 2, False
        while depth:
            c = text[i]
            quoted ^= c == "'"
            depth += (c == "{") - (c == "}") if not quoted else 0
            i += 1
        parts += [(False, text[at:start]), (True, text[start + 2:i - 1])]
        at = i
    return parts + [(False, text[at:])]


def as_text(value) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "True" if value else "False"
    return value if isinstance(value, str) else json.dumps(value) if isinstance(value, (dict, list)) else str(value)


# ---- the run -----------------------------------------------------------------------------------------------

class Run:
    def __init__(self, definition: dict, connectors: dict[str, Callable], parameters: dict, now: datetime, trigger: dict | None):
        self.definition, self.connectors, self.now, self.trigger = definition["properties"]["definition"], connectors, now, trigger or {}
        self.parameters = {k: v.get("defaultValue") for k, v in self.definition["parameters"].items()} | parameters
        self.results: dict[str, dict] = {}
        self.scopes: dict[str, list[str]] = {}
        self.items: list[tuple[str | None, Any]] = []
        self.calls: list[tuple[str, dict]] = []
        self.response: int | None = None
        self.status, self.message = "Succeeded", ""

    def execute(self) -> "Run":
        try:
            self.status = self.block(self.definition["actions"])
        except Terminated as end:
            self.status, self.message = end.status, end.message
        return self

    # ---- actions
    def block(self, actions: dict) -> str:
        """Runs a set of actions in run-after order and says how the set as a whole ended."""
        waiting = dict(actions)
        while waiting:
            ready = [n for n, a in waiting.items() if all(p in self.results and p not in waiting for p in a.get("runAfter", {}))]
            if not ready:
                raise ValueError(f"these actions wait for each other: {list(waiting)}")
            for name in ready:
                action = waiting.pop(name)
                wanted = action.get("runAfter", {})
                if all(self.results[p]["status"] in s for p, s in wanted.items()):
                    self.one(name, action)
                else:
                    self.skip(name, action)
        followed = {p for a in actions.values() for p in a.get("runAfter", {})}
        for name in actions:
            if name not in followed and self.failed_through(name, actions):
                return "Failed"
        return "Succeeded"

    def failed_through(self, name: str, actions: dict) -> bool:
        """A skipped last step counts as failed when it was skipped because something before it failed."""
        status = self.results[name]["status"]
        if status != "Skipped":
            return status in ("Failed", "TimedOut")
        before = actions[name].get("runAfter", {})
        return any(self.results[p]["status"] not in s and self.failed_through(p, actions) for p, s in before.items())

    def skip(self, name: str, action: dict) -> None:
        self.results[name] = {"name": name, "status": "Skipped"}
        for inner in self.inner(action):
            for child, a in inner.items():
                self.skip(child, a)

    @staticmethod
    def inner(action: dict) -> list[dict]:
        blocks = [action.get("actions", {}), action.get("else", {}).get("actions", {}), action.get("default", {}).get("actions", {})]
        return blocks + [c["actions"] for c in action.get("cases", {}).values()]

    def one(self, name: str, action: dict) -> None:
        record = self.results[name] = {"name": name, "status": "Running"}
        try:
            record["outputs"] = getattr(self, "do_" + action["type"].lower())(name, action)
            record.setdefault("done", "Succeeded")
        except (ConnectorError, KeyError, TypeError, IndexError, ValueError) as e:
            record["done"], record["error"] = "Failed", {"code": type(e).__name__, "message": str(e)}
        except NoAnswer:
            record["done"], record["error"] = "TimedOut", {"code": "ActionTimedOut", "message": f"no answer within {action.get('limit', {}).get('timeout')}"}
        record["status"] = record.pop("done")

    def do_openapiconnection(self, name, action):
        host = action["inputs"]["host"]
        operation = host["operationId"]
        parameters = self.value(action["inputs"]["parameters"])
        self.calls.append((name, parameters))
        return {"body": self.connectors[operation](parameters)}

    do_openapiconnectionwebhook = do_openapiconnection

    def do_scope(self, name, action):
        self.scopes[name] = list(action["actions"])
        self.results[name]["done"] = self.block(action["actions"])

    def do_if(self, name, action):
        chosen = action["actions"] if self.holds(action["expression"]) else action.get("else", {}).get("actions", {})
        self.results[name]["done"] = self.block(chosen)

    def do_switch(self, name, action):
        value = self.value(action["expression"])
        chosen = next((c["actions"] for c in action["cases"].values() if c["case"] == value), action.get("default", {}).get("actions", {}))
        self.results[name]["done"] = self.block(chosen)

    def do_foreach(self, name, action):
        ended = []
        for item in self.value(action["foreach"]) or []:
            self.items.append((name, item))
            ended.append(self.block(action["actions"]))
            self.items.pop()
        self.results[name]["done"] = "Failed" if "Failed" in ended else "Succeeded"

    def do_query(self, name, action):
        return {"body": [i for i in self.value(action["inputs"]["from"]) or [] if self.with_item(i, action["inputs"]["where"])]}

    def do_select(self, name, action):
        return {"body": [self.with_item(i, action["inputs"]["select"]) for i in self.value(action["inputs"]["from"]) or []]}

    def do_compose(self, name, action):
        return {"body": self.value(action["inputs"])}

    def do_response(self, name, action):
        self.response = action["inputs"]["statusCode"]

    def do_terminate(self, name, action):
        error = self.value(action["inputs"].get("runError", {}))
        raise Terminated(action["inputs"]["runStatus"], error.get("message", ""))

    # ---- values
    def with_item(self, item, expression):
        self.items.append((None, item))
        try:
            return self.value(expression)
        finally:
            self.items.pop()

    def holds(self, c) -> bool:
        (op, args), = c.items()
        if op == "and":
            return all(self.holds(a) for a in args)
        if op == "or":
            return any(self.holds(a) for a in args)
        if op == "not":
            return not self.holds(args)
        left, right = (self.value(a) for a in args)
        return {"equals": lambda: left == right, "greater": lambda: left > right, "greaterOrEquals": lambda: left >= right, "less": lambda: left < right}[op]()

    def value(self, x):
        if isinstance(x, dict):
            return {self.value(k): self.value(v) for k, v in x.items()}
        if isinstance(x, list):
            return [self.value(v) for v in x]
        if not isinstance(x, str):
            return x
        if x.startswith("@") and not x.startswith(("@{", "@@")):
            return self.compute(Expression(x[1:]).tree)
        return "".join(as_text(self.compute(Expression(t).tree)) if is_expression else t for is_expression, t in braces(x))

    def compute(self, node):
        if node[0] == "value":
            return node[1]
        if node[0] == "get":
            base, key = self.compute(node[1]), self.compute(node[2])
            if base is None and node[3]:
                return None
            if isinstance(base, dict):
                if key in base:
                    return base[key]
                if isinstance(key, str) and "/" in key:  # outputs('x')?['body/value']
                    for part in key.split("/"):
                        base = base.get(part) if isinstance(base, dict) else None
                    return base
                if node[3]:
                    return None
            return base[key]
        return self.call(node[1], [self.compute(a) for a in node[2]])

    def call(self, f: str, a: list):
        stamp = lambda t: t if isinstance(t, datetime) else datetime.fromisoformat(t.replace("Z", "+00:00"))
        iso = lambda t: t.strftime("%Y-%m-%dT%H:%M:%SZ")
        if f == "parameters":
            return self.parameters[a[0]]
        if f == "triggerBody":
            return self.trigger.get("body")
        if f == "triggerOutputs":
            return self.trigger
        if f in ("outputs", "body"):
            out = self.results[a[0]].get("outputs") or {}
            return out if f == "outputs" else out.get("body")
        if f == "item":
            return self.items[-1][1]
        if f == "items":
            return next(v for n, v in reversed(self.items) if n == a[0])
        if f == "result":
            return [self.results[n] for n in self.scopes[a[0]]]
        if f == "workflow":
            return {"name": "flow", "run": {"name": "run-1"}, "tags": {"environmentName": "test"}}
        if f == "utcNow":
            return iso(self.now)
        if f == "addDays":
            return iso(stamp(a[0]) + timedelta(days=a[1]))
        if f == "startOfMonth":
            return iso(stamp(a[0]).replace(day=1, hour=0, minute=0, second=0))
        if f == "addToTime" and a[2] == "Month":
            t = stamp(a[0])
            n = t.year * 12 + t.month - 1 + a[1]
            return iso(t.replace(year=n // 12, month=n % 12 + 1))
        if f == "formatDateTime":
            return stamp(a[0]).strftime(a[1].replace("yyyy", "%Y").replace("MM", "%m").replace("dd", "%d"))
        simple = {
            "equals": lambda x, y: x == y, "or": lambda *x: any(x), "and": lambda *x: all(x), "not": lambda x: not x, "length": len, "int": int, "string": as_text,
            "contains": lambda x, y: y in x, "first": lambda x: x[0] if x else None, "coalesce": lambda *x: next((v for v in x if v is not None), None), "concat": lambda *x: "".join(map(as_text, x)),
        }
        return simple[f](*a)


def run(flow: str, connectors: dict[str, Callable], parameters: dict | None = None, now: str = "2026-12-24T03:00:00+00:00", trigger: dict | None = None) -> Run:
    folder = Path(__file__).resolve().parents[1] / "solution" / "Workflows"
    definition = json.loads(next(folder.glob(f"{flow}-*.json")).read_text())
    return Run(definition, connectors, parameters or {}, datetime.fromisoformat(now).astimezone(timezone.utc), trigger).execute()

"""Validates files against the public JSON schema they name in "$schema", following references between schemas."""
from __future__ import annotations

import functools
import json
import os
import urllib.request
from pathlib import Path

from jsonschema import Draft7Validator
from referencing import Registry, Resource
from referencing.jsonschema import DRAFT7

MICROSOFT = "https://developer.microsoft.com/json-schemas/"
LOCAL = os.environ.get("W2B_SCHEMAS")  # a clone of github.com/microsoft/json-schemas, to work offline
SAP = Path(__file__).parent / "sap-schemas"  # Apache-2.0 packages @sap/csn-interop-specification 1.2.9 and @open-resource-discovery/specification 1.18.0


@functools.cache
def fetch(url: str) -> dict:
    url = url.split("#")[0]
    if (SAP / url.rsplit("/", 1)[-1]).exists() and not url.startswith(MICROSOFT):
        return json.loads((SAP / url.rsplit("/", 1)[-1]).read_text())
    if LOCAL and url.startswith(MICROSOFT):
        return json.loads((Path(LOCAL) / url.removeprefix(MICROSOFT)).read_text(encoding="utf-8-sig"))
    with urllib.request.urlopen(url, timeout=30) as answer:  # noqa: S310 - fixed https addresses from our own files
        return json.loads(answer.read().decode("utf-8-sig"))


registry = Registry(retrieve=lambda uri: Resource.from_contents(fetch(uri), default_specification=DRAFT7))


@functools.cache
def validator(url: str) -> Draft7Validator:
    return Draft7Validator({"$ref": url}, registry=registry)


def errors(path: Path) -> list[str]:
    content = json.loads(path.read_text())
    if "$schema" not in content:
        return []
    return [f"{path.name}: {'/'.join(map(str, e.absolute_path))}: {e.message[:200]}" for e in validator(content["$schema"]).iter_errors(content)]

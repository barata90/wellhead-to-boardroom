"""One definition, several engines: DAX and SQL must agree on every number, at every roll-up."""
import json
import math
from pathlib import Path

import pytest

from w2b import measures

EVIDENCE = Path(__file__).resolve().parents[1] / "evidence"


@pytest.fixture(scope="module")
def by_sql(lake, contract):
    return measures.compute(lake, contract)


@pytest.fixture(scope="module")
def by_dax():
    """Values computed by NusaBI's DAX engine from the same measures (see evidence/README.md)."""
    return {(r[0], r[1], *map(str, r[2:-1])): r[-1] for r in json.loads((EVIDENCE / "dax_nusabi.json").read_text()) if r[-1] is not None}


def test_dax_equals_sql(by_sql, by_dax):
    compared, wrong = 0, []
    for key, dax in by_dax.items():
        if key in by_sql:
            compared += 1
            if not math.isclose(dax, by_sql[key], rel_tol=1e-9, abs_tol=1e-6):
                wrong.append((key, dax, by_sql[key]))
    assert not wrong, wrong[:10]
    assert compared > 2900


def test_nothing_is_missing_on_either_side(by_sql, by_dax, contract):
    public = {k["name"] for k in contract.kpis if not k.get("confidential")}
    only_sql = [k for k in by_sql if k[0] in public and k not in by_dax and by_sql[k] != 0]
    checked = {(k[0], k[1]) for k in by_sql}
    only_dax = [k for k in by_dax if (k[0], k[1]) in checked and k not in by_sql and by_dax[k] != 0]
    assert not only_sql, only_sql[:10]
    assert not only_dax, only_dax[:10]


def test_no_measure_about_the_past_has_a_value_in_the_future(by_dax, lake):
    """The calendar runs into next year. DAX and SQL once agreed on a rolling rate for months without any data."""
    last = lake.execute("SELECT MAX(year_month) FROM gold.dim_date WHERE is_closed_month").fetchone()[0]
    ahead = {k[0] for k in by_dax if k[1] == "month" and k[2] > last}
    assert ahead == {"Open order value", "Quality rules passed"}, "orders are promised for next year, and a rule has no month"


def test_unit_cost_change_has_no_remainder(by_dax):
    """Spending part + volume part = the whole change."""
    changes = {k[1:]: v for k, v in by_dax.items() if k[0] == "Unit cost change" and k[1] == "month"}
    assert len(changes) > 20
    for key, change in changes.items():
        parts = by_dax[("Unit cost change from spending", *key)] + by_dax[("Unit cost change from volume", *key)]
        assert math.isclose(change, parts, abs_tol=1e-9)

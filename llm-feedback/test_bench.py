"""Run with: python -m pytest test_bench.py"""
import re

import pytest
import yaml

from bench import DATA, NEEDS, VALUES, TMS, assess, expected


def view_of(need, query=None, **changes):
    query = query or need[5]
    body = {"entity": need[1], "permissions": sorted({f"{need[1]}::{i}" for i in re.findall(r"\.(get_\w+)\(", query)}),
            "parameters": [{"name": p, "type": type(VALUES[p]).__name__} for p in need[3]], "query": query}
    return yaml.safe_dump({"v": {**body, **changes}})


ANSWERABLE = [n for n in NEEDS if n[4]]


@pytest.mark.parametrize("need", ANSWERABLE, ids=lambda n: n[0])
def test_reference_is_valid_and_correct_and_the_result_discriminates(need):
    assert 5 < len(expected(need)) < len(DATA[need[1]]) - 5
    result = assess(view_of(need), need)
    assert result["correct"], result
    assert result["extra_permissions"] == []


def test_every_reference_is_wrong_for_the_other_needs():
    for a in ANSWERABLE:
        for b in ANSWERABLE:
            if a is not b and a[1] == b[1] and a[3] == b[3]:
                assert not assess(view_of(a), b)["correct"], (a[0], b[0])


N = {n[0]: n for n in NEEDS}


@pytest.mark.parametrize("text, message", [
    (view_of(N["t02"], "Truck.get_speed().greaterThan(80)"), "Number(80)"),
    (view_of(N["t02"], "Truck.get_speed() > 80"), "greaterThan"),
    (view_of(N["t02"], "Truck.get_velocity().greaterThan(Number(80))", permissions=["Truck::Get Speed", "Truck::Get Velocity"]), "Get Velocity"),
    (view_of(N["t02"], permissions=["Truck::Get Location"]), "without declaring their permission: get_speed"),
    (view_of(N["t02"], "Truck.get_speed()"), "true or false"),
    (view_of(N["t01"], "Truck.get_location().inside(zone)"), "no operation 'inside'"),
    (view_of(N["t01"], parameters=[{"name": "zone", "type": "Zone"}]), "unknown type 'Zone'"),
    (view_of(N["t01"], "Truck.get_location().within(area)"), "not used"),
    (view_of(N["t11"], "Truck.get_maintenance_cost().greaterThan(limit)"), "does not correspond to a query interface"),
    ("v: [", "YAML"), ("hello", "exactly one view"),
])
def test_wrong_views_are_rejected_with_a_useful_message(text, message):
    result = assess(text, N["t02"])
    assert result["valid"] is False and any(message in e for e in result["errors"]), result


def test_declining_is_only_correct_when_there_is_no_answer():
    assert assess("NOT_EXPRESSIBLE: no interface", N["t11"])["correct"]
    assert not assess("NOT_EXPRESSIBLE: no interface", N["t01"])["correct"]


def test_hidden_attributes_have_no_interface():
    assert "get_maintenance_cost" not in TMS["Truck"]["erdt:queryInterfaces"] and "maintenance_cost" in TMS["Truck"]["properties"]

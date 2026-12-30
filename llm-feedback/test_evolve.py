"""Run with: python -m pytest test_evolve.py"""
import copy

import pytest

from evolve_bench import CODE, NEEDS, VIEW, assess_code, assess_generator, assess_views, expected


def test_the_initial_systems_are_right():
    assert assess_code({}, "none")["problems"] == {} and assess_views({}, "none")["problems"] == {}


@pytest.mark.parametrize("change", ["platform", "audit"])
def test_the_change_is_needed_and_the_generator_solves_it(change):
    assert len(assess_code({}, change)["problems"]) == 12
    result = assess_generator(change)
    assert result["problems"] == {} and result["lines"] > 0


def test_business_rule():
    before = {n for n in NEEDS if expected(n, "none") != expected(n, "business")}
    assert before >= {"a02", "a03", "a05", "a06"}
    changed = {n: copy.deepcopy(VIEW[n]) for n in before}
    for view in changed.values():
        view["permissions"].append("Truck::Get Status")
        view["query"] = f'({view["query"]}) and Truck.get_status().notEquals(String("out of service"))'
    assert set(assess_views({}, "business")["problems"]) >= {"a02", "a03", "a05", "a06"}
    assert assess_views(changed, "business")["problems"] == {}


def test_closest():
    assert set(assess_code({}, "closest")["problems"]) == {"a02", "b06"}
    assert assess_views({"a02": "NOT_EXPRESSIBLE", "b06": "NOT_EXPRESSIBLE"}, "closest")["problems"] == {"a02": "declined", "b06": "declined"}


def test_audit_is_checked():
    wrong = {n: t.replace("has_permission)", "has_permission, audit)", 1) for n, t in CODE.items()}
    assert set(assess_code(wrong, "audit")["problems"].values()) == {"wrong audit"}
    assert assess_code({"a01.py": "x ="}, "none")["errors"][0].startswith("a01: SyntaxError")


def test_the_layered_system():
    assert assess_code({}, "none", "layer") == {"errors": [], "problems": {}, "files": 0, "lines": 0}
    assert len(assess_code({}, "platform", "layer")["problems"]) == 12
    assert len(assess_code({}, "audit", "layer")["problems"]) == 12
    assert set(assess_code({}, "closest", "layer")["problems"]) == {"a02", "b06"}

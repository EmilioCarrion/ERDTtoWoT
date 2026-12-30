"""Run with: python -m pytest test_cycle.py"""
import copy
import re

import pytest
import yaml

from cycle_bench import assess_logic, assess_model, assess_service, REFERENCE_LOGIC, LOGIC
from erdt_check import parse
from scenarios import NEW, PARTICIPANTS

ALL = {"participants": PARTICIPANTS, **NEW}


@pytest.mark.parametrize("name", ALL)
def test_the_reference_is_valid_and_perfect(name):
    result = assess_model(yaml.safe_dump(ALL[name]["model"]), name)
    assert result["errors"] == [] and result["perfect"], result


@pytest.mark.parametrize("name", NEW)
def test_the_names_are_in_the_text(name):
    for entity, spec in NEW[name]["model"]["entities"].items():
        assert f"({entity})" in NEW[name]["text"]
        for attribute in spec["attributes"]:
            assert f"({attribute})" in NEW[name]["text"], attribute


def changed(edit, name="greenhouse"):
    model = copy.deepcopy(NEW[name]["model"])
    edit(model["entities"], model["relationships"])
    return assess_model(yaml.safe_dump(model), name)


def test_differences_are_found():
    assert ("query", "Greenhouse", "position") in changed(lambda e, r: e["Greenhouse"]["interfaces"].update(get_position={"type": "query"}))["extra"]
    assert ("outgoing", "Greenhouse", "temperature") in changed(lambda e, r: e["Greenhouse"]["outgoing_events"].clear())["missing"]
    result = changed(lambda e, r: r["belongs_to"]["entities"].update(Greenhouse="many"))
    assert not result["perfect"] and result["errors"] == []


def test_wrong_models_are_rejected():
    assert "not historical" in changed(lambda e, r: e["Greenhouse"]["interfaces"].update(get_humidity_history={"type": "query"}))["errors"][0]
    assert "is derived" in changed(lambda e, r: e["CropBed"]["interfaces"].update(x={"type": "update", "parameters": ["water_per_area"]}))["errors"][0]
    assert "unknown entity" in changed(lambda e, r: r.update(x={"entities": {"Greenhouse": "one", "Ghost": "one"}}))["errors"][0]
    assert parse("a: [")[1] and parse("hello")[1]


VIEWS = {
    "greenhouse": ["{e}.get_temperature().greaterThan(Number(30)) and {e}.get_roof_open().equals(Boolean(False))", '{e}.get_humidity().greaterThan(Number(70)) and {e}.get_name().contains(String("North"))', "{e}.get_temperature_history(20).unique().count() == 1"],
    "hospital": ["{e}.get_oxygen().lessThan(Number(90)) or {e}.get_heart_rate().greaterThan(Number(110))", "{e}.get_heart_rate_history(10).unique().count() > 1 and {e}.get_oxygen().greaterThanOrEqual(Number(95))", "{e}.get_heart_rate().lessThan(Number(50))"],
    "parking": ['{e}.get_state().equals(String("free")) and {e}.get_power().greaterThanOrEqual(Number(22))', '{e}.get_state().notEquals(String("broken"))', '({e}.get_state().equals(String("charging")) and {e}.get_power().lessThan(Number(11))) or ({e}.get_state().equals(String("broken")) and {e}.get_power().greaterThan(Number(50)))'],
    "windfarm": ["{e}.get_power().equals(Number(0)) and {e}.get_wind_speed().greaterThanOrEqual(Number(5)) and {e}.get_wind_speed().lessThanOrEqual(Number(25))", '({e}.get_model_name().endsWith(String("90")) or {e}.get_model_name().contains(String("G"))) and {e}.get_gearbox_temperature().greaterThan(Number(80))', "{e}.get_power_history(15).unique().count() == 1"],
    "museum": ["{e}.get_humidity().lessThan(Number(40)) or {e}.get_humidity().greaterThan(Number(60))", '{e}.get_name().contains(String("East")) and {e}.get_light().greaterThan(Number(200))', "{e}.get_humidity_history(15).unique().count() > 3"],
}


@pytest.mark.parametrize("name", NEW)
def test_reference_views(name):
    entity = NEW[name]["data"][0]
    for n, query in enumerate(VIEWS[name]):
        query = query.format(e=entity)
        text = yaml.safe_dump({"v": {"entity": entity, "permissions": sorted({f"{entity}::{i}" for i in re.findall(r"\.(get_\w+)\(", query)}), "query": query}})
        result = assess_service(text, NEW[name]["model"], name, n)
        assert result["right"] and 3 < result["expected"] < 197, (n, result)
    assert not assess_service(text, NEW[name]["model"], name, 0)["right"]


@pytest.mark.parametrize("task", LOGIC, ids=lambda t: t[2])
def test_reference_logic(task):
    result = assess_logic(REFERENCE_LOGIC[task], task)
    assert result["errors"] == [] and result["right"], result
    kind = "def should_emit(before, after):\n    return False" if task in list(LOGIC)[:7] else "def compute(entity, related):\n    return None"
    assert not assess_logic(kind, task)["right"]


def test_logic_that_breaks_with_missing_values_is_reported():
    task = ("greenhouse", "Greenhouse", "open_roof")
    result = assess_logic('def should_emit(before, after):\n    return after["temperature"] > 35 and before["temperature"] <= 35', task)
    assert "KeyError" in result["errors"][0]
    assert not assess_logic('def should_emit(before, after):\n    return after.get("temperature", 0) > 35', task)["right"]

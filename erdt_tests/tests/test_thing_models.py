"""Checks that hold for the Thing Models of every industry model."""

import copy

import pytest

from ..models.core import AttributeType, InterfaceType
from ..models.industries import agriculture, automotive, energy, healthcare, logistics, manufacturing, smart_city
from ..transformation.erdt_to_wot import transform_erdt_to_wot
from ..validation.wot_validator import validate_wot_thing_model

MODELS = {
    "logistics": logistics.create_logistics_model,
    "manufacturing": manufacturing.create_manufacturing_model,
    "healthcare": healthcare.create_healthcare_model,
    "smart_city": smart_city.create_smart_city_model,
    "automotive": automotive.create_automotive_model,
    "energy": energy.create_energy_model,
    "agriculture": agriculture.create_agriculture_model,
}


@pytest.fixture(params=MODELS, ids=str)
def pair(request):
    model = MODELS[request.param]()
    return model, transform_erdt_to_wot(model)


def test_every_thing_model_is_valid_wot_1_1(pair):
    model, tms = pair
    assert set(tms) == {e.name for e in model.entities}
    for name, tm in tms.items():
        valid, errors = validate_wot_thing_model(tm)
        assert valid, f"{name}: {errors}"


def test_validator_rejects_invalid_models(pair):
    _, tms = pair
    broken = copy.deepcopy(next(iter(tms.values())))
    broken["@type"] = "Thing"
    broken["properties"] = "none"
    assert not validate_wot_thing_model(broken)[0]


def test_no_deployment_details(pair):
    """Types carry no endpoints or credentials."""
    _, tms = pair
    for tm in tms.values():
        assert "id" not in tm and "securityDefinitions" not in tm
        for group in ("properties", "actions", "events"):
            assert all("forms" not in a for a in tm[group].values())


def test_attributes_are_preserved(pair):
    model, tms = pair
    for entity in model.entities:
        props = tms[entity.name]["properties"]
        assert set(props) == {a.name for a in entity.attributes}
        for a in entity.attributes:
            assert props[a.name]["erdt:attributeType"] == a.attribute_type.value
            if a.attribute_type == AttributeType.DERIVED:
                assert props[a.name]["readOnly"]


def test_interfaces_are_preserved(pair):
    model, tms = pair
    for i in model.interfaces:
        tm = tms[i.entity.name]
        if i.interface_type == InterfaceType.QUERY:
            assert i.name in tm["erdt:queryInterfaces"]
        else:
            setter = any(i.name in p.get("erdt:updatedBy", []) for p in tm["properties"].values())
            assert setter != (i.name in tm["actions"]), i.name


def test_data_flows_are_preserved(pair):
    model, tms = pair
    for e in model.incoming_events:
        assert tms[e.target_interface.entity.name]["events"][e.name]["erdt:triggers"] == e.target_interface.name
    for e in model.outgoing_events:
        action = tms[e.source_interface.entity.name]["actions"][e.name]
        assert action["erdt:emittedBy"] == e.source_interface.name
        assert action["erdt:condition"] == e.trigger_condition != ""


def test_relationships_are_preserved(pair):
    model, tms = pair
    for r in model.relationships:
        for a in r.entities:
            for b in r.entities:
                if a.name != b.name:
                    assert any(l["rel"] == f"erdt:{r.name}" and l["href"] == f"./{b.name}.tm.jsonld"
                               for l in tms[a.name]["links"])

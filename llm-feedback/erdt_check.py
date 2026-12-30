"""Textual form of the ERDT metamodel: validation, transformation into Thing Models, and comparison with a reference."""
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).parent.parent))
from erdt_tests.models.core import (Attribute, DerivedAttribute, Entity, ERDTModel, HistoricalAttribute, IncomingEvent, Interface,  # noqa: E402
                                    InterfaceType, OutgoingEvent, Relationship, ValueSet)
from erdt_tests.transformation.erdt_to_wot import transform_erdt_to_wot  # noqa: E402
from erdt_tests.validation.wot_validator import validate_wot_thing_model  # noqa: E402

TYPES = {"String": "String", "Number": "Float", "Boolean": "Boolean", "Coordinate": "GeoCoordinates"}
KEYS = {"attributes": {"type", "kind", "computation"}, "interfaces": {"type", "parameters", "relationship", "returns"},
        "incoming_events": {"interface", "source"}, "outgoing_events": {"interface", "condition", "target"}}


def parse(text):
    """Return (model, errors)."""
    try:
        model = yaml.safe_load(text)
    except yaml.YAMLError as error:
        return None, [f"the text is not valid YAML: {' '.join(str(error).split())}"]
    if not isinstance(model, dict) or not isinstance(model.get("entities"), dict):
        return None, ["the text must contain 'entities' and, if there are any, 'relationships'"]
    errors = [f"unknown section '{k}'" for k in set(model) - {"entities", "relationships"}]
    model["relationships"] = model.get("relationships") or {}
    if not isinstance(model["relationships"], dict):
        return None, ["'relationships' must be a map from the name of each relationship to its content"]
    for name, entity in model["entities"].items():
        if not isinstance(entity, dict):
            return None, [f"the entity '{name}' has no content"]
        errors += [f"{name}: unknown section '{k}'" for k in set(entity) - set(KEYS)]
        for section, allowed in KEYS.items():
            entity[section] = entity.get(section) or {}
            if not isinstance(entity[section], dict) or not all(isinstance(v, dict) for v in entity[section].values()):
                return None, errors + [f"{name}.{section} must be a map from each name to its properties"]
            errors += [f"{name}.{section}.{n}: unknown property '{k}'" for n, v in entity[section].items() for k in set(v) - allowed]
    entities = model["entities"]
    for name, relationship in model["relationships"].items():
        ends = relationship.get("entities") if isinstance(relationship, dict) else None
        if not isinstance(ends, dict) or len(ends) < 2:
            errors.append(f"the relationship '{name}' must have 'entities' with at least two entities and their cardinality")
            relationship = model["relationships"][name] = {"entities": {}}
            continue
        errors += [f"the relationship '{name}' uses the unknown entity '{e}'" for e in ends if e not in entities]
        errors += [f"the cardinality of '{e}' in the relationship '{name}' must be one or many" for e, c in ends.items() if c not in ("one", "many")]
    for name, entity in entities.items():
        attributes = entity["attributes"]
        for a, spec in attributes.items():
            if spec.get("type") not in TYPES:
                errors.append(f"{name}.{a}: the type must be one of {', '.join(TYPES)}")
            if spec.get("kind", "regular") not in ("regular", "historical", "derived"):
                errors.append(f"{name}.{a}: the kind must be regular, historical, or derived")
            if spec.get("kind") == "derived" and not spec.get("computation"):
                errors.append(f"{name}.{a}: a derived attribute must declare its computation")
        for i, spec in entity["interfaces"].items():
            kind, where = spec.get("type"), f"{name}.{i}"
            parameters = spec["parameters"] = spec.get("parameters") or []
            if kind == "query":
                a = target(i)
                if not i.startswith("get_") or a not in attributes and i[4:] not in attributes:
                    errors.append(f"{where}: a query interface must be called get_ followed by an attribute of {name} (and _history to return its past values)")
                elif i.endswith("_history") and i[4:] not in attributes and attributes[a].get("kind") != "historical":
                    errors.append(f"{where}: the attribute '{a}' is not historical, so it has no history")
            elif kind == "update":
                if not parameters:
                    errors.append(f"{where}: an update interface must have as parameters the attributes that it modifies")
                errors += [f"{where}: the parameter '{p}' is not an attribute of {name}" for p in parameters if p not in attributes]
                errors += [f"{where}: '{p}' is derived, so it cannot be updated" for p in parameters if attributes.get(p, {}).get("kind") == "derived"]
            elif kind == "relationship":
                if name not in model["relationships"].get(spec.get("relationship"), {}).get("entities", {}):
                    errors.append(f"{where}: a relationship interface must have in 'relationship' the name of a relationship of {name}")
            elif kind != "analytical":
                errors.append(f"{where}: the type must be query, update, relationship, or analytical")
        for section, kinds in (("incoming_events", ("update", "relationship")), ("outgoing_events", ("update", "relationship", "analytical"))):
            for e, spec in entity[section].items():
                if entity["interfaces"].get(spec.get("interface"), {}).get("type") not in kinds:
                    errors.append(f"{name}.{e}: 'interface' must be the name of an interface of {name} of type {' or '.join(kinds)}")
                if section == "outgoing_events" and not spec.get("condition"):
                    errors.append(f"{name}.{e}: an outgoing event must declare its condition")
    if not errors:
        try:
            for name, tm in thing_models(model).items():
                ok, problems = validate_wot_thing_model(tm)
                errors += [f"the Thing Model of {name} is not valid: {p}" for p in ([] if ok else problems)]
        except ValueError as error:
            errors.append(str(error))
    return model, errors


def target(interface):
    return interface[4:].removesuffix("_history")


def thing_models(model):
    """Apply the transformation of the method."""
    result = ERDTModel(name="Digital Twin")
    entities, interfaces = {}, {}
    for name, spec in model["entities"].items():
        entity = entities[name] = Entity(name=name)
        for a, s in spec["attributes"].items():
            values = ValueSet(TYPES[s["type"]])
            kind = s.get("kind", "regular")
            entity.add_attribute(HistoricalAttribute(a, values) if kind == "historical" else DerivedAttribute(a, values, "", str(s["computation"])) if kind == "derived" else Attribute(a, values))
        result.add_entity(entity)
        for i, s in spec["interfaces"].items():
            interfaces[name, i] = Interface(name=i, entity=entity, interface_type=InterfaceType(s["type"]), parameters=[str(p) for p in s["parameters"]])
            result.add_interface(interfaces[name, i])
        for e, s in spec["incoming_events"].items():
            result.add_incoming_event(IncomingEvent(e, interfaces[name, s["interface"]], event_source=str(s.get("source", ""))))
        for e, s in spec["outgoing_events"].items():
            result.add_outgoing_event(OutgoingEvent(e, interfaces[name, s["interface"]], event_target=str(s.get("target", "")), trigger_condition=str(s["condition"])))
    for name, s in model["relationships"].items():
        result.add_relationship(Relationship(name=name, entities=[entities[e] for e in s["entities"]], cardinality=s["entities"]))
    return transform_erdt_to_wot(result)


def units(model):
    """The decisions of a model, without the names of interfaces, events, and relationships."""
    found = set()
    for name, entity in model["entities"].items():
        found.add(("entity", name))
        interfaces = entity["interfaces"]
        for a, s in entity["attributes"].items():
            found |= {("attribute", name, a), ("type", name, a, s["type"]), ("kind", name, a, s.get("kind", "regular"))}
        for i, s in interfaces.items():
            if s["type"] == "query":
                found.add(("history" if i.endswith("_history") else "query", name, target(i)))
            elif s["type"] == "update":
                found |= {("update", name, p) for p in s["parameters"]}
            elif s["type"] == "relationship":
                found.add(("assign", *sorted(model["relationships"][s["relationship"]]["entities"])))
        for section in ("incoming_events", "outgoing_events"):
            for s in entity[section].values():
                interface = interfaces[s["interface"]]
                about = interface["parameters"] if interface["type"] == "update" else ["(relationship)" if interface["type"] == "relationship" else "(analysis)"]
                found |= {(section.split("_")[0], name, p) for p in about}
    for s in model["relationships"].values():
        ends = tuple(sorted(s["entities"]))
        found |= {("relationship", *ends), ("cardinality", *(f"{e}:{s['entities'][e]}" for e in ends))}
    return found

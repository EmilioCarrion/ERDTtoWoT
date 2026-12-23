"""
ERDT to WoT Thing Model transformation.

This module transforms ERDT models to W3C WoT 1.1 Thing Models (TMs). An ERDT Entity
is a type, so it becomes one TM. Instances (e.g. each truck of a fleet) are created by
the runtime platform from that TM: Eclipse Ditto generates both the Thing skeleton and
the Thing Description of each instance when a Thing references the TM.

TMs carry no endpoints or credentials. Those belong to the platform connections.
"""

from typing import Dict, Any, List
from ..models.core import (
    ERDTModel,
    Entity,
    Attribute,
    HistoricalAttribute,
    DerivedAttribute,
    AttributeType,
    Interface,
    InterfaceType,
    IncomingEvent,
    OutgoingEvent,
)


def _map_value_set_to_json_schema(value_set_name: str) -> Dict[str, Any]:
    """
    Map ERDT ValueSet to JSON Schema type.
    
    Args:
        value_set_name: Name of the value set
        
    Returns:
        JSON Schema type definition
    """
    # Common type mappings
    type_mapping = {
        "String": {"type": "string"},
        "Integer": {"type": "integer"},
        "Float": {"type": "number"},
        "Boolean": {"type": "boolean"},
        "DateTime": {"type": "string", "format": "date-time"},
        "GeoCoordinates": {
            "type": "object",
            "properties": {
                "latitude": {"type": "number"},
                "longitude": {"type": "number"}
            }
        },
    }
    
    # Return mapped type or default to object for custom types
    return type_mapping.get(value_set_name, {"type": "object", "description": value_set_name})


# Terms without a WoT counterpart are kept under the "erdt" prefix, so that no
# information of the conceptual model is lost in the transformation.
WOT_TD_CONTEXT = "https://www.w3.org/2022/wot/td/v1.1"
ERDT_CONTEXT = {"erdt": "https://erdt.example.org/"}


def _create_property_from_attribute(attribute: Attribute, interfaces: List[Interface]) -> Dict[str, Any]:
    """Create a WoT property from an ERDT attribute.

    The attribute is writable only if an update interface of its entity takes it as a parameter.
    """
    schema = _map_value_set_to_json_schema(attribute.value_set.name)
    property_def = {"title": attribute.name, **schema}
    if attribute.description:
        property_def["description"] = attribute.description

    setters = [
        i.name for i in interfaces
        if i.interface_type == InterfaceType.UPDATE and attribute.name in i.parameters
    ]
    is_derived = attribute.attribute_type == AttributeType.DERIVED
    property_def["readOnly"] = is_derived or not setters
    property_def["observable"] = True
    property_def["erdt:attributeType"] = attribute.attribute_type.value
    if is_derived and getattr(attribute, "computation_description", ""):
        property_def["erdt:computation"] = attribute.computation_description
    if setters and not is_derived:
        property_def["erdt:updatedBy"] = setters
    return property_def


def _create_action_from_interface(interface: Interface) -> Dict[str, Any]:
    """Create a WoT action from an ERDT interface that is not a plain getter or setter."""
    action_def: Dict[str, Any] = {"title": interface.name}
    if interface.description:
        action_def["description"] = interface.description
    if interface.parameters:
        action_def["input"] = {
            "type": "object",
            "properties": {param: {} for param in interface.parameters},
        }
    if interface.returns:
        action_def["output"] = {"description": interface.returns}
    action_def["erdt:interfaceType"] = interface.interface_type.value
    if interface.security_constraints:
        action_def["erdt:securityConstraints"] = interface.security_constraints
    return action_def


def _create_event_from_incoming_event(event: IncomingEvent) -> Dict[str, Any]:
    """Create a WoT event from an ERDT incoming event: the physical entity emits it."""
    event_def: Dict[str, Any] = {"title": event.name}
    if event.description:
        event_def["description"] = event.description
    event_def["data"] = {
        "type": "object",
        "properties": {param: {} for param in event.target_interface.parameters},
    }
    event_def["erdt:triggers"] = event.target_interface.name
    if event.event_source:
        event_def["erdt:eventSource"] = event.event_source
    return event_def


def _create_action_from_outgoing_event(event: OutgoingEvent) -> Dict[str, Any]:
    """Create a WoT action from an ERDT outgoing event: the twin invokes it on the physical entity.

    The condition is declared, not executed: its evaluation is implemented manually.
    """
    action_def: Dict[str, Any] = {"title": event.name}
    if event.description:
        action_def["description"] = event.description
    action_def["erdt:emittedBy"] = event.source_interface.name
    if event.trigger_condition:
        action_def["erdt:condition"] = event.trigger_condition
    if event.event_target:
        action_def["erdt:eventTarget"] = event.event_target
    return action_def


def _add(affordances: Dict[str, Any], name: str, definition: Dict[str, Any], entity: Entity) -> None:
    if name in affordances:
        raise ValueError(f"Duplicate affordance '{name}' in entity '{entity.name}'")
    affordances[name] = definition


def transform_erdt_to_wot(erdt_model: ERDTModel) -> Dict[str, Dict[str, Any]]:
    """
    Transform an ERDT model to WoT Thing Models, one per entity.

    Mapping:
    - Entity                                -> Thing Model
    - Attribute                             -> Property (erdt:attributeType keeps regular/historical/derived)
    - Query interface                       -> read access to the properties (erdt:queryInterfaces)
    - Update interface over attributes      -> write access to those properties
    - Update interface over other values    -> Action
    - Relationship / analytical interface   -> Action
    - Incoming event                        -> Event
    - Outgoing event                        -> Action, with its condition in erdt:condition
    - Relationship                          -> Link between Thing Models

    Returns:
        A dictionary mapping entity names to their Thing Models.
    """
    thing_models = {}
    for entity in erdt_model.entities:
        interfaces = [i for i in erdt_model.interfaces if i.entity.name == entity.name]
        attribute_names = {a.name for a in entity.attributes}
        thing_model: Dict[str, Any] = {
            "@context": [WOT_TD_CONTEXT, ERDT_CONTEXT],
            "@type": "tm:ThingModel",
            "title": entity.name,
            "description": entity.description or f"Digital Twin of {entity.name}",
            "version": {"model": "1.0.0"},
            "properties": {},
            "actions": {},
            "events": {},
            "links": [],
        }
        if erdt_model.goal:
            thing_model["erdt:modelGoal"] = erdt_model.goal

        for attribute in entity.attributes:
            _add(thing_model["properties"], attribute.name,
                 _create_property_from_attribute(attribute, interfaces), entity)

        queries = [i for i in interfaces if i.interface_type == InterfaceType.QUERY]
        if queries:
            thing_model["erdt:queryInterfaces"] = [i.name for i in queries]
        for interface in interfaces:
            if interface.interface_type == InterfaceType.QUERY:
                continue
            if interface.interface_type == InterfaceType.UPDATE and attribute_names & set(interface.parameters):
                continue  # realised as write access to the properties
            _add(thing_model["actions"], interface.name, _create_action_from_interface(interface), entity)

        for event in erdt_model.incoming_events:
            if event.target_interface.entity.name == entity.name:
                _add(thing_model["events"], event.name, _create_event_from_incoming_event(event), entity)
        for event in erdt_model.outgoing_events:
            if event.source_interface.entity.name == entity.name:
                _add(thing_model["actions"], event.name, _create_action_from_outgoing_event(event), entity)

        for relationship in erdt_model.relationships:
            if entity in relationship.entities:
                for other in relationship.entities:
                    if other.name != entity.name:
                        thing_model["links"].append({
                            "rel": f"erdt:{relationship.name}",
                            "href": f"./{other.name}.tm.jsonld",
                            "type": "application/tm+json",
                        })
        thing_models[entity.name] = thing_model
    return thing_models

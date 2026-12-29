import glob
import json
import keyword
import os
import re

from pydantic import BaseModel, Field, model_validator
import yaml
from jinja2 import Environment, PackageLoader, select_autoescape


class Parameter(BaseModel):
    name: str
    type: str


class View(BaseModel):
    entity: str
    permissions: list[str]
    parameters: list[Parameter] = Field(default_factory=list)
    query: str

    def get_parameters(self):
        return ", ".join([f"{p.name}: {p.type}" for p in self.parameters])

    def get_parameter_names(self):
        return ", ".join([p.name for p in self.parameters])

    def get_query(self):
        return self.query.replace(self.entity, "entity")

    def get_interface_calls(self):
        return ", ".join(sorted(set(re.findall(r"\bentity\.\w+\(\)", self.get_query()))))

    def get_permitted_interfaces(self) -> list[str]:
        """Return the interfaces of the entity that the permissions of the view grant."""
        prefix = f"{self.entity}::"
        return [
            permission[len(prefix):].lower().replace(" ", "_")
            for permission in dict.fromkeys(self.permissions)
            if permission.startswith(prefix)
        ]

    def get_returned_values(self) -> dict[str, str]:
        """Return the values in the response: only those of the permitted query interfaces."""
        return {
            interface[4:]: f"entity.{interface}()"
            for interface in self.get_permitted_interfaces()
            if interface.startswith("get_") and not interface.endswith("_history")
        }

    def uses_history(self) -> bool:
        return bool(re.search(r"\bentity\.\w+_history\(", self.get_query()))

    @model_validator(mode="after")
    def check_permissions(self):
        used = set(re.findall(r"\bentity\.(\w+)\(", self.get_query()))
        missing = sorted(used - set(self.get_permitted_interfaces()))
        if missing:
            raise ValueError(f"the query uses interfaces without declaring their permission: {', '.join(missing)}")
        return self


def get_value_set(schema: dict) -> str | None:
    """Return the value set of a property of a Thing Model, if it is a provided one."""
    if {"latitude", "longitude"} <= set(schema.get("properties", {})):
        return "Coordinate"
    if schema.get("type") == "array" and get_value_set(schema.get("items", {})) == "Coordinate":
        return "Polygon"
    return {
        "string": "String",
        "number": "Number",
        "integer": "Number",
        "boolean": "Boolean",
    }.get(schema.get("type"))


def read_attributes(directory: str) -> dict[str, dict[str, str | None]]:
    """Return the attributes of each entity, taken from its generated Thing Model."""
    attributes = {}
    for path in glob.glob(f"{directory}/*.tm.jsonld"):
        with open(path) as f:
            thing_model = json.load(f)
        attributes[thing_model["title"]] = {
            name: get_value_set(schema)
            for name, schema in thing_model.get("properties", {}).items()
            if name.isidentifier() and not keyword.iskeyword(name)
        }
    return attributes


def read_historical_attributes(directory: str) -> dict[str, list[str]]:
    """Return the attributes that the ERDT model marks as historical, for each entity."""
    historical = {}
    for path in glob.glob(f"{directory}/*.tm.jsonld"):
        with open(path) as f:
            thing_model = json.load(f)
        historical[thing_model["title"]] = [
            name
            for name, schema in thing_model.get("properties", {}).items()
            if schema.get("erdt:attributeType") == "historical"
        ]
    return historical


def write_skeleton(path: str, content: str) -> None:
    """Write a module that is completed by hand, unless it already exists."""
    if os.path.exists(path):
        print(f"{path} already exists and is kept: it may contain manual code")
        return
    with open(path, "w") as f:
        f.write(content)


if __name__ == "__main__":
    with open("views.yaml") as f:
        raw_views = yaml.safe_load(f)

    views: dict[str, View] = {}
    for view_name, view_data in raw_views.items():
        views[view_name] = View(**view_data)

    entities = sorted({view.entity for view in views.values()})
    attributes = read_attributes("models")
    for entity in entities:
        if entity not in attributes:
            print(f"models/{entity}.tm.jsonld not found: complete its attributes by hand")

    interfaces: dict[str, list[str]] = {}
    for entity in entities:
        interfaces[entity] = []
        for view in views.values():
            if view.entity == entity:
                for permission in view.permissions:
                    if permission.startswith(f"{entity}::"):
                        interface = permission.split("::")[1]
                        if interface not in interfaces[entity]:
                            interfaces[entity].append(interface)

    os.makedirs("output", exist_ok=True)

    value_sets = set()
    for view in views.values():
        for parameter in view.parameters:
            if parameter.type not in [
                "str",
                "int",
                "float",
                "bool",
                "String",
                "Coordinate",
                "Polygon",
            ]:
                value_sets.add(parameter.type)

    env = Environment(loader=PackageLoader("main"), autoescape=select_autoescape(), trim_blocks=True, lstrip_blocks=True)

    with_history = any(view.uses_history() for view in views.values())

    model = env.get_template("model.j2")
    model_result = model.render(
        views=views,
        entities=entities,
        attributes=attributes,
        historical=read_historical_attributes("models"),
        interfaces=interfaces,
        value_sets=value_sets,
        with_history=with_history,
    )

    client = env.get_template("client.j2")
    client_result = client.render(with_history=with_history)

    application = env.get_template("application.j2")
    application_result = application.render(
        views=views, entities=entities, value_sets=value_sets,
        with_history=with_history,
    )

    security = env.get_template("security.j2")
    security_result = security.render()

    api = env.get_template("api.j2")
    api_result = api.render(views=views, entities=entities, value_sets=value_sets)

    write_skeleton("output/model.py", model_result)

    with open("output/client.py", "w") as f:
        f.write(client_result)

    with open("output/application.py", "w") as f:
        f.write(application_result)

    write_skeleton("output/security.py", security_result)

    with open("output/api.py", "w") as f:
        f.write(api_result)

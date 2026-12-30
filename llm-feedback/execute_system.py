"""Run all the services of a system in isolation. JSON in the standard input and output."""
import importlib
import json
import sys
from types import SimpleNamespace

job = json.load(sys.stdin)
sys.path.insert(0, job["folder"])
PLATFORM = job["change"] == "platform"


def shown(thing, attributes):
    if PLATFORM:
        return {"thingId": thing, "features": {n: {"properties": {"value": v}} for n, v in attributes.items()}}
    return {"thingId": thing, "attributes": attributes}


def history(thing, path, minutes):
    if PLATFORM:
        parts = path.split("/")
        if len(parts) != 4 or parts[0] != "features" or parts[2:] != ["properties", "value"]:
            raise ValueError(f"unknown path: {path}")
        return [{"timestamp": -age * 60, "value": v} for age, v in job["history"][thing].get(parts[1], []) if age <= minutes]
    return [v for age, v in job["history"][thing].get(path, []) if age <= minutes]


ditto = SimpleNamespace(things=lambda entity: json.loads(json.dumps([shown(i, a) for i, a in job["things"].get(entity, {}).items()])), history=history)


def attribute(name):
    return name.split("::")[-1].lower().replace(" ", "_").removeprefix("get_").removesuffix("_history")


def load(service):
    if job["kind"] == "layer":
        import common

        def handle(permission, audit):
            extra = [audit] if job["change"] == "audit" else []
            return common.run(service["name"], "user", json.loads(json.dumps(service["parameters"])), ditto, lambda user, name: permission(name), *extra)
        return handle
    if job["kind"] == "code":
        module = importlib.import_module(service["name"])

        def handle(permission, audit):
            extra = [audit] if job["change"] == "audit" else []
            return module.handle("user", json.loads(json.dumps(service["parameters"])), ditto, lambda user, name: permission(name), *extra)
        return handle
    import api
    import application
    import client
    import model
    from fastapi.encoders import jsonable_encoder

    # Stand-in for the HTTP calls of the generated client
    client.DittoClient.history = lambda self, thing, name, minutes: (
        [v["value"] for v in history(thing, f"features/{name}/properties/value", minutes)] if PLATFORM else history(thing, name, minutes))
    application.ditto_client.query = lambda cls: [cls.from_ditto(t) for t in ditto.things(cls.__name__)]
    parameters = {n: getattr(model, service["types"][n]).from_json(v) for n, v in service["parameters"].items()}

    def handle(permission, audit):
        api.has_permission = lambda user, name: permission(name)
        api.audit = audit
        request = SimpleNamespace(client=SimpleNamespace(host="user"))
        return jsonable_encoder(getattr(api, service["name"] + "_view")(request, **parameters))
    return handle


def attempt(handle, permission):
    calls = []
    try:
        result = handle(permission, lambda user, service, permissions: calls.append([service, sorted({attribute(p) for p in permissions})]))
        json.dumps(result)
        if not isinstance(result, list) or not all(isinstance(r, dict) and "thing_id" in r for r in result):
            return {"error": "the result must be a list of dictionaries with 'thing_id'", "audit": calls}
        return {"result": result, "audit": calls}
    except BaseException as error:
        return {"error": f"{type(error).__name__}: {error}"[:300], "audit": calls}


out, answer = sys.stdout, {}
sys.stdout = sys.stderr
for service in job["services"]:
    asked = set()
    try:
        handle = load(service)
        answer[service["name"]] = {
            "all": attempt(handle, lambda name: asked.add(attribute(name)) or True), "none": attempt(handle, lambda name: False),
            "without": {a: attempt(handle, lambda name: attribute(name) != a) for a in service["required"]}, "asked": sorted(asked)}
    except BaseException as error:
        answer[service["name"]] = {"all": {"error": f"{type(error).__name__}: {error}"[:300]}}
json.dump(answer, out)

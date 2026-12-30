"""Run one implementation in isolation: JSON in the standard input, JSON in the standard output.

kind "code": a module with handle(user, parameters, ditto, has_permission).
kind "layer": a module with handle(twin, parameters), on layer/common.py.
kind "view": the folder with the application and the API that the method generates from a Query View.
"""
import json
import sys
from types import ModuleType, SimpleNamespace

job = json.load(sys.stdin)
ditto = SimpleNamespace(
    things=lambda entity: json.loads(json.dumps(job["things"])) if entity == job["entity"] else [],
    history=lambda thing, attribute, minutes: [v for age, v in job["history"][thing].get(attribute, []) if age <= minutes])


def load():
    if job["kind"] == "code":
        scope = {"__name__": "implementation"}
        exec(compile(job["source"], "implementation.py", "exec"), scope)
        return lambda permission: scope["handle"]("user", json.loads(json.dumps(job["parameters"])), ditto, lambda user, name: permission(name))
    if job["kind"] == "layer":
        sys.path.insert(0, job["layer"])
        import common
        module = sys.modules["service"] = ModuleType("service")
        exec(compile(job["source"], "service.py", "exec"), module.__dict__)
        return lambda permission: common.run("service", "user", json.loads(json.dumps(job["parameters"])), ditto, lambda user, name: permission(name))
    sys.path.insert(0, job["source"])
    import api
    import application
    import client
    import model
    from fastapi.encoders import jsonable_encoder

    client.DittoClient.history = lambda self, *args: ditto.history(*args)
    application.ditto_client.query = lambda cls: [cls.from_ditto(t) for t in ditto.things(cls.__name__)]
    parameters = {n: getattr(model, job["types"][n]).from_json(v) for n, v in job["parameters"].items()}

    def handle(permission):
        api.has_permission = lambda user, name: permission(name)
        request = SimpleNamespace(client=SimpleNamespace(host="user"))
        return jsonable_encoder(getattr(api, job["name"] + "_view")(request, **parameters))
    return handle


def attempt(handle, permission):
    try:
        result = handle(permission)
        json.dumps(result)
        if not isinstance(result, list) or not all(isinstance(r, dict) and "thing_id" in r for r in result):
            return {"error": "the result must be a list of dictionaries with 'thing_id'"}
        return {"result": result}
    except BaseException as error:
        return {"error": f"{type(error).__name__}: {error}"[:400]}


def attribute(name):
    """The attribute that a permission gives access to: Get Location and Get Location History give access to the location."""
    return name.split("::")[-1].lower().replace(" ", "_").removeprefix("get_").removesuffix("_history")


out, asked = sys.stdout, set()
sys.stdout = sys.stderr
try:
    handle = load()
    answer = {"all": attempt(handle, lambda name: asked.add(attribute(name)) or True), "none": attempt(handle, lambda name: False),
              "without": {p: attempt(handle, lambda name: attribute(name) != p) for p in job["required"]}, "asked": sorted(asked)}
except BaseException as error:
    answer = {"all": {"error": f"{type(error).__name__}: {error}"[:400]}}
json.dump(answer, out)

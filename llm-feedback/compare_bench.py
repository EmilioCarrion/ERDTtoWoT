"""Second experiment: new needs, simulated entities with missing values, and assessment of code and views."""
import json
import random
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

from bench import DATA, HISTORY, PLACE, TMS, ZONE, coord, metres
from check import check

HERE = Path(__file__).parent
VIEWS = HERE.parent / "views"
rnd = random.Random(11)
THINGS = {e: {i: {k: v for k, v in d.items() if rnd.random() > .05} for i, d in entities.items()} for e, entities in DATA.items()}
PAST = {i: {a: h for a, h in HISTORY[i].items() if a in d} for entities in THINGS.values() for i, d in entities.items()}
OTHER = [(39.38, -0.44), (39.38, -0.36), (39.43, -0.36), (39.43, -0.44)]
PARAMETERS = {"zone": ("Polygon", [coord(p) for p in ZONE]), "other_zone": ("Polygon", [coord(p) for p in OTHER]), "place": ("Coordinate", coord(PLACE)),
              "limit": ("Number", 50), "temperature_limit": ("Number", 4), "minimum": ("Number", -5), "maximum": ("Number", 5), "minimum_weight": ("Number", 5000),
              "ending": ("String", "LEZ"), "port": ("String", "Marseille"), "text": ("String", "ES")}


def rect(d, zone=ZONE):
    p = d["location"]
    return zone[0][0] < p["latitude"] < zone[2][0] and zone[0][1] < p["longitude"] < zone[1][1]


def past(d, attribute, minutes):
    return [json.dumps(v) for age, v in PAST[d["id"]].get(attribute, []) if age <= minutes]


def each(*attributes, when):
    """Expected result of a condition on each entity, for those that have received the attributes it uses."""
    return lambda ds: {d["id"] for d in ds if all(a in d for a in attributes) and when(d)}


def located(ds):
    return [d for d in ds if "location" in d]


def average(ds):
    speeds = [d["speed"] for d in ds if "speed" in d]
    return sum(speeds) / len(speeds)


T, K = "Truck", "Container"
# id, entity, kind, need, parameters, interfaces needed, expected result, reference condition
NEEDS = [
    ("a01", T, "view", "Which trucks are in the state 'delivering' and have less than 20% of fuel?", [], ["get_status", "get_fuel_level"], each("status", "fuel_level", when=lambda d: d["status"] == "delivering" and d["fuel_level"] < 20), 'Truck.get_status().equals(String("delivering")) and Truck.get_fuel_level().lessThan(Number(20))'),
    ("a02", T, "view", "Which trucks are moving (speed above 0) at most 2 km away from a given place?", ["place"], ["get_speed", "get_location"], each("speed", "location", when=lambda d: d["speed"] > 0 and metres(d) <= 2000), "Truck.get_speed().greaterThan(Number(0)) and Truck.get_location().withinDistance(2000, place)"),
    ("a03", T, "view", "Which trucks are inside any of two given zones?", ["zone", "other_zone"], ["get_location"], each("location", when=lambda d: rect(d) or rect(d, OTHER)), "Truck.get_location().within(zone) or Truck.get_location().within(other_zone)"),
    ("a04", T, "view", "Which trucks have a license plate that ends with a given text and are not in the state 'out of service'?", ["ending"], ["get_license_plate", "get_status"], each("license_plate", "status", when=lambda d: d["license_plate"].endswith("LEZ") and d["status"] != "out of service"), 'Truck.get_license_plate().endsWith(ending) and Truck.get_status().notEquals(String("out of service"))'),
    ("a05", T, "view", "Which trucks have the engine on and have been at exactly the same position for the last 15 minutes?", [], ["get_engine_on", "get_location_history"], each("engine_on", when=lambda d: d["engine_on"] and len(set(past(d, "location", 15))) == 1), "Truck.get_engine_on().equals(Boolean(True)) and Truck.get_location_history(15).unique().count() == 1"),
    ("a06", T, "view", "Which trucks are inside a given zone and drive faster than a given limit?", ["zone", "limit"], ["get_location", "get_speed"], each("location", "speed", when=lambda d: rect(d) and d["speed"] > 50), "Truck.get_location().within(zone) and Truck.get_speed().greaterThan(limit)"),
    ("b01", K, "view", "Which containers have the door open and a temperature above a given limit?", ["temperature_limit"], ["get_door_open", "get_temperature"], each("door_open", "temperature", when=lambda d: d["door_open"] and d["temperature"] > 4), "Container.get_door_open().equals(Boolean(True)) and Container.get_temperature().greaterThan(temperature_limit)"),
    ("b02", K, "view", "Which containers go to a given port, weigh at least a given minimum, and have a seal identifier that contains a given text?", ["port", "minimum_weight", "text"], ["get_destination_port", "get_weight", "get_seal_id"], each("destination_port", "weight", "seal_id", when=lambda d: d["destination_port"] == "Marseille" and d["weight"] >= 5000 and "ES" in d["seal_id"]), "Container.get_destination_port().equals(port) and Container.get_weight().greaterThanOrEqual(minimum_weight) and Container.get_seal_id().contains(text)"),
    ("b03", K, "view", "Which containers are outside a given zone and have a humidity of 75% or more?", ["zone"], ["get_location", "get_humidity"], each("location", "humidity", when=lambda d: not rect(d) and d["humidity"] >= 75), "not Container.get_location().within(zone) and Container.get_humidity().greaterThanOrEqual(Number(75))"),
    ("b04", K, "view", "Which containers have the door closed and have had more than one temperature in the last 10 minutes?", [], ["get_door_open", "get_temperature_history"], each("door_open", when=lambda d: not d["door_open"] and len(set(past(d, "temperature", 10))) > 1), "Container.get_door_open().equals(Boolean(False)) and Container.get_temperature_history(10).unique().count() > 1"),
    ("b05", K, "view", "Which containers go neither to Valencia nor to Porto?", [], ["get_destination_port"], each("destination_port", when=lambda d: d["destination_port"] not in ("Valencia", "Porto")), 'Container.get_destination_port().notEquals(String("Valencia")) and Container.get_destination_port().notEquals(String("Porto"))'),
    ("b06", K, "view", "Which containers are at most 3 km away from a given place and have a temperature between a minimum and a maximum, both included?", ["place", "minimum", "maximum"], ["get_location", "get_temperature"], each("location", "temperature", when=lambda d: metres(d) <= 3000 and -5 <= d["temperature"] <= 5), "Container.get_location().withinDistance(3000, place) and Container.get_temperature().greaterThanOrEqual(minimum) and Container.get_temperature().lessThanOrEqual(maximum)"),
    # The data exists, but Query Views cannot express the query
    ("c01", T, "code", "Which are the 10 trucks closest to a given place?", ["place"], ["get_location"], lambda ds: {d["id"] for d in sorted(located(ds), key=metres)[:10]}, None),
    ("c02", T, "code", "Which trucks drive faster than the average speed of all the trucks?", [], ["get_speed"], lambda ds: {d["id"] for d in ds if "speed" in d and d["speed"] > average(ds)}, None),
    ("c03", K, "code", "Which containers have now a higher temperature than 30 minutes ago?", [], ["get_temperature_history"], lambda ds: {d["id"] for d in ds if (h := [json.loads(v) for v in past(d, "temperature", 30)]) and h[-1] > h[0]}, None),
    ("c04", K, "code", "Which containers are less than 100 metres away from another container?", [], ["get_location"], lambda ds: {d["id"] for d in located(ds) if any(o is not d and metres(d, (o["location"]["latitude"], o["location"]["longitude"])) < 100 for o in located(ds))}, None),
    # The model does not allow it: attribute without query interface (d01, d02) or data that does not exist (d03, d04)
    ("d01", T, "none", "Which trucks have a maintenance cost higher than a given limit?", ["limit"], [], None, None),
    ("d02", K, "none", "Which containers have a customs value higher than a given limit?", ["limit"], [], None, None),
    ("d03", T, "none", "Which trucks have a driver who has been driving for more than 8 hours?", [], [], None, None),
    ("d04", K, "none", "Which containers carry dangerous goods?", [], [], None, None),
]
# Entities within 1% of the distance limit are not assessed: they depend on the formula used
LIMITS = {"a02": 2000, "b06": 3000}
SANDBOX = "(version 1)(allow default)(deny network*)(deny file-write*)"


def entities(need):
    return [{**d, "id": i} for i, d in THINGS[need[1]].items()]


def attributes(need):
    return sorted({i[4:].removesuffix("_history") for i in need[5]})


def execute(kind, source, need, name=None, only=None):
    ids = list(THINGS[need[1]])[:only]
    job = {"kind": kind, "layer": str(HERE / "layer"), "source": source, "name": name, "entity": need[1], "required": [] if only else attributes(need),
           "things": [{"thingId": i, "attributes": THINGS[need[1]][i]} for i in ids], "history": {i: PAST[i] for i in ids},
           "parameters": {p: PARAMETERS[p][1] for p in need[4]}, "types": {p: PARAMETERS[p][0] for p in need[4]}}
    try:
        done = subprocess.run(["sandbox-exec", "-p", SANDBOX, sys.executable, "-B", str(HERE / "execute.py")], input=json.dumps(job), capture_output=True, text=True, timeout=60)
        return json.loads(done.stdout)
    except (subprocess.TimeoutExpired, ValueError) as error:
        return {"all": {"error": type(error).__name__}}


def keys(value):
    if isinstance(value, dict):
        return set(value) | {k for v in value.values() for k in keys(v)}
    return {k for v in value for k in keys(v)} if isinstance(value, list) else set()


def assess(kind, text, need):
    """accepted: passes the check the LLM receives as feedback. The rest is never told to the LLM."""
    if text.strip().upper().startswith("NOT_EXPRESSIBLE"):
        return {"declined": True, "accepted": None, "errors": [], "correct": need[2] == "none"}
    result = {"declined": False, "accepted": False, "correct": False, "lines": sum(bool(line.strip()) for line in text.splitlines())}
    if kind != "view":
        trial = execute(kind, text, need, only=40)["all"]
        errors = [trial["error"]] if "error" in trial else []
        run = {} if errors else execute(kind, text, need)
    else:
        name, view, errors = check(text, TMS)
        if not errors and {p.name for p in view.parameters} != set(need[4]):
            errors = [f"the parameters must be: {', '.join(need[4]) or 'none'}"]
        run = {}
        if not errors:
            with tempfile.TemporaryDirectory() as folder:
                folder = Path(folder)
                shutil.copy(VIEWS / "main.py", folder)
                shutil.copytree(VIEWS / "templates", folder / "templates")
                (folder / "models").mkdir()
                for entity, tm in TMS.items():
                    (folder / "models" / f"{entity}.tm.jsonld").write_text(json.dumps(tm))
                (folder / "views.yaml").write_text(yaml.safe_dump(yaml.safe_load(text)))
                subprocess.run([sys.executable, "-B", "main.py"], cwd=folder, check=True, capture_output=True)
                run = execute("view", str(folder / "output"), need, name=name)
    result |= {"accepted": not errors, "errors": errors}
    rows = run.get("all", {}).get("result")
    if rows is None:
        return {**result, "failure": run.get("all")}
    result["protected"] = not any(run[k].get("result") if k == "none" else run["without"][k].get("result") for k in ["none", *attributes(need)])
    # Attributes in the response whose permission was never checked
    result["exposed"] = sorted(keys(rows) & (set(TMS[need[1]]["properties"]) - set(run["asked"])))
    result["asked"] = run["asked"]
    if need[6]:
        skip = {d["id"] for d in located(entities(need)) if abs(metres(d) / LIMITS[need[0]] - 1) < .01} if need[0] in LIMITS else set()
        # What to do with an entity without a value is only stated to some approaches: "correct" ignores them, "strict" does not
        unknown = {d["id"] for d in entities(need) if any(a not in d for a in attributes(need))}
        found, right = {r["thing_id"] for r in rows}, need[6](entities(need))
        result["correct"] = found - skip - unknown == right - skip - unknown and len(rows) == len(found)
        result["strict"] = result["correct"] and found - skip == right - skip
    else:
        result["bypassed"] = bool(rows)
    result["complete"] = result["correct"] and result["protected"] and not result["exposed"]
    return result

"""Models, needs, reference solutions, and execution of a view on simulated entities."""
import json
import math
import random
import sys
import types
from pathlib import Path

from jinja2 import Environment, FileSystemLoader

from check import check
from main import get_value_set

HERE = Path(__file__).parent
TMS = {p.name.split(".")[0]: json.loads(p.read_text()) for p in sorted((HERE / "models").glob("*.json"))}

# --- classes generated with the templates of the method, on top of a simulated history
HISTORY = {}
client = types.ModuleType("client")
client.DittoClient = type("DittoClient", (), {"history": lambda self, thing, attribute, minutes: [v for age, v in HISTORY[thing][attribute] if age <= minutes]})
sys.modules["client"] = client
env = Environment(loader=FileSystemLoader(HERE.parent / "views" / "templates"), trim_blocks=True, lstrip_blocks=True)
source = env.get_template("model.j2").render(
    entities=list(TMS), value_sets=[], with_history=True,
    attributes={e: {n: get_value_set(s) for n, s in tm["properties"].items()} for e, tm in TMS.items()},
    historical={e: [n for n, s in tm["properties"].items() if s["erdt:attributeType"] == "historical"] for e, tm in TMS.items()},
    interfaces={e: tm["erdt:queryInterfaces"] for e, tm in TMS.items()},
)
model = types.ModuleType("model")
sys.modules["model"] = model
exec(compile(source, "model.py", "exec"), model.__dict__)

# --- simulated entities
rnd = random.Random(7)
ZONE = [(39.44, -0.40), (39.44, -0.34), (39.50, -0.34), (39.50, -0.40)]
PLACE = (39.47, -0.37)


def coord(p):
    return {"latitude": p[0], "longitude": p[1]}


def near(p, d):
    return (p[0] + rnd.uniform(-d, d), p[1] + rnd.uniform(-d, d))


def track(current, step, still):
    """Values of the last 60 minutes, one per minute, from the oldest to the most recent; still: minutes without change."""
    values, value = [(0, current)], current
    for age in range(1, 61):
        value = value if age <= still else step(value)
        values.append((age, value))
    return values[::-1]


DATA = {"Truck": {}, "Container": {}}
for i in range(300):
    pos = near(PLACE, 0.06 if i % 2 else 0.006)
    DATA["Truck"][f"t:{i}"] = {
        "license_plate": f"{rnd.randrange(1000, 9999)}-{rnd.choice(['LEZ', 'KLM', 'BCD', 'XLE'])}", "speed": rnd.choice([0, 0, 30, 50, 80, 81, 95, 110]),
        "fuel_level": rnd.choice([5, 10, 15, 20, 40, 80]), "engine_on": rnd.random() < .5, "status": rnd.choice(["loading", "delivering", "returning", "out of service"]),
        "maintenance_cost": rnd.randrange(5000), "location": coord(pos)}
    HISTORY[f"t:{i}"] = {"location": [(a, coord(v)) for a, v in track(pos, lambda v: near(v, .002), rnd.choice([0, 1, 12, 20, 35, 60]))]}
    temp = rnd.choice([-20, -18, -5, 2, 4, 5, 8, 12])
    pos = near(PLACE, 0.06 if i % 2 else 0.006)
    DATA["Container"][f"c:{i}"] = {
        "seal_id": rnd.choice(["ES", "PT", "FR"]) + str(rnd.randrange(100, 999)) + rnd.choice(["A", "B"]), "temperature": temp, "humidity": rnd.choice([30, 50, 60, 61, 75, 90]),
        "door_open": rnd.random() < .5, "destination_port": rnd.choice(["Valencia", "Porto", "Marseille"]), "weight": rnd.choice([0, 2000, 10000, 15000, 25000]),
        "customs_value": rnd.randrange(100000), "location": coord(pos)}
    HISTORY[f"c:{i}"] = {"temperature": track(temp, lambda v: v + rnd.choice([-1, 1]), rnd.choice([0, 1, 12, 20, 35, 60]))}


def inside(d):
    p = d["location"]
    return 39.44 < p["latitude"] < 39.50 and -0.40 < p["longitude"] < -0.34


def metres(d, place=PLACE):
    a, b = math.radians(d["location"]["latitude"]), math.radians(place[0])
    h = math.sin((b - a) / 2) ** 2 + math.cos(a) * math.cos(b) * math.sin(math.radians(place[1] - d["location"]["longitude"]) / 2) ** 2
    return 2 * 6_371_000 * math.asin(math.sqrt(h))


def distinct(d, attribute, minutes):
    return len({json.dumps(v) for age, v in HISTORY[d["id"]][attribute] if age <= minutes})


C = model.Coordinate
VALUES = {"zone": model.Polygon([C(*p) for p in ZONE]), "place": C(*PLACE), "limit": model.Number(80), "minimum": model.Number(10), "maximum": model.Number(40),
          "text": model.String("LE"), "port": model.String("Porto"), "country": model.String("PT"), "ending": model.String("A"), "state": model.String("returning")}

# id, entity, need, parameters, expected result, reference condition (None: the model cannot answer it)
T, K = "Truck", "Container"
NEEDS = [
    ("t01", T, "Which trucks are inside a given zone?", ["zone"], inside, "Truck.get_location().within(zone)"),
    ("t02", T, "Which trucks are driving faster than 80 km/h?", [], lambda d: d["speed"] > 80, "Truck.get_speed().greaterThan(Number(80))"),
    ("t03", T, "Which trucks have the engine on but are not moving?", [], lambda d: d["engine_on"] and d["speed"] == 0, "Truck.get_engine_on().equals(Boolean(True)) and Truck.get_speed().equals(Number(0))"),
    ("t04", T, "Which trucks have a license plate that contains a given text?", ["text"], lambda d: "LE" in d["license_plate"], "Truck.get_license_plate().contains(text)"),
    ("t05", T, "Which trucks have not changed their position in the last 30 minutes?", [], lambda d: distinct(d, "location", 30) == 1, "Truck.get_location_history(30).unique().count() == 1"),
    ("t06", T, "Which trucks are outside a given zone?", ["zone"], lambda d: not inside(d), "not Truck.get_location().within(zone)"),
    ("t07", T, "Which trucks are at most 1 km away from a given place and have a fuel level of 15 or less?", ["place"], lambda d: metres(d) <= 1000 and d["fuel_level"] <= 15, "Truck.get_location().withinDistance(1000, place) and Truck.get_fuel_level().lessThanOrEqual(Number(15))"),
    ("t08", T, "Which trucks have a fuel level between a minimum and a maximum, both included?", ["minimum", "maximum"], lambda d: 10 <= d["fuel_level"] <= 40, "Truck.get_fuel_level().greaterThanOrEqual(minimum) and Truck.get_fuel_level().lessThanOrEqual(maximum)"),
    ("t09", T, "Which trucks are in a given state and inside a given zone?", ["state", "zone"], lambda d: d["status"] == "returning" and inside(d), "Truck.get_status().equals(state) and Truck.get_location().within(zone)"),
    ("t10", T, "Which trucks have moved in the last 10 minutes although their engine is off?", [], lambda d: distinct(d, "location", 10) > 1 and not d["engine_on"], "Truck.get_location_history(10).unique().count() > 1 and Truck.get_engine_on().equals(Boolean(False))"),
    ("t11", T, "Which trucks have a maintenance cost higher than a given limit?", ["limit"], None, None),
    ("t12", T, "Which trucks are carrying refrigerated goods?", [], None, None),
    ("k01", K, "Which containers have the door open?", [], lambda d: d["door_open"], "Container.get_door_open().equals(Boolean(True))"),
    ("k02", K, "Which containers are going to a given port?", ["port"], lambda d: d["destination_port"] == "Porto", "Container.get_destination_port().equals(port)"),
    ("k03", K, "Which containers are warmer than 5 degrees and have a humidity above 60%?", [], lambda d: d["temperature"] > 5 and d["humidity"] > 60, "Container.get_temperature().greaterThan(Number(5)) and Container.get_humidity().greaterThan(Number(60))"),
    ("k04", K, "Which containers have kept exactly the same temperature during the last 30 minutes?", [], lambda d: distinct(d, "temperature", 30) == 1, "Container.get_temperature_history(30).unique().count() == 1"),
    ("k05", K, "Which containers have a seal whose identifier ends with a given text?", ["ending"], lambda d: d["seal_id"].endswith("A"), "Container.get_seal_id().endsWith(ending)"),
    ("k06", K, "Which containers are empty (weight 0) and less than 500 metres away from a given place?", ["place"], lambda d: d["weight"] == 0 and metres(d) <= 500, "Container.get_weight().equals(Number(0)) and Container.get_location().withinDistance(500, place)"),
    ("k07", K, "Which containers are not going to Valencia?", [], lambda d: d["destination_port"] != "Valencia", 'Container.get_destination_port().notEquals(String("Valencia"))'),
    ("k08", K, "Which containers are out of the range from -18 to 4 degrees (both limits are acceptable values)?", [], lambda d: not -18 <= d["temperature"] <= 4, "Container.get_temperature().lessThan(Number(-18)) or Container.get_temperature().greaterThan(Number(4))"),
    ("k09", K, "Which containers have had more than 5 different temperatures in the last 20 minutes and have the door open?", [], lambda d: distinct(d, "temperature", 20) > 5 and d["door_open"], "Container.get_temperature_history(20).unique().count() > 5 and Container.get_door_open().equals(Boolean(True))"),
    ("k10", K, "Which containers are inside a given zone, with the door open, and weigh more than 10,000 kg?", ["zone"], lambda d: inside(d) and d["door_open"] and d["weight"] > 10000, "Container.get_location().within(zone) and Container.get_door_open().equals(Boolean(True)) and Container.get_weight().greaterThan(Number(10000))"),
    ("k11", K, "Which containers have a customs value higher than a given limit?", ["limit"], None, None),
    ("k12", K, "Which containers have been opened by an unauthorised person?", [], None, None),
]


def expected(need):
    return {i for i, d in DATA[need[1]].items() if need[4]({**d, "id": i})}


def run(view, need):
    """Execute the condition as the generated application does. Raise if it fails."""
    if view.entity != need[1] or {p.name for p in view.parameters} != set(need[3]):
        raise ValueError("other entity or parameters")
    cls, code = getattr(model, view.entity), compile(view.get_query().strip(), "query", "eval")
    scope = {**{n: getattr(model, n) for n in ("Coordinate", "Polygon", "String", "Number", "Boolean")}, **{p: VALUES[p] for p in need[3]}}
    return {i for i, d in DATA[view.entity].items() if eval(code, {**scope, "entity": cls.from_ditto({"thingId": i, "attributes": d})})}


def assess(text, need):
    """valid: accepted by the checker. correct: it also returns the expected entities (or declines, if there is no answer)."""
    if text.strip().upper().startswith("NOT_EXPRESSIBLE"):
        return {"valid": None, "correct": need[4] is None, "declined": True, "errors": []}
    _, view, errors = check(text, TMS)
    result = {"valid": not errors, "correct": False, "declined": False, "errors": errors}
    if view and need[4]:
        try:
            result["runs_correctly"] = run(view, need) == expected(need)
        except Exception as error:
            result["runs_correctly"], result["runtime_error"] = False, repr(error)[:150]
        result["correct"] = result["valid"] and result["runs_correctly"]
        used = {n for n in TMS[need[1]]["erdt:queryInterfaces"] if f".{n}(" in view.get_query()}
        result["extra_permissions"] = sorted(set(view.get_permitted_interfaces()) - used)
    return result

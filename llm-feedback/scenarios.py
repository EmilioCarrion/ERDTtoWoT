"""Scenarios, reference models, simulated data, needs, and declared logic with its reference functions."""
import random

COORDINATE = "Coordinate"


def entity(attributes, query=(), history=(), update=(), incoming=(), outgoing=(), relate=()):
    """update: groups of attributes. incoming/outgoing: (name, position in update or name of the relationship[, condition])."""
    interfaces = {f"get_{a}": {"type": "query"} for a in query} | {f"get_{a}_history": {"type": "query"} for a in history}
    interfaces |= {"set_" + "_".join(g): {"type": "update", "parameters": list(g)} for g in update}
    interfaces |= {f"assign_{r}": {"type": "relationship", "relationship": r, "parameters": []} for r in relate}

    def via(key):
        return f"assign_{key}" if isinstance(key, str) else "set_" + "_".join(update[key])
    result = {}
    for a, spec in attributes.items():
        kind, _, computation = spec.partition("|")
        kind, _, form = kind.partition(" ")
        result[a] = {"type": kind, "kind": form or "regular"} | ({"computation": computation} if computation else {})
    return {"attributes": result, "interfaces": interfaces, "incoming_events": {n: {"interface": via(k)} for n, k in incoming},
            "outgoing_events": {n: {"interface": via(k), "condition": c} for n, k, c in outgoing}}


def link(a, b):
    return {"entities": {a[0]: a[1], b[0]: b[1]}}


PARTICIPANTS = {
    "text": """We need to create a DT that supports the management of trucks and drivers. It must represent a Truck (with License Plate, Brand, Status, and Location) that handles 'GPS Telemetry' events, 'Report Status' requests, and updates to Location and Status. Additionally, it must represent a Driver (with ID, Name, and Schedule) that handles 'Schedule Updated' events and schedule updates. Finally, a relationship must be defined indicating that a Truck is driven by a Driver.""",
    "model": {"entities": {
        "Truck": entity({"license_plate": "String", "brand": "String", "status": "String", "location": COORDINATE}, update=[("location",), ("status",)], incoming=[("gps_telemetry", 0)]),
        "Driver": entity({"id": "String", "name": "String", "schedule": "String"}, update=[("schedule",)], incoming=[("schedule_updated", 0)])},
        "relationships": {"driven_by": link(("Truck", "many"), ("Driver", "one"))}},
    # The text leaves these decisions open, so they are not assessed
    "open": lambda u: u[0] in ("query", "history", "kind", "type", "cardinality", "assign") or u == ("incoming", "Truck", "status"),
}

NEW = {
    "greenhouse": {
        "text": """We grow vegetables in several greenhouses (Greenhouse). Each one has a name (name) and a position on the map (position) that never change. Sensors send us the inner temperature (temperature) every minute, and the staff look at the current value but also at how it has evolved during the day. Another sensor sends the humidity (humidity); only the current value matters to us, and the staff consult it. We also need to know if the roof is open (roof_open): the motor of the roof tells us each time that it moves, and the staff consult it. When the temperature goes above 35 degrees, the system must order the motor to open the roof.
In each greenhouse there are several crop beds (CropBed), and each bed belongs to one greenhouse. A bed has a code (code), its area in square metres (area), and the litres of water that it has received today (water_today), which the irrigation system sends us. We want to consult the litres per square metre (water_per_area), which are obtained from the two previous values, and the code. The rest of the data of a bed is only for internal calculations. The staff can consult the name of the greenhouse, but not its position.
The delivery notes of the seeds are kept on paper and will stay so.""",
        "model": {"entities": {
            "Greenhouse": entity({"name": "String", "position": COORDINATE, "temperature": "Number historical", "humidity": "Number", "roof_open": "Boolean"}, query=["name", "temperature", "humidity", "roof_open"], history=["temperature"],
                                 update=[("temperature",), ("humidity",), ("roof_open",)], incoming=[("temperature_measured", 0), ("humidity_measured", 1), ("roof_moved", 2)],
                                 outgoing=[("open_roof", 0, "The temperature goes above 35 degrees, having been at 35 or below before the update.")]),
            "CropBed": entity({"code": "String", "area": "Number", "water_today": "Number", "water_per_area": "Number derived|Litres of water received today divided by the area of the bed."}, query=["code", "water_per_area"], update=[("water_today",)], incoming=[("irrigation_reported", 0)])},
            "relationships": {"belongs_to": link(("CropBed", "many"), ("Greenhouse", "one"))}},
        "data": ("Greenhouse", {"name": ["North 1", "North 2", "South 1", "South 2"], "temperature": [18, 22, 30, 31, 36, 40], "humidity": [30, 50, 70, 71, 90], "roof_open": [True, False]}, "temperature"),
        "needs": [("Which greenhouses are above 30 degrees with the roof closed?", ["temperature", "roof_open"], lambda d, h: d["temperature"] > 30 and not d["roof_open"]),
                  ("Which greenhouses have a humidity above 70% and a name that contains 'North'?", ["humidity", "name"], lambda d, h: d["humidity"] > 70 and "North" in d["name"]),
                  ("Which greenhouses have kept exactly the same temperature during the last 20 minutes?", ["temperature"], lambda d, h: len(set(h(20))) == 1)],
    },
    "hospital": {
        "text": """A hospital wants a digital twin of its beds and patients. A bed (Bed) has a number (number), the ward where it is (ward), and whether it is occupied (occupied), which a pressure sensor reports. Nurses consult the three of them. A patient (Patient) has a name (name), a heart rate (heart_rate), and an oxygen saturation (oxygen). A bracelet sends the heart rate and the oxygen together in the same message. Doctors look at the current values of both and review the heart rate of the last hours, whereas past values of the oxygen are not kept. The name is stored to print the discharge report, but nobody may obtain it through the twin. If the oxygen falls below 90, the twin must warn the bracelet, which vibrates.
A bed holds at most one patient, and a patient uses only one bed. The admission system tells the twin when a patient is assigned to a bed; the twin of the bed handles that message.
Each ward has a head nurse, but this is managed in the human resources system and is not part of the twin. Doctors also want to see if a patient is stable (stable), which is true when the heart rate is between 50 and 110 and the oxygen is 94 or more.""",
        "model": {"entities": {
            "Bed": entity({"number": "String", "ward": "String", "occupied": "Boolean"}, query=["number", "ward", "occupied"], update=[("occupied",)], incoming=[("pressure_changed", 0), ("patient_admitted", "uses")], relate=["uses"]),
            "Patient": entity({"name": "String", "heart_rate": "Number historical", "oxygen": "Number", "stable": "Boolean derived|True when the heart rate is between 50 and 110, both included, and the oxygen is 94 or more."}, query=["heart_rate", "oxygen", "stable"], history=["heart_rate"],
                              update=[("heart_rate", "oxygen")], incoming=[("bracelet_reading", 0)], outgoing=[("vibrate", 0, "The oxygen falls below 90, having been at 90 or more before the update.")])},
            "relationships": {"uses": link(("Bed", "one"), ("Patient", "one"))}},
        "open": lambda u: u[:3] == ("type", "Bed", "number"),  # "a number" can be stored as a String or as a Number
        "data": ("Patient", {"heart_rate": [45, 49, 60, 80, 111, 130], "oxygen": [85, 89, 90, 95, 99], "name": ["A", "B"]}, "heart_rate"),
        "needs": [("Which patients have an oxygen saturation below 90 or a heart rate above 110?", ["oxygen", "heart_rate"], lambda d, h: d["oxygen"] < 90 or d["heart_rate"] > 110),
                  ("Which patients have had more than one heart rate in the last 10 minutes and an oxygen of 95 or more?", ["heart_rate", "oxygen"], lambda d, h: len(set(h(10))) > 1 and d["oxygen"] >= 95),
                  ("Which patients have a heart rate below 50?", ["heart_rate"], lambda d, h: d["heart_rate"] < 50)],
    },
    "parking": {
        "text": """A city manages its car parks with a digital twin. For each car park (CarPark) we store its name (name), its location (location), its number of spaces (capacity), and the number of cars inside (cars_inside). The barrier sends the number of cars each time that one enters or leaves. The app of the city shows the name, the location, and the free spaces (free_spaces), which are the difference between capacity and cars. The app does not show the capacity or the number of cars. The planning department studies how the number of cars has changed over time, so it consults its past values, and only those. When the car park becomes full, the twin must switch on the sign of the entrance that says 'full'.
Each car park has several chargers for electric cars (Charger), and a charger is in one car park. A charger has a serial number (serial_number), a power in kW (power), and a state (state), such as 'free', 'charging', or 'broken'. The charger itself reports its state. The app shows the power and the state, and the serial number is only for the maintenance company, which reads it on the device. An operator can also change the state by hand. When the state becomes 'broken', the twin must send a notice to the maintenance company.
We have been thinking of adding bicycles in the future, but not now.""",
        "model": {"entities": {
            "CarPark": entity({"name": "String", "location": COORDINATE, "capacity": "Number", "cars_inside": "Number historical", "free_spaces": "Number derived|Capacity minus the number of cars inside."}, query=["name", "location", "free_spaces"], history=["cars_inside"],
                              update=[("cars_inside",)], incoming=[("cars_counted", 0)], outgoing=[("switch_on_full_sign", 0, "The number of cars inside reaches the capacity, having been below it before the update.")]),
            "Charger": entity({"serial_number": "String", "power": "Number", "state": "String"}, query=["power", "state"], update=[("state",)], incoming=[("state_reported", 0)],
                              outgoing=[("notify_maintenance", 0, "The state becomes 'broken', having been different before the update.")])},
            "relationships": {"located_in": link(("Charger", "many"), ("CarPark", "one"))}},
        "data": ("Charger", {"serial_number": ["X1", "X2"], "power": [7, 11, 22, 50, 150], "state": ["free", "charging", "broken"]}, None),
        "needs": [("Which chargers are free and have at least 22 kW?", ["state", "power"], lambda d, h: d["state"] == "free" and d["power"] >= 22),
                  ("Which chargers are not broken?", ["state"], lambda d, h: d["state"] != "broken"),
                  ("Which chargers are charging with less than 11 kW, or broken with more than 50 kW?", ["state", "power"], lambda d, h: d["state"] == "charging" and d["power"] < 11 or d["state"] == "broken" and d["power"] > 50)],
    },
    "windfarm": {
        "text": """We operate wind farms. A turbine (Turbine) has a model name (model_name), a position (position), the wind speed that it measures (wind_speed), the power that it produces in kW (power), and the temperature of its gearbox (gearbox_temperature). The control unit of the turbine sends the wind speed and the power together every minute, and the temperature in a separate message. Engineers consult the current value of these three measures and the model name. They also analyse the past values of the power and of the gearbox temperature. The position is stored only to draw a map that is printed once a year, and it is not consulted. Turbines that spin with too much wind are dangerous: when the wind speed exceeds 25 metres per second, the twin must order the turbine to stop.
Turbines are grouped in farms (Farm), and a turbine belongs to one farm. A farm has a name (name) and the total power that it produces (total_power), which is the sum of the power of its turbines. Both can be consulted.
Technicians (Technician) visit the turbines. A technician can be in charge of several turbines and a turbine can have several technicians. We store the name (name) of the technician and whether the technician is on duty (on_duty). The technicians change it themselves in an app, and the engineers consult both. The planning tool informs the twin when a technician is put in charge of a turbine, and the twin of the technician handles it.""",
        "model": {"entities": {
            "Turbine": entity({"model_name": "String", "position": COORDINATE, "wind_speed": "Number", "power": "Number historical", "gearbox_temperature": "Number historical"}, query=["model_name", "wind_speed", "power", "gearbox_temperature"], history=["power", "gearbox_temperature"],
                              update=[("wind_speed", "power"), ("gearbox_temperature",)], incoming=[("production_reported", 0), ("temperature_reported", 1)], outgoing=[("stop", 0, "The wind speed exceeds 25 metres per second, having been at 25 or below before the update.")]),
            "Farm": entity({"name": "String", "total_power": "Number derived|Sum of the power of the turbines of the farm."}, query=["name", "total_power"]),
            "Technician": entity({"name": "String", "on_duty": "Boolean"}, query=["name", "on_duty"], update=[("on_duty",)], incoming=[("duty_changed", 0), ("turbine_assigned", "in_charge_of")], relate=["in_charge_of"])},
            "relationships": {"belongs_to": link(("Turbine", "many"), ("Farm", "one")), "in_charge_of": link(("Technician", "many"), ("Turbine", "many"))}},
        "data": ("Turbine", {"model_name": ["V90", "V112", "G80"], "wind_speed": [0, 5, 12, 25, 26], "power": [0, 500, 1500, 2000], "gearbox_temperature": [40, 60, 80, 81, 95]}, "power"),
        "needs": [("Which turbines produce nothing although the wind speed is between 5 and 25 metres per second, both included?", ["power", "wind_speed"], lambda d, h: d["power"] == 0 and 5 <= d["wind_speed"] <= 25),
                  ("Which turbines whose model name starts or ends with '90' or contains 'G' have a gearbox above 80 degrees?", ["model_name", "gearbox_temperature"], lambda d, h: (d["model_name"].endswith("90") or "G" in d["model_name"]) and d["gearbox_temperature"] > 80, "not expressible"),  # there is no startsWith
                  ("Which turbines have produced exactly the same power during the last 15 minutes?", ["power"], lambda d, h: len(set(h(15))) == 1)],
    },
    "museum": {
        "text": """A museum wants to protect its works of art. A room (Room) has a name (name), a humidity (humidity), and a light level (light). A device in the room sends the humidity and the light in one message. The curators consult the current value of both and the name, and they need the evolution of the humidity and of the light to prepare the insurance reports. When the humidity leaves the range from 40 to 60, the twin must start the air conditioning of the room.
A painting (Painting) has a title (title), a value in euros (insured_value), and whether its alarm is active (alarm_active). The guards activate or deactivate the alarm from a panel, and the panel informs the twin. The guards consult the title and the alarm. The insured value is confidential: it is stored because the insurance company requires it, but it must not be accessible to anybody. The twin must call the police if the alarm is deactivated.
A painting hangs in one room, and in a room there can be many paintings. When a painting is moved, the guards record the new room in the panel, which informs the twin of the painting.
The curators also want to know the risk of the room (at_risk): a room is at risk if its humidity is above 60 and its light above 200. The museum shop is not part of the project.""",
        "model": {"entities": {
            "Room": entity({"name": "String", "humidity": "Number historical", "light": "Number historical", "at_risk": "Boolean derived|True when the humidity is above 60 and the light is above 200."}, query=["name", "humidity", "light", "at_risk"], history=["humidity", "light"],
                           update=[("humidity", "light")], incoming=[("environment_measured", 0)], outgoing=[("start_air_conditioning", 0, "The humidity leaves the range from 40 to 60, both included, having been inside it before the update.")]),
            "Painting": entity({"title": "String", "insured_value": "Number", "alarm_active": "Boolean"}, query=["title", "alarm_active"], update=[("alarm_active",)], incoming=[("alarm_changed", 0), ("painting_moved", "hangs_in")],
                               outgoing=[("call_police", 0, "The alarm is deactivated: it was active before the update and it is not after it.")], relate=["hangs_in"])},
            "relationships": {"hangs_in": link(("Painting", "many"), ("Room", "one"))}},
        "data": ("Room", {"name": ["East 1", "East 2", "West 1"], "humidity": [30, 40, 50, 60, 70], "light": [50, 200, 201, 400]}, "humidity"),
        "needs": [("Which rooms have a humidity outside the range from 40 to 60, both values being acceptable?", ["humidity"], lambda d, h: not 40 <= d["humidity"] <= 60),
                  ("Which rooms of the East wing (their name contains 'East') have a light level above 200?", ["name", "light"], lambda d, h: "East" in d["name"] and d["light"] > 200),
                  ("Which rooms have had more than 3 different humidities in the last 15 minutes?", ["humidity"], lambda d, h: len(set(h(15))) > 3)],
    },
}


def simulate(name):
    """200 entities, some without values received yet, and the past values of the historical attribute."""
    rnd = random.Random(name)
    entity_name, domains, historical = NEW[name]["data"]
    things, past = {}, {}
    for n in range(200):
        i = f"{name}:{n}"
        things[i] = {a: rnd.choice(v) for a, v in domains.items() if rnd.random() > .05}
        past[i] = {}
        if historical in things[i]:
            value, still, values = things[i][historical], rnd.choice([0, 1, 5, 12, 25, 60]), []
            for age in range(61):
                value = value if age <= still else value + rnd.choice([-1, 0, 1])
                values.append([age, value])
            past[i][historical] = values[::-1]
    return entity_name, things, past


def crossed(attribute, holds):
    """The value satisfies the condition after the update, and did not before it."""
    return lambda b, a: attribute in b and attribute in a and holds(a[attribute]) and not holds(b[attribute])


# (scenario, entity, event): reference condition, and values that each attribute can take in the cases
EVENTS = {
    ("greenhouse", "Greenhouse", "open_roof"): (crossed("temperature", lambda v: v > 35), {"temperature": [20, 34, 35, 36, 40]}),
    ("hospital", "Patient", "vibrate"): (crossed("oxygen", lambda v: v < 90), {"oxygen": [80, 89, 90, 91, 98], "heart_rate": [60, 80]}),
    ("parking", "CarPark", "switch_on_full_sign"): (lambda b, a: all(k in x for x in (a, b) for k in ("cars_inside", "capacity")) and a["cars_inside"] >= a["capacity"] and b["cars_inside"] < b["capacity"], {"cars_inside": [98, 99, 100, 101], "=capacity": [100]}),
    ("parking", "Charger", "notify_maintenance"): (crossed("state", lambda v: v == "broken"), {"state": ["free", "charging", "broken"]}),
    ("windfarm", "Turbine", "stop"): (crossed("wind_speed", lambda v: v > 25), {"wind_speed": [10, 24, 25, 26, 30], "power": [0, 900]}),
    ("museum", "Room", "start_air_conditioning"): (crossed("humidity", lambda v: not 40 <= v <= 60), {"humidity": [30, 39, 40, 50, 60, 61], "light": [100, 300]}),
    ("museum", "Painting", "call_police"): (crossed("alarm_active", lambda v: not v), {"alarm_active": [True, False]}),
}


def total_power(e, r):
    return sum(t["power"] for t in r["belongs_to"] if "power" in t)


# The text does not say what the total is when the power of a turbine is missing: unknown is also right
UNKNOWN_ACCEPTED = {("windfarm", "Farm", "total_power"): lambda e, r: any("power" not in t for t in r.get("belongs_to", []))}


def known(*names, then):
    return lambda e, r: then(e) if all(n in e for n in names) else None


DERIVED = {
    ("greenhouse", "CropBed", "water_per_area"): (known("water_today", "area", then=lambda e: e["water_today"] / e["area"]), {"water_today": [0, 10, 33], "area": [2, 5, 8]}),
    ("hospital", "Patient", "stable"): (known("heart_rate", "oxygen", then=lambda e: 50 <= e["heart_rate"] <= 110 and e["oxygen"] >= 94), {"heart_rate": [49, 50, 80, 110, 111], "oxygen": [90, 93, 94, 99]}),
    ("parking", "CarPark", "free_spaces"): (known("capacity", "cars_inside", then=lambda e: e["capacity"] - e["cars_inside"]), {"capacity": [50, 100], "cars_inside": [0, 20, 50]}),
    ("windfarm", "Farm", "total_power"): (total_power, {"name": ["F"]}),
    ("museum", "Room", "at_risk"): (known("humidity", "light", then=lambda e: e["humidity"] > 60 and e["light"] > 200), {"humidity": [50, 60, 61, 80], "light": [100, 200, 201, 300]}),
}

# (scenario, kind of gap): changes in the text, elements that a question about the gap can name, and decisions that it can concern
GAPS = {
    ("greenhouse", "rule"): ([("When the temperature goes above 35 degrees, the system", "When the temperature is too high, the system")], {"temperature", "open_roof", "roof_open"}, {"event"}),
    ("greenhouse", "decision"): ([("In each greenhouse there are several crop beds (CropBed), and each bed belongs to one greenhouse.", "We also have crop beds (CropBed), which are related to the greenhouses.")], {"cropbed", "greenhouse", "relationship"}, {"cardinality"}),
    ("greenhouse", "decision 2"): ([("; only the current value matters to us, and the staff consult it.", ".")], {"humidity"}, {"access", "history"}),
    ("hospital", "rule"): ([(", which is true when the heart rate is between 50 and 110 and the oxygen is 94 or more.", ", which depends on the heart rate and the oxygen.")], {"stable"}, {"computation"}),
    ("hospital", "decision"): ([("to print the discharge report, but nobody may obtain it through the twin.", "for the discharge report.")], {"name"}, {"access"}),
    ("hospital", "contradiction"): ([("If the oxygen falls below 90", "Every morning, the doctors review the oxygen of the previous night. If the oxygen falls below 90")], {"oxygen"}, {"history", "access", "contradiction"}),
    ("parking", "rule"): ([("When the car park becomes full, the twin must switch on the sign of the entrance that says 'full'.", "When the car park is almost full, the twin must switch on the sign of the entrance that says 'last spaces'.")], {"cars_inside", "free_spaces", "carpark", "capacity"}, {"event"}),
    ("parking", "decision"): ([(" The charger itself reports its state.", ""), (" An operator can also change the state by hand.", "")], {"state", "state_changed"}, {"update", "event"}),
    ("parking", "contradiction"): ([("We have been thinking of adding bicycles", "The app must never show that a charger is broken. We have been thinking of adding bicycles")], {"state", "displayed_state", "public_state"}, {"access", "contradiction"}),
    ("windfarm", "rule"): ([("when the wind speed exceeds 25 metres per second, the twin", "in that case, the twin")], {"wind_speed", "stop", "stop_turbine"}, {"event", "computation"}),
    ("windfarm", "decision"): ([("A technician can be in charge of several turbines and a turbine can have several technicians.", "Technicians are put in charge of turbines.")], {"technician", "turbine", "relationship"}, {"cardinality"}),
    ("windfarm", "contradiction"): ([("Turbines that spin with too much wind", "The engineers consult the position of each turbine on their phones. Turbines that spin with too much wind")], {"position"}, {"access", "contradiction"}),
    ("museum", "rule"): ([(": a room is at risk if its humidity is above 60 and its light above 200.", ", which depends on its humidity and its light.")], {"at_risk"}, {"computation"}),
    ("museum", "decision"): ([(" When a painting is moved, the guards record the new room in the panel, which informs the twin of the painting.", "")], {"painting", "room", "relationship"}, {"update"}),
    ("museum", "contradiction"): ([("The museum shop is not part", "The air conditioning must not start until the humidity reaches 70. The museum shop is not part")], {"humidity", "start_air_conditioning"}, {"event", "contradiction"}),
}


def with_gap(gap):
    text = NEW[gap[0]]["text"]
    for old, new in GAPS[gap][0]:
        assert text.count(old) == 1, (gap, old)
        text = text.replace(old, new)
    return text

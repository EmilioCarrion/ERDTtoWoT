"""Assessment of the ERDT models, of the services of the complete chain, and of the declared logic."""
import json
import random
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

from check import check
from compare_bench import HERE, SANDBOX, VIEWS
from erdt_check import parse, thing_models, units
from scenarios import DERIVED, EVENTS, NEW, PARTICIPANTS, UNKNOWN_ACCEPTED, simulate

SCENARIOS = {"participants": PARTICIPANTS, **NEW}


def assess_model(text, name):
    model, errors = parse(text)
    result = {"errors": errors, "perfect": False}
    if errors:
        return result
    ignore = SCENARIOS[name].get("open", lambda u: False)
    wanted, found = ({u for u in units(m) if not ignore(u)} for m in (SCENARIOS[name]["model"], model))
    return result | {"missing": sorted(wanted - found), "extra": sorted(found - wanted), "present": len(wanted & found), "wanted": len(wanted),
                     "perfect": wanted == found, "lines": sum(bool(line.strip()) for line in text.splitlines())}


def assess_service(text, model, name, number):
    """Generate the service of a view on the given model and execute it."""
    tms = thing_models(parse(yaml.safe_dump(model))[0])
    question, used, condition, *limit = NEW[name]["needs"][number]
    entity, things, past = simulate(name)
    wanted = {i for i, d in things.items() if all(a in d for a in used) and condition(d, lambda m: [v for age, v in next(iter(past[i].values())) if age <= m])}
    if text.strip().upper().startswith("NOT_EXPRESSIBLE"):
        return {"errors": [], "right": bool(limit), "declined": True, "expected": len(wanted)}
    view_name, view, errors = check(text, tms)
    if not errors and view.parameters:
        errors = ["the view must not have parameters"]
    if errors:
        return {"errors": errors, "right": False, "expected": len(wanted)}
    with tempfile.TemporaryDirectory() as folder:
        folder = Path(folder)
        shutil.copy(VIEWS / "main.py", folder)
        shutil.copytree(VIEWS / "templates", folder / "templates")
        (folder / "models").mkdir()
        for e, tm in tms.items():
            (folder / "models" / f"{e}.tm.jsonld").write_text(json.dumps(tm))
        (folder / "views.yaml").write_text(yaml.safe_dump(yaml.safe_load(text)))
        subprocess.run([sys.executable, "-B", "main.py"], cwd=folder, check=True, capture_output=True)
        job = {"kind": "view", "source": str(folder / "output"), "name": view_name, "entity": entity, "required": used, "parameters": {}, "types": {},
               "things": [{"thingId": i, "attributes": d} for i, d in things.items()], "history": past}
        done = subprocess.run(["sandbox-exec", "-p", SANDBOX, sys.executable, "-B", str(HERE / "execute.py")], input=json.dumps(job), capture_output=True, text=True, timeout=60)
    run = json.loads(done.stdout)
    rows = run["all"].get("result")
    protected = rows is not None and not run["none"].get("result") and not any(r.get("result") for r in run["without"].values())
    return {"errors": [], "right": rows is not None and protected and {r["thing_id"] for r in rows} == wanted, "expected": len(wanted), "failure": run["all"].get("error")}


# --- declared logic
def declared(task):
    name, entity, element = task
    spec = NEW[name]["model"]["entities"][entity]
    return spec["outgoing_events"][element]["condition"] if task in EVENTS else spec["attributes"][element]["computation"]


LOGIC = {t: declared(t) for t in [*EVENTS, *DERIVED]}


def cases(task):
    rnd = random.Random(str(task))
    domains = (EVENTS.get(task) or DERIVED[task])[1]
    fixed = {k[1:]: v[0] for k, v in domains.items() if k[0] == "="}

    def state():
        return {**{k: rnd.choice(v) for k, v in domains.items() if k[0] != "=" and rnd.random() > .08}, **(fixed if rnd.random() > .05 else {})}
    result = []
    for _ in range(400):
        if task in EVENTS:
            result.append([state(), state()])
        else:
            related = {"belongs_to": [{k: v for k, v in {"power": rnd.choice([0, 500, 1500]), "wind_speed": 5}.items() if rnd.random() > .1} for _ in range(rnd.randrange(5))]} if task[1] == "Farm" else {}
            result.append([state(), related])
    return result


RUNNER = '''
import json, sys
job = json.load(sys.stdin)
out, sys.stdout = sys.stdout, sys.stderr
answer = {"results": []}
try:
    scope = {"__name__": "logic"}
    exec(compile(job["source"], "logic.py", "exec"), scope)
    for case in job["cases"]:
        try:
            value = scope[job["function"]](*json.loads(json.dumps(case)))
            json.dumps(value)
            answer["results"].append([value])
        except Exception as error:
            answer["results"].append({"error": f"{type(error).__name__}: {error}"[:200]})
except BaseException as error:
    answer = {"error": f"{type(error).__name__}: {error}"[:300]}
json.dump(answer, out)
'''


def assess_logic(text, task):
    is_event = task in EVENTS
    data = cases(task)
    try:
        done = subprocess.run(["sandbox-exec", "-p", SANDBOX, sys.executable, "-B", "-c", RUNNER], capture_output=True, text=True, timeout=30,
                              input=json.dumps({"source": text, "function": "should_emit" if is_event else "compute", "cases": data}))
        run = json.loads(done.stdout)
    except (subprocess.TimeoutExpired, ValueError) as error:
        run = {"error": type(error).__name__}
    if "error" in run:
        return {"errors": [run["error"]], "right": False}
    # Checks that only need the model: the type of the result, and values that have not been received
    kind = "Boolean" if is_event else NEW[task[0]]["model"]["entities"][task[1]]["attributes"][task[2]]["type"]
    errors = []
    for case, value in zip(data, run["results"]):
        if isinstance(value, dict):
            errors.append(f"{value['error']} with the arguments {json.dumps(case)}")
        elif not (value[0] is None and not is_event) and not (isinstance(value[0], bool) if kind == "Boolean" else isinstance(value[0], (int, float)) and not isinstance(value[0], bool)):
            errors.append(f"the result {json.dumps(value[0])} is not a {kind}, with the arguments {json.dumps(case)}")
    reference = (EVENTS.get(task) or DERIVED[task])[0]
    wrong = 0
    for case, value in zip(data, run["results"]):
        wanted = reference(*case)
        same = isinstance(value, list) and (value[0] is None) == (wanted is None) and (wanted is None or abs(value[0] - wanted) < 1e-6 if isinstance(value[0], (int, float)) else value[0] == wanted)
        if wanted is None and kind == "Boolean":  # with a missing value, the result can be unknown or already false
            same = isinstance(value, list) and not value[0]
        if value == [None] and UNKNOWN_ACCEPTED.get(task, lambda *c: False)(*case):
            same = True
        wrong += not same
    return {"errors": errors[:2], "right": wrong == 0, "wrong_cases": wrong}


def _reference(task):
    a = {"open_roof": ("temperature", "v > 35"), "vibrate": ("oxygen", "v < 90"), "notify_maintenance": ("state", "v == 'broken'"), "stop": ("wind_speed", "v > 25"),
         "start_air_conditioning": ("humidity", "not 40 <= v <= 60"), "call_police": ("alarm_active", "not v")}.get(task[2])
    if a:
        return f"def should_emit(before, after):\n    ok = lambda v: {a[1]}\n    k = '{a[0]}'\n    return k in before and k in after and ok(after[k]) and not ok(before[k])"
    if task[2] == "switch_on_full_sign":
        return "def should_emit(before, after):\n    f = lambda x: x['cars_inside'] >= x['capacity']\n    return all(k in x for x in (before, after) for k in ('cars_inside', 'capacity')) and f(after) and not f(before)"
    body = {"water_per_area": "e['water_today'] / e['area']", "stable": "50 <= e['heart_rate'] <= 110 and e['oxygen'] >= 94", "free_spaces": "e['capacity'] - e['cars_inside']",
            "total_power": "sum(t.get('power', 0) for t in r['belongs_to'])", "at_risk": "e['humidity'] > 60 and e['light'] > 200"}[task[2]]
    return f"def compute(e, r):\n    try:\n        return {body}\n    except KeyError:\n        return None"


REFERENCE_LOGIC = {t: _reference(t) for t in LOGIC}

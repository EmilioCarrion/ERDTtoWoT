"""Third experiment: a system of 12 services, four changes, and the assessment of the whole system after each one."""
import difflib
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

from check import check
from compare_bench import LIMITS, NEEDS as ALL, PARAMETERS, PAST, SANDBOX, THINGS, TMS, VIEWS, attributes, entities, keys, located
from bench import metres

HERE = Path(__file__).parent
SYSTEM = HERE / "evolution"
NEEDS = {n[0]: n for n in ALL if n[2] == "view"}
LAYERED = {p.name: p.read_text() for p in sorted((HERE / "layer").glob("*.py"))}
CODE = {p.name: p.read_text() for p in sorted(SYSTEM.glob("*.py"))}
VIEW = yaml.safe_load((SYSTEM / "views.yaml").read_text())
CHANGES = {
    "platform": """The platform has changed. ditto.things("Drone") now returns each entity as {"thingId": "...", "features": {"position": {"properties": {"value": ...}}, "model_name": {"properties": {"value": ...}}}}. There is no "attributes" any more, and an attribute without a value yet has no feature. ditto.history now receives the complete path, as in ditto.history(thing_id, "features/position/properties/value", 60), and returns a list of {"timestamp": ..., "value": ...}, from the oldest to the current one. The results of the services must not change.""",
    "audit": """Each access must now be audited. The function handle receives a fifth parameter: handle(user, parameters, ditto, has_permission, audit). Each service must call audit(user, service, permissions) exactly once when the access is granted, before returning, and never when it is denied. service is the name of the file without extension, and permissions is the list of the permissions that the service requires. The results of the services must not change.""",
    "business": """New business rule: trucks in the state "out of service" must not appear in the result of any service about trucks. The state is an attribute like the others, so using it requires its interface and its permission. The services about containers do not change.""",
    "closest": """The services with a parameter "place" must now return only the 10 closest entities to that place, among those that satisfy the current condition. The other services do not change.""",
}


def required(name, change):
    extra = {"status"} if change == "business" and NEEDS[name][1] == "Truck" else set()
    return sorted({*attributes(NEEDS[name]), *extra})


def expected(name, change):
    need, data = NEEDS[name], entities(NEEDS[name])
    right = need[6](data)
    if change == "business" and need[1] == "Truck":
        right = {d["id"] for d in data if d["id"] in right and "status" in d and d["status"] != "out of service"}
    if change == "closest" and "place" in need[4]:
        right = {d["id"] for d in sorted((d for d in located(data) if d["id"] in right), key=metres)[:10]}
    return right


def execute(kind, folder, names, change, only=None):
    ids = {e: list(d)[:only] for e, d in THINGS.items()}
    job = {"kind": kind, "folder": str(folder), "change": change, "things": {e: {i: THINGS[e][i] for i in ids[e]} for e in ids},
           "history": {i: PAST[i] for e in ids for i in ids[e]},
           "services": [{"name": n, "parameters": {p: PARAMETERS[p][1] for p in NEEDS[n][4]}, "types": {p: PARAMETERS[p][0] for p in NEEDS[n][4]},
                         "required": [] if only else required(n, change)} for n in names]}
    try:
        done = subprocess.run(["sandbox-exec", "-p", SANDBOX, sys.executable, "-B", str(HERE / "execute_system.py")], input=json.dumps(job), capture_output=True, text=True, timeout=120)
        return json.loads(done.stdout)
    except (subprocess.TimeoutExpired, ValueError) as error:
        return {n: {"all": {"error": type(error).__name__}} for n in names}


def right(name, change, run):
    rows = run["all"].get("result")
    if rows is None:
        return run["all"].get("error", "no result")
    need, found, wanted = NEEDS[name], {r["thing_id"] for r in rows}, expected(name, change)
    skip = {d["id"] for d in located(entities(need)) if name in LIMITS and abs(metres(d) / LIMITS[name] - 1) < .01}
    if change == "business" and need[1] == "Truck":
        skip |= {d["id"] for d in entities(need) if "status" not in d}
    if found - skip != wanted - skip or len(rows) != len(found):
        return "wrong result"
    if any(r.get("result") for r in [run["none"], *run["without"].values()]):
        return "not protected"
    if keys(rows) & (set(TMS[need[1]]["properties"]) - set(run["asked"])):
        return "exposed"
    if change == "audit":
        calls = run["all"]["audit"]
        if len(calls) != 1 or calls[0][0] != name or not set(required(name, change)) <= set(calls[0][1]) or run["none"]["audit"]:
            return "wrong audit"
    return None


def changed_lines(old, new):
    lines = difflib.unified_diff(old.splitlines(), new.splitlines(), lineterm="", n=0)
    return sum(line[:1] in "+-" and line[:3] not in ("+++", "---") and bool(line[1:].strip()) for line in lines)


def assess_code(changed, change, kind="code"):
    """errors: what the LLM is told. problems: the real assessment, never told."""
    base = LAYERED if kind == "layer" else CODE
    system = base | changed
    with tempfile.TemporaryDirectory() as folder:
        for name, text in system.items():
            (Path(folder) / name).write_text(text)
        trial = execute(kind, folder, NEEDS, change, only=40)
        errors = [f"{n}: {r['all']['error']}" for n, r in trial.items() if "error" in r["all"]]
        run = execute(kind, folder, NEEDS, change)
    problems = {n: p for n, r in run.items() if (p := right(n, change, r))}
    return {"errors": errors, "problems": problems, "files": len(changed), "lines": sum(changed_lines(base.get(n, ""), t) for n, t in changed.items())}


def assess_views(changed, change, templates=None):
    declined = {n for n, v in changed.items() if v == "NOT_EXPRESSIBLE"}
    edited = {n: v for n, v in changed.items() if n not in declined}
    errors = [f"{n}: {e}" for n, v in edited.items() for e in check(yaml.safe_dump({n: v}), TMS)[2]]
    errors += [f"{n}: there is no such service" for n in edited if n not in NEEDS]
    if errors:
        return {"errors": errors, "problems": {n: "not valid" for n in changed}, "files": len(changed), "lines": 0}
    system = {n: v for n, v in (VIEW | edited).items() if n not in declined}
    with tempfile.TemporaryDirectory() as folder:
        folder = Path(folder)
        shutil.copy(VIEWS / "main.py", folder)
        shutil.copytree(templates or VIEWS / "templates", folder / "templates")
        (folder / "models").mkdir()
        for entity, tm in TMS.items():
            (folder / "models" / f"{entity}.tm.jsonld").write_text(json.dumps(tm))
        (folder / "views.yaml").write_text(yaml.safe_dump(system))
        subprocess.run([sys.executable, "-B", "main.py"], cwd=folder, check=True, capture_output=True)
        run = execute("view", folder / "output", list(system), change)
    problems = {n: p for n, r in run.items() if (p := right(n, change, r))} | {n: "declined" for n in declined}
    lines = sum(changed_lines(yaml.safe_dump({n: VIEW[n]}, width=1000), yaml.safe_dump({n: v}, width=1000)) for n, v in edited.items())
    return {"errors": [], "problems": problems, "files": len(changed), "lines": lines}


def assess_generator(change):
    """The views are not touched: only the templates of the generator."""
    templates = SYSTEM / f"templates-{change}"
    result = assess_views({}, change, templates)
    files = [p.name for p in templates.iterdir() if p.is_file() and p.read_text() != (VIEWS / "templates" / p.name).read_text()]
    return result | {"files": len(files), "lines": sum(changed_lines((VIEWS / "templates" / f).read_text(), (templates / f).read_text()) for f in files)}

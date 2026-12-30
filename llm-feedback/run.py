import json
import os
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from bench import NEEDS, TMS, assess

REPETITIONS, REPAIRS = 3, 3
HERE = Path(__file__).parent
DISCARDED = HERE / "discarded.jsonl"

SHORT = """You write Query Views: queries over the entities of a Digital Twin, in YAML. A view has a name, the entity it ranges over, the permissions it requires, its parameters (optional), and a query, which is a condition on each entity. The attributes of an entity are only accessible through its query interfaces, and each interface used requires its permission. Two examples, for an entity Drone:

get_drones_inside_zone:
  entity: Drone
  permissions:
    - Drone::Get Position
  parameters:
    - name: zone
      type: Polygon
  query: Drone.get_position().within(zone)

get_drones_with_model_ending:
  entity: Drone
  permissions:
    - Drone::Get Model Name
  parameters:
    - name: ending
      type: String
  query: Drone.get_model_name().endsWith(ending)
"""
FULL = SHORT + """
Types and operations:
- All types: equals(other), notEquals(other)
- Coordinate: within(Polygon), withinDistance(metres, Coordinate)
- Polygon: within(Polygon), contains(Coordinate or Polygon)
- String: endsWith(String), contains(String)
- Number: greaterThan(Number), lessThan(Number), greaterThanOrEqual(Number), lessThanOrEqual(Number)
- Boolean: only equals and notEquals
- Interfaces ending in _history receive a number of minutes, as in get_position_history(60), and return a History: unique() returns the History without repeated values, and count() returns a plain number, to be compared with ==, >, <...
Constants are written as Number(80), String("text"), or Boolean(True), except the metres and the minutes, which are plain numbers. Conditions can be combined with and, or, not.
"""
RULES = "\nReply only with the YAML of one view, without explanations. If the need cannot be answered with the query interfaces of the model, reply only with NOT_EXPRESSIBLE: and the reason."


def ask(model, system, prompt, whole=False):
    for _ in range(6):
        done = subprocess.run(
            ["claude", "-p", "--model", model, "--tools", "", "--safe-mode", "--no-session-persistence", "--output-format", "json", "--system-prompt", system],
            input=prompt, capture_output=True, text=True, cwd=tempfile.gettempdir(), timeout=300,
            env={**os.environ, "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1"})  # no auxiliary calls to other models
        try:
            reply = json.loads(done.stdout)
            if not reply["is_error"]:
                if set(reply["modelUsage"]) != {model}:  # another model took part: discard the reply and ask again
                    with DISCARDED.open("a") as log:
                        log.write(json.dumps({"asked": model, "prompt": prompt[-400:], "reply": reply}) + "\n")
                    continue
                fence = re.search(r"```\w*\n(.*?)```", reply["result"], re.S)
                return (fence.group(1) if fence and not whole else reply["result"]).strip(), reply["total_cost_usd"]
        except (ValueError, KeyError):
            pass
    raise RuntimeError(done.stdout[:300] + done.stderr[:300])


def trial(job):
    model, doc, need, repetition = job
    system = (FULL if doc == "full" else SHORT) + RULES
    parameters = f"\nParameters of the view: {', '.join(need[3])}." if need[3] else "\nThe view has no parameters."
    task = f"Thing Model of the entity:\n{json.dumps(TMS[need[1]])}\n\nNeed: {need[2]}{parameters}"
    text, cost = ask(model, system, task)
    first = {"text": text, **assess(text, need)}
    record = {"model": model, "doc": doc, "need": need[0], "repetition": repetition, "none": [first]}

    def repair(condition):
        attempts, cost = [first], 0
        while attempts[-1]["valid"] is False and len(attempts) <= REPAIRS:
            history = ""
            for a in attempts:
                detail = " Errors:\n- " + "\n- ".join(a["errors"]) if condition == "errors" else ""
                history += f"\n\nYour attempt:\n{a['text']}\n\nThe validator rejects it: the view is not valid.{detail}"
            text, extra = ask(model, system, task + history + "\n\nWrite the corrected view.")
            cost += extra
            attempts.append({"text": text, **assess(text, need)})
        return attempts, cost

    with ThreadPoolExecutor(2) as pool:
        (record["flag"], c1), (record["errors"], c2) = pool.map(repair, ("flag", "errors"))
    return {**record, "cost": cost + c1 + c2}


if __name__ == "__main__":
    # One process for each model: python run.py <model>. If it is interrupted, it continues where it stopped.
    model = sys.argv[1]
    path = HERE / f"results-{model}.jsonl"
    done = {(r["doc"], r["need"], r["repetition"]) for r in map(json.loads, path.open())} if path.exists() else set()
    jobs = [(model, d, n, r) for r in range(REPETITIONS) for n in NEEDS for d in ("short", "full") if (d, n[0], r) not in done]
    failed = 0
    with ThreadPoolExecutor(12) as pool, path.open("a") as out:
        for future in as_completed([pool.submit(trial, job) for job in jobs]):
            try:
                out.write(json.dumps(future.result()) + "\n")
                out.flush()
            except Exception as error:
                failed += 1
                print("failed:", repr(error)[:300])
    print(model, len(jobs) - failed, "trials,", failed, "failed")

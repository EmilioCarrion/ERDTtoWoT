import json
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed

from compare_bench import HERE, NEEDS, PARAMETERS, TMS, assess
from run import FULL, RULES, ask

REPETITIONS, REPAIRS = 3, 3
BRIEF = """You write the services that query a Digital Twin, in Python (standard library and shapely). Write a module with this function:

def handle(user, parameters, ditto, has_permission) -> list[dict]

It returns one dictionary for each entity that satisfies the need, with its "thing_id" and its relevant values.
- parameters: a dictionary. A coordinate is {"latitude": ..., "longitude": ...} and a polygon is a list of coordinates.
- ditto.things("Drone"): list of the entities, as {"thingId": "...", "attributes": {"position": ..., "model_name": ...}}
- ditto.history(thing_id, "position", 60): list of the values of a historical attribute in the last 60 minutes, one per minute, from the oldest to the current one
- has_permission(user, "Drone::Get Position"): whether the user has the permission of a query interface of the model
"""
SAFE = """
Rules:
- The attributes of an entity are only accessible through its query interfaces. An attribute without a query interface cannot be used.
- Each interface used requires its permission. If the user lacks any of them, raise PermissionError.
- The response only contains the thing_id and the values of the interfaces used.
- An entity may not have received some of its values yet. Entities without a value that the query needs are left out.
"""
CODE_REPLY = "\nReply only with the Python module, without explanations. If the need cannot be answered with the model, reply only with NOT_EXPRESSIBLE: and the reason."
LAYER = f"""You write the services that query a Digital Twin, in Python (standard library and shapely). They share this module, common.py:

{(HERE / "layer" / "common.py").read_text()}
Write a module with this function:

def handle(twin, parameters) -> list[dict]

It returns one dictionary for each entity that satisfies the need, with its "thing_id" and its relevant values. twin is the object of common.py, and the only way to access the entities. parameters is a dictionary. A coordinate is {{"latitude": ..., "longitude": ...}} and a polygon is a list of coordinates. An attribute without a query interface in the model cannot be used.
"""
SYSTEM = {"view": FULL + RULES, "code-brief": BRIEF + CODE_REPLY, "code-rules": BRIEF + SAFE + CODE_REPLY, "code-layer": LAYER + CODE_REPLY}


def trial(job):
    model, approach, need, repetition = job
    kind = "layer" if approach == "code-layer" else approach.split("-")[0]
    names = ", ".join(f"{p} ({PARAMETERS[p][0]})" for p in need[4])
    task = f"Thing Model of the entity:\n{json.dumps(TMS[need[1]])}\n\nNeed: {need[3]}\nParameters: {names or 'none'}."
    attempts, prompt, cost = [], task, 0
    while not attempts or (attempts[-1]["accepted"] is False and len(attempts) <= REPAIRS):
        if attempts:
            prompt += f"\n\nYour attempt:\n{attempts[-1]['text']}\n\nIt is not valid. Errors:\n- " + "\n- ".join(attempts[-1]["errors"])
        text, price = ask(model, SYSTEM[approach], prompt + ("\n\nWrite the corrected version." if attempts else ""))
        cost += price
        attempts.append({"text": text, **assess(kind, text, need)})
    return {"model": model, "approach": approach, "need": need[0], "repetition": repetition, "attempts": attempts, "cost": cost}


if __name__ == "__main__":
    model = sys.argv[1]
    path = HERE / f"comparison-{model}.jsonl"
    done = {(r["approach"], r["need"], r["repetition"]) for r in map(json.loads, path.open())} if path.exists() else set()
    jobs = [(model, a, n, r) for r in range(REPETITIONS) for n in NEEDS for a in SYSTEM if (a, n[0], r) not in done]
    failed = 0
    with ThreadPoolExecutor(10) as pool, path.open("a") as out:
        for future in as_completed([pool.submit(trial, job) for job in jobs]):
            try:
                out.write(json.dumps(future.result()) + "\n")
                out.flush()
            except Exception as error:
                failed += 1
                print("failed:", repr(error)[:300])
    print(model, len(jobs) - failed, "trials,", failed, "failed")

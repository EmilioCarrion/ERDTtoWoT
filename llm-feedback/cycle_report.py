"""Results of experiments 4 and 5, assessed again with the final version of the bench."""
import glob
import json
import statistics
from collections import Counter

import yaml

from cycle_bench import HERE, NEW, assess_logic, assess_model, assess_service

records = [json.loads(line) for f in sorted(glob.glob(str(HERE / "cycle-*.jsonl"))) for line in open(f)]
from concurrent.futures import ThreadPoolExecutor  # noqa: E402


def again(r):
    last = r["attempts"][-1]
    if r["experiment"] == "logic":
        return r | {"first": not r["attempts"][0]["errors"], "result": assess_logic(last["text"], tuple(r["task"].split("/")))}
    return r | {"first": not r["attempts"][0]["errors"], "result": assess_model(last["text"], r["task"]),
                "right": [assess_service(v[-1]["text"], yaml.safe_load(last["text"]), r["task"], n) | {"tries": len(v)} for n, v in enumerate(r["services"])]}


with ThreadPoolExecutor(8) as pool:
    records = list(pool.map(again, records))
for model in [*sorted({r["model"] for r in records}), None]:
    chosen = [r for r in records if model in (None, r["model"])]
    print(f"\n{model or 'ALL'}")
    for label, group in (("participants", [r for r in chosen if r["task"] == "participants"]), ("new scenarios", [r for r in chosen if r["task"] in NEW])):
        res = [r["result"] for r in group]
        print(f"  models, {label}: {len(res)}; valid at first {sum(r['first'] for r in group)}; perfect {sum(x['perfect'] for x in res)}; "
              f"decisions present {sum(x['present'] for x in res)}/{sum(x['wanted'] for x in res)}, extra {sum(len(x['extra']) for x in res)}; lines {statistics.median(x['lines'] for x in res)}")
        for r in group:
            if not r["result"]["perfect"]:
                print("     ", r["task"], "missing", r["result"]["missing"], "extra", r["result"]["extra"])
    services = [(r["task"], n, s) for r in chosen if r["task"] in NEW for n, s in enumerate(r["right"])]
    print(f"  services: {sum(s['right'] for *_, s in services)}/{len(services)} right, {sum(s['tries'] > 1 for *_, s in services)} with repairs;",
          "wrong:", dict(Counter((t, n) for t, n, s in services if not s["right"])))
    complete = [r for r in chosen if r["task"] in NEW and r["result"]["perfect"] and all(s["right"] for s in r["right"])]
    print(f"  complete chains without any error: {len(complete)}/{sum(r['task'] in NEW for r in chosen)}")
    logic = [r for r in chosen if r["experiment"] == "logic"]
    print(f"  logic: {sum(r['result']['right'] for r in logic)}/{len(logic)} right; without contract errors at first {sum(r['first'] for r in logic)};",
          "wrong:", dict(Counter(r["task"] for r in logic if not r["result"]["right"])))
print("\ncost", round(sum(r["cost"] for r in records), 2))

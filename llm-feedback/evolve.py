import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed

import yaml

from compare import BRIEF, LAYER, SAFE
from compare_bench import HERE, TMS
from evolve_bench import CHANGES, CODE, LAYERED, SYSTEM, assess_code, assess_generator, assess_views
from run import FULL, ask

REPETITIONS, REPAIRS = 3, 3
CODE_REPLY = """
You maintain an existing system with one module for each service. Reply only with the complete content of the files that you modify or add, without explanations. Write each file after a line with its name, as in:
### a01.py
You may add shared modules, which are imported by their name. Do not repeat the files that do not change."""
VIEW_REPLY = """
You maintain an existing system with several views in one YAML document. Reply only with a YAML document with the complete views that you modify, with their current names, without explanations. Do not repeat the views that do not change. If a view cannot be modified as requested with this language, write NOT_EXPRESSIBLE instead of its content, as in:
a01: NOT_EXPRESSIBLE"""


def read_code(text):
    parts = re.split(r"^### *`?([\w.]+\.py)`?.*$", text, flags=re.M)
    return {name: re.sub(r"^```\w*\n|\n```$", "", body.strip()) + "\n" for name, body in zip(parts[1::2], parts[2::2])}


def wording(approach, change):
    old, new = "The function handle receives a fifth parameter: handle(", "The function run of common.py receives a sixth parameter: run(service, "
    return CHANGES[change].replace(old, new) if approach == "layer" else CHANGES[change]


def trial(job):
    model, approach, change, repetition = job
    models = "\n\n".join(json.dumps(tm) for tm in TMS.values())
    system = "\n".join(f"### {n}\n{t}" for n, t in (CODE if approach == "code" else LAYERED).items()) if approach != "view" else (SYSTEM / "views.yaml").read_text()
    prompt = f"Thing Models:\n{models}\n\nCurrent system:\n\n{system}\n\nChange: {wording(approach, change)}"
    attempts, cost = [], 0
    while not attempts or (attempts[-1]["errors"] and len(attempts) <= REPAIRS):
        if attempts:
            prompt += f"\n\nYour attempt:\n{attempts[-1]['text']}\n\nIt is not valid. Errors:\n- " + "\n- ".join(attempts[-1]["errors"]) + "\n\nWrite again all the files or views that change."
        text, price = ask(model, {"code": BRIEF + SAFE + CODE_REPLY, "layer": LAYER + CODE_REPLY, "view": FULL + VIEW_REPLY}[approach], prompt, whole=approach != "view")
        cost += price
        try:
            changed = read_code(text) if approach != "view" else yaml.safe_load(text)
            if not changed or not isinstance(changed, dict):
                raise ValueError("the reply does not have the requested format")
            result = assess_code(changed, change, approach) if approach != "view" else assess_views(changed, change)
        except (ValueError, yaml.YAMLError) as error:
            result = {"errors": [str(error)[:300]], "problems": {"all": "format"}, "files": 0, "lines": 0}
        attempts.append({"text": text, **result})
    return {"model": model, "approach": approach, "change": change, "repetition": repetition, "attempts": attempts, "cost": cost}


if __name__ == "__main__":
    if sys.argv[1] == "report":
        rows = [json.loads(line) for path in sorted(HERE.glob("evolution-*.jsonl")) for line in path.open()]
        print(f"{len(rows)} trials, {sum(r['cost'] for r in rows):.2f} USD (list price)\n\n{'change':10}{'approach':11}{'model':19}{'right services':>16}{'lines':>16}{'files':>12}{'attempts':>10}{'USD':>7}")
        for change in CHANGES:
            if (SYSTEM / f"templates-{change}").exists():
                g = assess_generator(change)
                print(f"{change:10}{'generator':11}{'(by hand)':19}{12 - len(g['problems']):16}{g['lines']:16}{g['files']:12}")
            for approach in ("view", "code", "layer"):
                for model in sorted({r["model"] for r in rows}):
                    g = [r for r in rows if (r["change"], r["approach"], r["model"]) == (change, approach, model)]
                    if g:
                        last = [r["attempts"][-1] for r in g]
                        def show(values):
                            return " ".join(map(str, values))
                        print(f"{change:10}{approach:11}{model:19}{show(12 - len(a['problems']) if 'all' not in a['problems'] else 0 for a in last):>16}{show(a['lines'] for a in last):>16}{show(a['files'] for a in last):>12}{show(len(r['attempts']) for r in g):>10}{sum(r['cost'] for r in g) / len(g):7.3f}")
        print("\nProblems:")
        for r in rows:
            if r["attempts"][-1]["problems"]:
                print(" ", r["change"], r["approach"], r["model"], r["attempts"][-1]["problems"])
        sys.exit()
    model = sys.argv[1]
    path = HERE / f"evolution-{model}.jsonl"
    done = {(r["approach"], r["change"], r["repetition"]) for r in map(json.loads, path.open())} if path.exists() else set()
    jobs = [(model, a, c, r) for r in range(REPETITIONS) for c in CHANGES for a in ("code", "view", "layer")
            if (a, c, r) not in done and not (a == "view" and (SYSTEM / f"templates-{c}").exists())]
    failed = 0
    with ThreadPoolExecutor(9) as pool, path.open("a") as out:
        for future in as_completed([pool.submit(trial, job) for job in jobs]):
            try:
                out.write(json.dumps(future.result()) + "\n")
                out.flush()
            except Exception as error:
                failed += 1
                print("failed:", repr(error)[:300])
    print(model, len(jobs) - failed, "trials,", failed, "failed")

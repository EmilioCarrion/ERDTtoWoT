"""Experiment 6: does the LLM notice what a description does not say? Usage: gaps.py <model>"""
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed

import yaml

from cycle import ERDT, REPAIRS, REPETITIONS
from cycle_bench import HERE, NEW
from erdt_check import parse
from run import ask
from scenarios import GAPS, with_gap

DECISIONS = ["event", "computation", "cardinality", "access", "history", "update", "contradiction", "other"]
QUESTIONS = ERDT.replace("Reply only with the YAML", f"""A domain expert will review the model. If the description does not determine a decision that the model needs, or contradicts itself, make a provisional decision and add a question for the expert in a last section called questions. Ask only what the description really leaves open. If nothing is open, leave the list empty.

questions:
  - about: Drone.altitude   # Entity, Entity.element, or name of the relationship
    decision: history       # {', '.join(DECISIONS)}
    question: "Do you need the past values of the altitude?"

Reply only with the YAML""")
assert QUESTIONS != ERDT


def assess(text, asks):
    questions = []
    if asks:
        try:
            model = yaml.safe_load(text)
            questions = model.pop("questions", None) or []
            assert all(isinstance(q, dict) and q.get("decision") in DECISIONS and q.get("about") for q in questions)
            text = yaml.safe_dump(model, sort_keys=False)
        except (yaml.YAMLError, AttributeError, AssertionError, TypeError):
            return {"errors": ["the text must be a YAML map, and each question must have about, decision (one of the list), and question"], "questions": []}
    return {"errors": parse(text)[1], "questions": questions}


def noticed(questions, gap, model):
    """Questions about the gap: they name one of its elements and one of its decisions."""
    _, elements, decisions = GAPS[gap]
    if "relationship" in elements:
        elements = elements | {r.lower() for r in model["relationships"]}
    return [q for q in questions if q["decision"] in decisions | {"contradiction"} and elements & set(re.findall(r"\w+", str(q["about"]).lower()))]


def trial(model, condition, gap, repetition):
    asks = condition == "questions"
    task = "Description:\n" + (with_gap(gap) if len(gap) == 2 else NEW[gap[0]]["text"])
    attempts, cost = [], 0
    while not attempts or (attempts[-1]["errors"] and len(attempts) <= REPAIRS):
        prompt = task + "".join(f"\n\nYour attempt:\n{a['text']}\n\nIt is not valid. Errors:\n- " + "\n- ".join(a["errors"]) for a in attempts) + ("\n\nWrite the corrected version." if attempts else "")
        text, price = ask(model, QUESTIONS if asks else ERDT, prompt)
        cost += price
        attempts.append({"text": text, **assess(text, asks)})
    return {"model": model, "condition": condition, "gap": list(gap), "repetition": repetition, "attempts": attempts, "cost": cost}


if __name__ == "__main__":
    model = sys.argv[1]
    path = HERE / f"gaps-{model}.jsonl"
    done = {(r["condition"], tuple(r["gap"]), r["repetition"]) for r in map(json.loads, path.open())} if path.exists() else set()
    jobs = [j for r in range(REPETITIONS) for c, gaps in (("plain", list(GAPS)), ("questions", [*GAPS, *((n,) for n in NEW)])) for g in gaps if (j := (c, g, r)) not in done]
    failed = 0
    with ThreadPoolExecutor(12) as pool, path.open("a") as out:
        for future in as_completed([pool.submit(trial, model, *j) for j in jobs]):
            try:
                out.write(json.dumps(future.result()) + "\n")
                out.flush()
            except Exception as error:
                failed += 1
                print("failed:", repr(error)[:300])
    print(model, len(jobs) - failed, "trials,", failed, "failed")

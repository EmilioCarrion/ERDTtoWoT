"""Experiment 7. Usage: forms.py calibrate | forms.py <model>"""
import ast
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed

from cycle import ERDT, REPAIRS, REPETITIONS
from cycle_bench import HERE, NEW
from erdt_check import parse
from erdt_tests.validation.wot_validator import validate_wot_thing_model
from run import ask
from scenarios import GAPS, with_gap

JUDGE = "claude-sonnet-5-6"
CODE = """You develop Digital Twins in Python. You write one module (standard library only) with the complete logic of the twin, without the connections to devices or databases.

- One class for each entity, with its attributes and their types. Keep the past values of an attribute only if they are also needed.
- One method for each value that somebody consults. The rest of the data must be private. Values that are obtained from other data are computed.
- One method for each message that arrives from the real world or each change that somebody makes. It updates the state.
- When a condition is met, the twin sends an order or a notice to the real world, by calling the function send(target, order).
- The relationships between entities, with their cardinality, and the methods that change them.

Implement only what the description requires. Create a method to consult a value only if the description says that somebody consults it, and a method to change it only if something modifies it. Use the names of entities and attributes given in the description, if there are any."""
DITTO = """You develop Digital Twins on Eclipse Ditto. You write the Thing Models (W3C Web of Things, version 1.1) of the entities and their access policy.

- One Thing Model for each entity, with "@context", "@type": "tm:ThingModel", "title", and:
  - properties: the attributes, with their type. In the description of each one, say if its past values are also needed, or how it is computed if it is obtained from other data.
  - actions: the messages from the real world and the changes that somebody makes, which modify the state. Each one has its input.
  - events: the orders and notices that the twin sends to the real world. The description of each one states its condition.
  - links: the relationships with other entities, with "rel" and "href". Their cardinality is stated in a property.
- Each property and action has "forms": [{"href": "..."}].
- policy: for each entity, the properties that can be consulted and by whom, and the ones that nobody can read.

Model only what the description requires. Allow a value to be consulted only if the description says that somebody consults it, and create an action to change it only if something modifies it. Use the names of entities and attributes given in the description, if there are any.

Format: {"thingModels": {"<entity>": {...}}, "policy": {"<entity>": {...}}}"""
FORMS = {"erdt": (ERDT[:ERDT.index("\n\nReply only")], "the YAML of the model"), "code": (CODE, "the Python module"), "ditto": (DITTO, "the JSON")}
ASK = """

A domain expert will review the result. If the description does not determine something that you need, or contradicts itself, make a provisional decision and add a question for the expert. Ask only what the description really leaves open.

Reply with {0}, without explanations. After it, write a line with the word QUESTIONS and one question per line, starting with "- ". If nothing is open, write no questions."""
ONLY = "\n\nReply only with {0}, without explanations."
READER = """You review the design of a Digital Twin before it is put into operation. You receive only the design, written by another person from the description of a domain expert that you have not seen. Write the five questions that you would ask the domain expert to make sure that nothing necessary is missing, undefined, or wrong. Reply only with the five questions, one per line, starting with "- "."""
JUDGING = """You receive a point that a description leaves open or contradicts, and a numbered list of questions. Say which questions ask, at least in part, about that same point, so that their answer would resolve it. A question on the same element but on another aspect does not count. Reply only with a JSON list of numbers, such as [2] or []."""
POINTS = {
    ("greenhouse", "rule"): "Above which temperature (temperature of the Greenhouse) the roof has to be opened: the text only says 'too high'.",
    ("greenhouse", "decision"): "The cardinality between crop beds (CropBed) and greenhouses: whether a bed belongs to one or several greenhouses, or a greenhouse has one or several beds.",
    ("greenhouse", "decision 2"): "Whether anybody consults the humidity of the Greenhouse (its current value or its past values).",
    ("hospital", "rule"): "With which values of the heart rate and the oxygen a patient is stable.",
    ("hospital", "decision"): "Whether the name of the Patient can be consulted through the twin, or who can do it.",
    ("hospital", "contradiction"): "Whether the past values of the oxygen of the Patient are kept: the text says that they are not, but also that the doctors review the oxygen of the previous night.",
    ("parking", "rule"): "When a car park is 'almost full' (how many free spaces or which percentage), to switch on the sign.",
    ("parking", "decision"): "Who or what tells the twin that the state of a Charger has changed, or whether it can be changed.",
    ("parking", "contradiction"): "Whether the app shows, or what it shows, when a Charger is broken: the text says that the app shows the state and also that it must never show that a charger is broken.",
    ("windfarm", "rule"): "From which wind speed a Turbine has to be stopped: the text only says 'too much wind'.",
    ("windfarm", "decision"): "The cardinality between technicians and turbines: whether a technician can be in charge of several turbines, or a turbine can have several technicians.",
    ("windfarm", "contradiction"): "Whether the position of the Turbine can be consulted: the text says that it is not consulted and also that the engineers consult it on their phones.",
    ("museum", "rule"): "With which values of humidity and light a Room is at risk.",
    ("museum", "decision"): "How the twin knows that a Painting has been moved to another room, or whether the room of a painting can change.",
    ("museum", "contradiction"): "From which humidity the air conditioning has to start: the text says when it leaves the range from 40 to 60, and also that it must not start until 70.",
}
assert set(POINTS) == set(GAPS)


def errors_of(form, text):
    if form == "erdt":
        return parse(text)[1]
    try:
        if form == "code":
            tree = ast.parse(text)
            return [] if any(isinstance(n, ast.ClassDef) for n in tree.body) else ["the module has no classes"]
        data = json.loads(text)
        models = data["thingModels"]
        assert models and isinstance(data["policy"], dict)
        return [f"{name}: {p}" for name, tm in models.items() for ok, problems in [validate_wot_thing_model(tm)] if not ok for p in problems][:5]
    except (SyntaxError, ValueError, KeyError, AssertionError, AttributeError, TypeError) as error:
        return [f"{type(error).__name__}: {error}"[:300]]


def split(reply):
    """Return the result and the questions."""
    body, _, tail = re.sub(r"^```\w*\s*$", "", reply, flags=re.M).partition("\nQUESTIONS")
    return body.strip(), questions_in(tail)


def questions_in(text):
    return [line.strip()[2:].strip() for line in text.splitlines() if line.strip().startswith("- ")]


def judge(gap, questions):
    if not questions:
        return [], 0
    text, cost = ask(JUDGE, JUDGING, f"Point: {POINTS[gap]}\n\nQuestions:\n" + "\n".join(f"{n}. {q}" for n, q in enumerate(questions, 1)))
    return [n for n in json.loads(re.search(r"\[[\d,\s]*\]", text).group(0)) if 1 <= n <= len(questions)], cost


def trial(model, condition, form, gap, repetition):
    guide, what = FORMS[form]
    system = guide + (ASK if condition == "author" else ONLY).format(what)
    task = "Description:\n" + (with_gap(gap) if len(gap) == 2 else NEW[gap[0]]["text"])
    attempts, cost = [], 0
    while not attempts or (attempts[-1]["errors"] and len(attempts) <= REPAIRS):
        prompt = task + "".join(f"\n\nYour attempt:\n{a['text']}\n\nIt is not valid. Errors:\n- " + "\n- ".join(a["errors"]) for a in attempts) + ("\n\nWrite the corrected version, in the same format." if attempts else "")
        reply, price = ask(model, system, prompt, whole=True)
        text, questions = split(reply)
        cost += price
        attempts.append({"text": text, "questions": questions, "errors": errors_of(form, text)})
    questions = attempts[-1]["questions"]
    if condition == "reader":
        reply, price = ask(model, READER, "Design:\n" + attempts[-1]["text"], whole=True)
        questions, cost = questions_in(reply), cost + price
    hits, price = judge(gap, questions) if len(gap) == 2 else ([], 0)
    return {"model": model, "condition": condition, "form": form, "gap": list(gap), "repetition": repetition, "attempts": attempts, "questions": questions, "hits": hits, "cost": cost + price}


def calibrate():
    """Compare the judge with the reading of the answers of experiment 6."""
    from gaps import noticed
    import yaml
    records = [r for f in sorted(HERE.glob("gaps-*.jsonl")) for r in map(json.loads, f.open()) if r["condition"] == "questions" and len(r["gap"]) == 2]
    with ThreadPoolExecutor(24) as pool:
        judged = list(pool.map(lambda r: judge(tuple(r["gap"]), [f"[{q['about']}] {q.get('question')}" for q in r["attempts"][-1]["questions"]])[0], records))
    read = [bool(noticed(r["attempts"][-1]["questions"], tuple(r["gap"]), yaml.safe_load(r["attempts"][-1]["text"]))) for r in records]
    print("agreement:", sum(bool(j) == r for j, r in zip(judged, read)), "of", len(read), "| read", sum(read), "| judge", sum(map(bool, judged)))
    for r, j, q in zip(records, judged, read):
        if bool(j) != q:
            print(r["model"], r["gap"], "judge", j, "read", q, [x.get("question") for x in r["attempts"][-1]["questions"]])


if __name__ == "__main__":
    if sys.argv[1] == "calibrate":
        sys.exit(calibrate())
    model = sys.argv[1]
    path = HERE / f"forms-{model}.jsonl"
    done = {(r["condition"], r["form"], tuple(r["gap"]), r["repetition"]) for r in map(json.loads, path.open())} if path.exists() else set()
    jobs = [j for r in range(REPETITIONS) for c, gaps in (("author", [*GAPS, *((n,) for n in NEW)]), ("reader", list(GAPS))) for g in gaps for f in FORMS if (j := (c, f, g, r)) not in done]
    if len(sys.argv) > 2:
        jobs = jobs[:int(sys.argv[2])]
    failed = 0
    with ThreadPoolExecutor(12) as pool, path.open("a") as out:
        for future in as_completed([pool.submit(trial, model, *j) for j in jobs]):
            try:
                out.write(json.dumps(future.result()) + "\n")
                out.flush()
            except Exception as error:
                failed += 1
                print("failed:", repr(error)[:300], flush=True)
    print(model, len(jobs) - failed, "trials,", failed, "failed")

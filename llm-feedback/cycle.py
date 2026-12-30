import json
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed

import yaml

from cycle_bench import HERE, LOGIC, NEW, SCENARIOS, EVENTS, assess_logic, assess_model, assess_service
from erdt_check import parse, thing_models
from run import FULL, RULES, ask

REPETITIONS, REPAIRS = 3, 3
ERDT = """You model Digital Twins with ERDT, an extension of the Entity-Relationship model, written in YAML.

- entities: each one has attributes, interfaces, incoming_events, and outgoing_events (all optional).
- attributes: type is String, Number, Boolean, or Coordinate. kind is regular (only the current value matters), historical (its past values are also needed), or derived (obtained from other data; its computation is declared in natural language and it is never updated).
- interfaces: the attributes are only accessible through them.
  - type query: returns an attribute. It is called get_ followed by the name of the attribute, or get_<attribute>_history to return the past values of a historical attribute.
  - type update: modifies the attributes in its parameters. Attributes that arrive together share one interface.
  - type relationship: creates or changes the relationship named in its property relationship.
  - type analytical: executes a computation.
- incoming_events: messages from the real world. Each one uses an update or relationship interface of the entity.
- outgoing_events: messages from the twin to the real world. Each one is emitted by the interface whose execution can make its condition true. The condition is declared in natural language.
- relationships: the cardinality of each entity is one or many. "Truck: many, Driver: one" means that a truck has one driver and a driver can have many trucks.

Model only what the description requires. Create a query interface only if the description says that somebody consults that value, and an update interface only if something modifies the value. Use the names of entities and attributes given in the description, if there are any.

Example:

entities:
  Drone:
    attributes:
      model_name: {type: String, kind: regular}
      altitude: {type: Number, kind: historical}
      too_high: {type: Boolean, kind: derived, computation: "True when the altitude is above 120 metres."}
    interfaces:
      get_model_name: {type: query}
      get_altitude: {type: query}
      get_altitude_history: {type: query}
      set_altitude: {type: update, parameters: [altitude]}
      assign_pilot: {type: relationship, relationship: flown_by}
    incoming_events:
      altitude_measured: {interface: set_altitude, source: "Altimeter"}
      pilot_changed: {interface: assign_pilot, source: "Planning system"}
    outgoing_events:
      descend: {interface: set_altitude, condition: "The altitude goes above 120 metres, having been at 120 or below before the update.", target: "Drone"}
  Pilot:
    attributes:
      name: {type: String, kind: regular}
relationships:
  flown_by: {entities: {Drone: many, Pilot: one}}

Reply only with the YAML of the model, without explanations."""
LOGIC_SYSTEM = """You complete the logic that a model of a Digital Twin declares in natural language. Reply only with one Python function (standard library only), without explanations.

For the condition of an outgoing event:
def should_emit(before, after) -> bool
It is called after each update of the entity. before and after are dictionaries with the values of its attributes before and after the update.

For a derived attribute:
def compute(entity, related)
entity is a dictionary with the values of the attributes. related is a dictionary from the name of each relationship to the list of the related entities, as dictionaries. It returns the value, or None if it cannot be known.

An attribute whose value has not been received yet is not in the dictionary. Without the necessary values, an event is not emitted."""


def repair(model, system, task, assess, first=None):
    """Return the attempts and the cost. The LLM only receives the errors of the validation."""
    attempts, cost = [first] if first else [], 0
    while not attempts or (attempts[-1]["errors"] and len(attempts) <= REPAIRS):
        prompt = task + "".join(f"\n\nYour attempt:\n{a['text']}\n\nIt is not valid. Errors:\n- " + "\n- ".join(a["errors"]) for a in attempts) + ("\n\nWrite the corrected version." if attempts else "")
        text, price = ask(model, system, prompt)
        cost += price
        attempts.append({"text": text, **assess(text)})
    return attempts, cost


def modelling(model, name, repetition):
    attempts, cost = repair(model, ERDT, "Description:\n" + SCENARIOS[name]["text"], lambda text: assess_model(text, name))
    record = {"experiment": "modelling", "model": model, "task": name, "repetition": repetition, "attempts": attempts, "services": []}
    if name in NEW and not attempts[-1]["errors"]:
        proposed = yaml.safe_load(attempts[-1]["text"])
        tms = "\n\n".join(json.dumps(tm) for tm in thing_models(parse(attempts[-1]["text"])[0]).values())
        for number, need in enumerate(NEW[name]["needs"]):
            views, price = repair(model, FULL + RULES, f"Thing Models:\n{tms}\n\nNeed: {need[0]}\nThe view has no parameters.", lambda text: assess_service(text, proposed, name, number))
            cost += price
            record["services"].append(views)
    return record | {"cost": cost}


def logic(model, task, repetition):
    name, entity, element = task
    spec = {k: v for k, v in NEW[name]["model"]["entities"][entity].items() if k == "attributes"}
    prompt = (f"Entity {entity}:\n{yaml.safe_dump(spec, sort_keys=False)}\nRelationships of the model:\n{yaml.safe_dump(NEW[name]['model']['relationships'], sort_keys=False)}\n"
              + (f"Attributes of Turbine: {json.dumps(NEW[name]['model']['entities']['Turbine']['attributes'])}\n" if entity == "Farm" else "")
              + (f"Outgoing event {element}. Condition: " if task in EVENTS else f"Derived attribute {element}. Computation: ") + LOGIC[task])
    attempts, cost = repair(model, LOGIC_SYSTEM, prompt, lambda text: assess_logic(text, task))
    return {"experiment": "logic", "model": model, "task": "/".join(task), "repetition": repetition, "attempts": attempts, "cost": cost}


if __name__ == "__main__":
    model = sys.argv[1]
    path = HERE / f"cycle-{model}.jsonl"
    done = {(r["task"], r["repetition"]) for r in map(json.loads, path.open())} if path.exists() else set()
    jobs = [(f, t, r) for r in range(REPETITIONS) for f, tasks in ((modelling, SCENARIOS), (logic, LOGIC)) for t in tasks
            if ((t if isinstance(t, str) else "/".join(t)), r) not in done]
    failed = 0
    with ThreadPoolExecutor(12) as pool, path.open("a") as out:
        for future in as_completed([pool.submit(f, model, t, r) for f, t, r in jobs]):
            try:
                out.write(json.dumps(future.result()) + "\n")
                out.flush()
            except Exception as error:
                failed += 1
                print("failed:", repr(error)[:300])
    print(model, len(jobs) - failed, "trials,", failed, "failed")

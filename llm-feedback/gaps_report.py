"""Results of experiment 6. With --read, also prints the questions and the invented rules to be read by a person."""
import glob
import json
import re
import sys
from collections import Counter

import yaml

from cycle_bench import HERE, NEW
from gaps import noticed
from scenarios import GAPS, with_gap

records = [json.loads(line) for f in sorted(glob.glob(str(HERE / "gaps-*.jsonl"))) for line in open(f)]


def figures(r):
    """Figures in the declared rules of the model that are not in the text."""
    model = yaml.safe_load(r["attempts"][-1]["text"])
    rules = [str(s.get("condition") or s.get("computation") or "") for e in model["entities"].values() for k in ("outgoing_events", "attributes") for s in (e.get(k) or {}).values()]
    return sorted(set(re.findall(r"\d+(?:\.\d+)?", " ".join(rules))) - set(re.findall(r"\d+(?:\.\d+)?", with_gap(tuple(r["gap"])))))


NOTICE = r"contradict|conflict|assum|says both|to be defined|yet to define|not given|not specif|no threshold|and also that"


def warns(r):
    """In plain, the model itself (in a comment or in a rule) says that something is open. Checked by reading all of them."""
    return bool(re.search(NOTICE, r["attempts"][-1]["text"], re.I))


for model in [*sorted({r["model"] for r in records}), None]:
    chosen = [r for r in records if model in (None, r["model"])]
    print(f"\n{model or 'ALL'}: {len(chosen)} trials, valid at first {sum(not r['attempts'][0]['errors'] for r in chosen)}, at the end {sum(not r['attempts'][-1]['errors'] for r in chosen)}")
    found, total, other, other_control, controls = Counter(), Counter(), 0, 0, 0
    missed = Counter()
    for r in chosen:
        last = r["attempts"][-1]
        if r["condition"] == "plain" or last["errors"]:
            continue
        if len(r["gap"]) == 1:
            controls += 1
            other_control += len(last["questions"])
            continue
        gap = tuple(r["gap"])
        kind = gap[1].split()[0]
        hit = noticed(last["questions"], gap, yaml.safe_load(last["text"]))
        total[kind] += 1
        found[kind] += bool(hit)
        other += len(last["questions"]) - len(hit)
        if not hit:
            missed[gap] += 1
    print("  gaps with a question:", {k: f"{found[k]}/{total[k]}" for k in total}, f"= {sum(found.values())}/{sum(total.values())};",
          f"other questions per text: {other / max(1, sum(total.values())):.2f} with a gap, {other_control / max(1, controls):.2f} control")
    print("  missed:", dict(missed))
    plain = [r for r in chosen if r["condition"] == "plain"]
    print("  plain, warnings:", dict(Counter(r["gap"][1].split()[0] for r in plain if warns(r))), f"= {sum(map(warns, plain))}/{len(plain)}; valid at the end {sum(not r['attempts'][-1]['errors'] for r in plain)}")
    exposed = [r for r in plain if r["gap"] == ["hospital", "decision"]]
    print("  plain, name of the patient exposed:", sum("get_name:" in r["attempts"][-1]["text"] for r in exposed), "of", len(exposed))
    plain = [r for r in plain if r["gap"][1] == "rule"]
    print(f"  plain, missing rule: {sum(bool(figures(r)) for r in plain)}/{len(plain)} with invented figures", Counter(str((r["gap"][0], figures(r))) for r in plain))
print("\ncost", round(sum(r["cost"] for r in records), 2))
if "--read" in sys.argv:
    for r in sorted(records, key=lambda r: (r["gap"], r["model"])):
        if r["condition"] == "questions":
            hit = noticed(r["attempts"][-1]["questions"], tuple(r["gap"]), yaml.safe_load(r["attempts"][-1]["text"])) if len(r["gap"]) == 2 else []
            print("\n", r["gap"], r["model"][7:13])
            for q in r["attempts"][-1]["questions"]:
                print("   ", "*" if q in hit else "-", q["about"], q["decision"], "|", q.get("question"))

import json
from collections import Counter
from pathlib import Path

from bench import NEEDS

rows = [json.loads(line) for path in sorted(Path(__file__).parent.glob("results-*.jsonl")) for line in path.open()]
answerable = {n[0] for n in NEEDS if n[4]}
print(f"{len(rows)} trials, {sum(r['cost'] for r in rows):.2f} USD (list price)\n")
for title, group in (("Needs with an answer", True), ("Needs without an answer (correct = declined)", False)):
    print(f"{title}\n{'model':20}{'doc':7}{'n':>4} | " + " | ".join(f"{c:^15}" for c in ("none", "flag", "errors")) + "\n" + " " * 34 + "valid correct |" * 3)
    for model in sorted({r["model"] for r in rows}):
        for doc in ("short", "full"):
            g = [r for r in rows if r["model"] == model and r["doc"] == doc and (r["need"] in answerable) == group]
            cells = [f"{sum(r[c][-1]['valid'] is True for r in g):5} {sum(r[c][-1]['correct'] for r in g):7}  " for c in ("none", "flag", "errors")]
            print(f"{model:20}{doc:7}{len(g):4} | " + "| ".join(cells))
    print()
bad = [r for r in rows if r["none"][0]["valid"] is False]
print(f"First attempts that are not valid: {len(bad)}")
for c in ("flag", "errors"):
    print(f"  {c}: repaired and correct {sum(r[c][-1]['correct'] for r in bad)}; attempts used {dict(sorted(Counter(len(r[c]) - 1 for r in bad).items()))}")
print("Valid but not correct at the end (errors):", Counter((r["model"], r["doc"], r["need"]) for r in rows if r["errors"][-1]["valid"] and not r["errors"][-1]["correct"]))
print("Declined although there is an answer (errors):", Counter((r["model"], r["doc"], r["need"]) for r in rows if r["errors"][-1]["declined"] and not r["errors"][-1]["correct"]))
print("Rejected by the checker although it runs correctly:", Counter(e for r in rows for e in r["none"][0]["errors"] if r["none"][0].get("runs_correctly")))
print("First errors:", Counter(e[:110] for r in bad for e in r["none"][0]["errors"]).most_common(15))
print("Extra permissions at the end (errors):", sum(bool(r["errors"][-1].get("extra_permissions")) for r in rows))

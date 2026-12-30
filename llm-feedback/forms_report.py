"""Results of experiment 7."""
import glob
import json
import statistics
import sys
from collections import defaultdict

from cycle_bench import HERE

records = [json.loads(line) for f in sorted(glob.glob(str(HERE / "forms-*.jsonl"))) for line in open(f)]
KINDS = ("rule", "contradiction", "decision")
for condition in ("author", "reader"):
    print(f"\n{condition}: gaps with a question")
    print(f"{'model':20}{'form':8}{'n':>5}{'rule':>9}{'contrad.':>10}{'decision':>10}{'total':>14}{'other q.':>10}{'control q.':>11}{'lines':>7}{'invalid':>9}")
    for model in [None, *sorted({r["model"] for r in records})]:
        for form in ("erdt", "code", "ditto"):
            rows = [r for r in records if r["condition"] == condition and r["form"] == form and model in (None, r["model"])]
            gaps, control = [r for r in rows if len(r["gap"]) == 2], [r for r in rows if len(r["gap"]) == 1]
            if not gaps:
                continue
            by = defaultdict(list)
            for r in gaps:
                by[r["gap"][1].split()[0]].append(bool(r["hits"]))
            total = sum(map(sum, by.values()))
            print(f"{model or 'all':20}{form:8}{len(gaps):5}" + "".join(f"{f'{sum(by[k])}/{len(by[k])}':>{w}}" for k, w in zip(KINDS, (9, 10, 10))) + f"{f'{total} ({total / len(gaps):.0%})':>14}"
                  + f"{statistics.mean(len(r['questions']) - len(r['hits']) for r in gaps):10.2f}" + (f"{statistics.mean(len(r['questions']) for r in control):11.2f}" if control else " " * 11)
                  + f"{statistics.median(sum(bool(x.strip()) for x in r['attempts'][-1]['text'].splitlines()) for r in gaps):7.0f}{sum(bool(r['attempts'][-1]['errors']) for r in rows):9}")
print("\nby gap (of 9): author erdt/code/ditto | reader erdt/code/ditto")
for gap in sorted({tuple(r["gap"]) for r in records if len(r["gap"]) == 2}):
    print(f"{' '.join(gap):28}", " | ".join("/".join(str(sum(bool(r["hits"]) for r in records if (r["condition"], r["form"], tuple(r["gap"])) == (c, f, gap))) for f in ("erdt", "code", "ditto")) for c in ("author", "reader")))
print("\ntrials", len(records), "cost", round(sum(r["cost"] for r in records), 2))

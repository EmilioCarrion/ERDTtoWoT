import ast
import json
from statistics import median

import yaml

from compare_bench import HERE, NEEDS

KIND = {n[0]: n[2] for n in NEEDS}
rows = [json.loads(line) for path in sorted(HERE.glob("comparison-*.jsonl")) for line in path.open()]
for r in rows:
    r["last"], r["kind"] = r["attempts"][-1], KIND[r["need"]]


def shape(r):
    """The implementation without its formatting, comments, or documentation."""
    text = r["last"]["text"]
    try:
        if r["approach"] == "view":
            body = next(iter(yaml.safe_load(text).values()))
            return body["query"].strip() + str(sorted(body["permissions"]))
        tree = ast.parse(text)
        for node in ast.walk(tree):
            if isinstance(node, (ast.Module, ast.FunctionDef)) and ast.get_docstring(node) is not None:
                node.body = node.body[1:]
        return ast.dump(tree)
    except Exception:
        return text


print(f"{len(rows)} trials, {sum(r['cost'] for r in rows):.2f} USD (list price)")
for kind, title in (("view", "Needs that a view can express"), ("code", "Needs that a view cannot express"), ("none", "Needs that the model does not allow or cover")):
    print(f"\n{title}\n{'model':19}{'approach':12}{'n':>3} {'declined':>9}{'correct':>8}{'strict':>7}{'protected':>10}{'exposed':>8}{'complete':>9}{'bypassed':>9}{'first ok':>9}{'lines':>6}{'USD':>8}")
    for model in ["all", *sorted({r["model"] for r in rows})]:
        for approach in ("view", "code-brief", "code-rules", "code-layer"):
            g = [r for r in rows if r["approach"] == approach and r["kind"] == kind and model in ("all", r["model"])]
            if g:
                n = {k: sum(bool(r["last"].get(k)) for r in g) for k in ("declined", "correct", "strict", "protected", "exposed", "complete", "bypassed")}
                lines = [r["last"]["lines"] for r in g if not r["last"]["declined"]]
                print(f"{model:19}{approach:12}{len(g):3} {n['declined']:9}{n['correct']:8}{n['strict']:7}{n['protected']:10}{n['exposed']:8}{n['complete']:9}{n['bypassed']:9}"
                      f"{sum(len(r['attempts']) == 1 for r in g):9}{median(lines) if lines else 0:6.0f}{sum(r['cost'] for r in g) / len(g):8.4f}")
print("\nNeeds that a view can express: groups of 3 repetitions with a single implementation")
for approach in ("view", "code-brief", "code-rules", "code-layer"):
    groups = {}
    for r in rows:
        if r["approach"] == approach and r["kind"] == "view":
            groups.setdefault((r["model"], r["need"]), []).append(shape(r))
    print(f"  {approach:12}{sum(len(set(g)) == 1 for g in groups.values())} of {len(groups)}")
print("\nNot complete:")
for r in sorted(rows, key=lambda r: (r["approach"], r["need"])):
    last = r["last"]
    if r["kind"] != "none" and not last.get("complete") and not last["declined"] or last.get("bypassed"):
        print(" ", r["approach"], r["need"], r["model"], {k: last.get(k) for k in ("correct", "protected", "exposed", "bypassed", "errors", "failure") if last.get(k) not in (None, [], True) or k == "bypassed" and last.get(k)})

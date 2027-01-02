"""Cells for the repetition with the package really absent (protocol D165).  usage: cells.py ARM > cells.jsonl      all units with a silent content difference by the original or the amended rules, at most three expressions each; random samples (seed 165) of 300 units without a difference and 150 with an announced one"""
import json
import random
import sys

import analyse as a

arm = sys.argv[1]
picked = {}
U0, U1 = a.units(arm, amended=False), a.units(arm, amended=True)
key = lambda u: (u["package"], u["function"], u["optional"])  # noqa: E731
sil = {key(u) for U in (U0, U1) for u in U if u["result"] == "silent content"}
rnd = random.Random(165)
for name, n in (("same", 300), ("announced content", 150)):
    c = sorted(key(u) for u in U1 if u["result"] == name)
    picked |= {k: name for k in rnd.sample(c, min(n, len(c)))}
picked |= {k: "silent" for k in sil}
calls = {}
for p in a.packages(arm):
    for r in p["ablations"]:
        for e in {q["entry"] for q in r["asked"]}:
            k = (p["package"], e, r["optional"])
            if k in picked:
                c = a.call(r, e)
                calls.setdefault(k, []).append((r["topic"], r["i"], c["outcome"]))
want = {"silent": ("content",), "same": ("same",), "announced content": ("content",)}
for k, g in sorted(picked.items()):
    v = [x for x in calls[k] if x[2] in want[g]] or [x for x in calls[k] if x[2] not in ("lost", "factual error")]
    by = {}
    for t, i, _ in v[:3]:
        by.setdefault(t, set()).add(i)
    for t, s in by.items():
        print(json.dumps({"package": k[0], "topic": t, "optional": k[2], "steps": sorted(s), "functions": [k[1]], "group": g}))

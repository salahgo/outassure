"""Audit of the three island tests: step-level outcomes, unjudged certificates, and the time of the analysis.
usage: audit.py   (reads the recorded runs; the certificates of tests 1 and 2 were made by the code versions frozen at that time, so only the
final version, which made the certificates of test 3, is re-evaluated here)"""
import json
import statistics as S
import sys
import time
from pathlib import Path

from island_study import *  # noqa: E402,F401,F403

ix = cran.index()
inst = {p.name for p in (W / "lib").iterdir() if (p / "DESCRIPTION").exists()}
M, G, X = meta(inst)
rows = [json.loads(l) for l in open(RES0 / "test3.jsonl")]
tot = dict.fromkeys(("steps", "certified", "certified_output", "unjudged", "partly", "judged", "wrong", "lines_unjudged"), 0)
ms, agree = [], 0
for r in rows:
    P = cran.Pkg(ix, r["package"], inst)
    g, early, _ = run(P, r["topic"], "guarded")
    t0 = time.perf_counter()
    ok = islands.certify(g, P.all - P.hard, M, G, X, early, P.all)
    ms.append(1000 * (time.perf_counter() - t0))
    agree += sum(ok) == r["ok"]
    t = truth(P, r["topic"], REPS + (MORE if r["n_wrong"] else 0))
    for i, (lines, stable, err) in enumerate(t):
        tot["steps"] += 1
        if not ok[i]:
            continue
        tot["certified"] += 1
        if not lines and not g[i].out:
            tot["judged"] += 1
            continue
        tot["certified_output"] += 1
        if stable is None:
            tot["unjudged"] += 1
            tot["lines_unjudged"] += len(lines)
        else:
            tot["judged"] += 1
            tot["partly"] += len(stable) < len(lines)
            if len(lines) != len(g[i].out) or any(lines[j] != g[i].out[j] for j in stable):
                tot["wrong"] += 1
                print("WRONG", r["package"], r["topic"], "step", i + 1, "of", len(t), "\n  certified:", g[i].out[:4], "\n  complete: ", lines[:4])
                print("  names", sorted(g[i].names)[:12], "classes", g[i].classes, "refused steps", [(s.index, sorted(s.attempted)) for s in g if s.refused])
print(tot, "same certificates as recorded:", agree, "of", len(rows))
print("analysis ms: median %.1f, 95 %% %.1f, max %.0f" % (S.median(ms), sorted(ms)[int(.95 * len(ms))], max(ms)))
json.dump({**tot, "agree": agree, "scripts": len(rows), "ms_median": S.median(ms), "ms_p95": sorted(ms)[int(.95 * len(ms))]}, open(RES0 / "audit.json", "w"), indent=1)

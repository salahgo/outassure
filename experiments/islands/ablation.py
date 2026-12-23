"""What each part of the frame buys (post hoc, D144): coverage and wrong certificates on all recorded scripts of the four CRAN samples.
No new package is drawn; the scripts were used to develop or to test the analysis, so this describes the trade-off and tests nothing."""
import collections
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

from island_study import *  # noqa: E402,F401,F403
ALL = ("state", "files", "exports", "methods", "callers")
VAR = [("variables", frozenset(ALL), False), ("+ shared objects, random and graphics state", frozenset(ALL[1:]), False), ("+ files", frozenset(ALL[2:]), False), ("+ exports of absent packages", frozenset(ALL[3:]), False),
       ("+ methods of absent packages", frozenset(ALL[4:]), False), ("+ callers of such methods (final)", frozenset(), False), ("+ any printing after an absent method (strict)", frozenset(), True)]
ix = cran.index()
inst = {p.name for p in (W / "lib").iterdir() if (p / "DESCRIPTION").exists()}
M, G, X = meta(inst)
todo = []
for f in ("dev_v3", "test_v3", "test2_v3", "test3"):
    todo += [(f, r["package"], r["topic"]) for r in map(json.loads, open(RES0 / f"{f}.jsonl")) if r["judged"] and r["lines"]]


def one_(x):
    f, p, topic = x
    P = cran.Pkg(ix, p, inst)
    g, early, _ = run(P, topic, "guarded")
    t = truth(P, topic, REPS)
    n = [len(a[0]) for a in t]
    out = {"sample": f, "package": p, "topic": topic, "lines": sum(n)}

    def wrong(ok, t):
        return [i for i, (l, st, e) in enumerate(t) if ok[i] and st is not None and (len(l) != len(g[i].out) or any(l[j] != g[i].out[j] for j in st) or bool(e) != bool(g[i].error))]
    for name, off, strict in VAR:
        ok = islands.certify(g, P.all - P.hard, M, G, X, early, P.all, off, strict)
        w = wrong(ok, t)
        if w:
            t = truth(P, topic, REPS + MORE)
            w = wrong(ok, t)
        out[name] = [sum(a for a, b in zip(n, ok) if b), len(w)]
    ok = islands.certify(g, P.all - P.hard, M, G, X, early, P.all)
    pre = ok.index(False) if False in ok else len(ok)
    out["prefix"] = [sum(n[:pre]), 0]
    out["unchanged"] = [sum(a for a, x_, s in zip(n, t, g) if x_[0] == s.out), 0]
    return out


with ThreadPoolExecutor(18) as ex:
    rows = list(ex.map(one_, todo))
res = {"scripts": len(rows), "packages": len({r["package"] for r in rows}), "variants": []}
for name in ["prefix", *[v[0] for v in VAR][::-1], "unchanged"]:
    per = collections.defaultdict(list)
    for r in rows:
        per[r["package"]].append(r[name][0] / r["lines"])
    v = np.array([np.mean(x) for x in per.values()])
    b = v[np.random.default_rng(144).integers(0, len(v), (10000, len(v)))].mean(1)
    res["variants"].append({"name": name, "coverage": float(v.mean()), "lo": float(np.quantile(b, .025)), "hi": float(np.quantile(b, .975)), "wrong_scripts": sum(r[name][1] > 0 for r in rows),
                            "wrong_packages": len({r["package"] for r in rows if r[name][1]}), "certified_scripts": sum(r[name][0] > 0 for r in rows)})
    print(res["variants"][-1])
(RES0 / "ablation.json").write_text(json.dumps(res, indent=1))

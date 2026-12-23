"""Issued, correct and erroneous certified lines for every frozen analyzer and variant; witnesses of all failures (D149, post hoc, from the recorded runs).
-> results/audit149/{yield,variants,witness}.json

issued     lines of certified steps
correct    lines of certified steps that agree with the reference (all lines that are stable over the reference executions, number of lines, error status)
erroneous  lines of certified steps that do not (the whole step counts)
unchanged  lines of steps whose output is textually equal in the monitored run and in the first reference execution
Coverage: lines / printed lines of the reference per script, mean over the scripts of a package, mean over packages.
The rule `base only` is a conservative baseline that uses the same inputs: after the first refusal a step is certified only if every name in it is a function of R's base packages or a variable that was assigned
in a certified step, every observed class is one of base R's, and it neither uses files, graphics, random numbers nor reflective functions.
"""
import collections
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

import frozen_test1
import frozen_test2
from island_study import *  # noqa: F401,F403

OUT = RES0.parent / "audit149"
BASE = set((OUT / "base_names.txt").read_text().split("\n"))
BCLASS = {"numeric", "character", "integer", "logical", "function", "matrix", "array", "list", "NULL", "factor", "data.frame", "complex", "double", "call", "name", "formula", "expression", "raw", "ordered", "table", "Date", "simple.list"}
ALL = ("state", "files", "exports", "methods", "callers")
VAR = [("variables", frozenset(ALL), False), ("+ state", frozenset(ALL[1:]), False), ("+ files", frozenset(ALL[2:]), False), ("+ exports", frozenset(ALL[3:]), False), ("+ methods", frozenset(ALL[4:]), False), ("final", frozenset(), False), ("strict", frozenset(), True)]
ix = cran.index()
inst = {p.name for p in (W / "lib").iterdir() if (p / "DESCRIPTION").exists()}
M, G, X = meta(inst)


def base_only(g, early):
    known, seen, ok = set(), early, []
    for s in g:
        if s.refused:
            seen = True
        good = not s.refused if not seen else (not s.refused and s.names <= BASE | known and s.classes <= BCLASS and not (s.reads_files or s.rng or s.reflective or s.names & X or s.wide or s.byref))
        ok.append(good)
        known = known | s.assigned if good else known - s.assigned
    return ok


def events(P, topic, mod):
    key = hashlib.sha256(json.dumps(["islands4", topic, "guarded", 0]).encode()).hexdigest()[:16]
    out = P.d / "islands" / key
    st = mod.read_steps((out / "steps.txt").read_text(errors="replace"))
    with gzip.open(out / "events.gz", "rt", errors="surrogateescape") as f:
        return st, mod.locate(f, st, "/tk/out/wd")


def one_(x):
    f, s, r = x
    P, topic = cran.Pkg(ix, r["package"], inst), r["topic"]
    g, early, _ = run(P, topic, "guarded")
    absent = P.all - P.hard
    t = truth(P, topic, REPS)
    full = [None]
    n = [len(a[0]) for a in t]

    def bad(ok, t):
        return [i for i, (l, st, e) in enumerate(t) if ok[i] and st is not None and (len(l) != len(g[i].out) or any(l[j] != g[i].out[j] for j in st) or bool(e) != bool(g[i].error))]

    def judge(ok):
        w = bad(ok, t)
        if w:
            full[0] = full[0] or truth(P, topic, REPS + MORE)
            w = bad(ok, full[0])
        iss, er = sum(a for a, b in zip(n, ok) if b), sum(n[i] for i in w)
        return {"issued": iss, "erroneous": er, "correct": iss - er, "wrong_steps": len(w), "steps": sum(ok), "steps_with_output": sum(b and a > 0 for a, b in zip(n, ok))}, w
    V = {name: islands.certify(g, absent, M, G, X, early, P.all, off, strict) for name, off, strict in VAR}
    k = V["final"].index(False) if False in V["final"] else len(g)
    V["observation"] = [i < k for i in range(len(g))]
    V["base only"] = base_only(g, early)
    if s in "BC":
        mod = frozen_test1 if s == "B" else frozen_test2
        g2, e2 = events(P, topic, mod)
        V["frozen"] = mod.certify(g2, absent, M, G, X, e2)
    else:
        V["frozen"] = V["final"]
    row = {"sample": s, "package": r["package"], "topic": topic, "lines": sum(n), "steps": len(n), "unchanged": sum(a for a, x_, q in zip(n, t, g) if x_[0] == q.out),
           "unstable_steps": sum(x_[1] is None for x_ in t), "unstable_lines": sum(len(x_[0]) - len(x_[1]) if x_[1] is not None else len(x_[0]) for x_ in t), "variants": {}}
    for v, ok in V.items():
        row["variants"][v], w = judge(ok)
        if v == "frozen":
            row["reproduces_record"] = [row["variants"][v]["steps"], row["variants"][v]["issued"], len(w)] == [r["ok"], r["ok_lines"], r["n_wrong"]]
            row["wrong"] = [{"step": i + 1, "monitored": g[i].out[:6], "reference": t[i][0][:6], "monitored_error": g[i].error, "reference_error": t[i][2],
                             "files_accessed_final_analysis": g[i].reads_files} for i in w]
    return row


def main():
    todo = [(f, s, r) for f, s in (("dev_v3", "A"), ("test_v1", "B"), ("test2_v2", "C"), ("test3", "D")) for r in map(json.loads, open(RES0 / f"{f}.jsonl")) if r["judged"] and r["lines"]]
    with ProcessPoolExecutor(20) as ex:
        rows = list(ex.map(one_, todo, chunksize=4))
    (OUT / "yield_rows.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))

    def cover(sel, fn):
        per = collections.defaultdict(list)
        for r in sel:
            per[r["package"]].append(fn(r) / r["lines"])
        return np.array([np.mean(v) for v in per.values()])

    def ci(v, seed=143):
        b = v[np.random.default_rng(seed).integers(0, len(v), (10000, len(v)))].mean(1)
        return [float(v.mean()), float(np.quantile(b, .025)), float(np.quantile(b, .975))]
    res = {}
    for s in "ABCD":
        sel = [r for r in rows if r["sample"] == s]
        q = lambda v, k: (lambda r: r["variants"][v][k])  # noqa: E731
        res[s] = {"scripts": len(sel), "packages": len({r["package"] for r in sel}), "records_reproduced": sum(r["reproduces_record"] for r in sel),
                  "observation": ci(cover(sel, q("observation", "issued"))), "issued": ci(cover(sel, q("frozen", "issued"))), "correct": ci(cover(sel, q("frozen", "correct"))), "erroneous": ci(cover(sel, q("frozen", "erroneous"))),
                  "gain_issued": ci(cover(sel, q("frozen", "issued")) - cover(sel, q("observation", "issued"))), "gain_correct": ci(cover(sel, q("frozen", "correct")) - cover(sel, q("observation", "correct"))),
                  "unchanged": ci(cover(sel, lambda r: r["unchanged"])), "base_only": ci(cover(sel, q("base only", "issued"))), "base_only_wrong_scripts": sum(r["variants"]["base only"]["wrong_steps"] > 0 for r in sel),
                  "pooled": {k: sum(r["variants"][v][m] for r in sel) for k, v, m in (("observation", "observation", "issued"), ("issued", "frozen", "issued"), ("erroneous", "frozen", "erroneous"))} | {"lines": sum(r["lines"] for r in sel)},
                  "certified_steps": sum(r["variants"]["frozen"]["steps"] for r in sel), "certified_steps_with_output": sum(r["variants"]["frozen"]["steps_with_output"] for r in sel),
                  "prefix_steps_with_output": sum(r["variants"]["observation"]["steps_with_output"] for r in sel),
                  "scripts_any": sum(r["variants"]["frozen"]["issued"] > 0 for r in sel), "scripts_prefix": sum(r["variants"]["observation"]["issued"] > 0 for r in sel), "scripts_extended": sum(r["variants"]["frozen"]["issued"] > r["variants"]["observation"]["issued"] for r in sel),
                  "erroneous_lines": sum(r["variants"]["frozen"]["erroneous"] for r in sel), "unstable_lines": sum(r["unstable_lines"] for r in sel), "scripts_with_unstable": sum(r["unstable_lines"] > 0 for r in sel)}
        print(s, json.dumps(res[s]))
    (OUT / "yield.json").write_text(json.dumps(res, indent=1))
    var = []
    for v in ("observation", "base only", "strict", "final", "+ methods", "+ exports", "+ files", "+ state", "variables"):
        var.append({"name": v, "issued": ci(cover(rows, lambda r: r["variants"][v]["issued"]), 144), "correct": ci(cover(rows, lambda r: r["variants"][v]["correct"]), 144), "wrong_scripts": sum(r["variants"][v]["wrong_steps"] > 0 for r in rows),
                    "wrong_packages": len({r["package"] for r in rows if r["variants"][v]["wrong_steps"]}), "erroneous_lines": sum(r["variants"][v]["erroneous"] for r in rows)})
        print(var[-1])
    order = ("observation", "strict", "final", "+ methods", "+ exports", "+ files", "+ state", "variables")
    nested = all(r["variants"][a]["issued"] <= r["variants"][b]["issued"] and r["variants"][a]["steps"] <= r["variants"][b]["steps"] for r in rows for a, b in zip(order, order[1:]))
    (OUT / "variants.json").write_text(json.dumps({"scripts": len(rows), "packages": len({r["package"] for r in rows}), "nested": nested, "unchanged": ci(cover(rows, lambda r: r["unchanged"]), 144), "variants": var}, indent=1))
    (OUT / "witness.json").write_text(json.dumps([{k: r[k] for k in ("sample", "package", "topic", "wrong")} for r in rows if r["wrong"]], indent=1))
    print("nested", nested, "unchanged", ci(cover(rows, lambda r: r["unchanged"]), 144))


if __name__ == "__main__":
    main()

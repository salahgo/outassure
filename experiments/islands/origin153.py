"""Per script: where refusals occur, what is certified, what is printed and what differs (D153, retrospective, from the recorded runs).  -> results/audit153/steps.jsonl

One line per script with output of samples A-D.  Steps are numbered from 1.  `certified` is a string with one character per step for the frozen analysis of the test (sample A: the final one).  `reference` and
`monitored` are numbers of printed lines per step; `differs` lists the steps whose monitored output or error status differs from eight reference executions on stable lines.  `lists_loaded` lists conditionally
certified steps that name a function which lists loaded packages or methods.  macros.py computes the origin of the gain and the numbers on covered scripts from this file and `rows.jsonl`.
"""
import json
from concurrent.futures import ProcessPoolExecutor

import audit149 as a
import runner_check as rc
from island_study import *  # noqa: F401,F403

OUT = RES0.parent / "audit153"
LISTS = {"search", "searchpaths", "sessionInfo", "session_info", "loadedNamespaces", "isNamespaceLoaded", ".packages", "package_info", "methods", "getS3method", "getAnywhere", "showMethods", "existsMethod", "hasMethod", "selectMethod"}


def certified(s, P, t, g, early):
    """Status of each step under the version of the analysis that was frozen for the test."""
    if s in "BC":
        mod = a.frozen_test1 if s == "B" else a.frozen_test2
        g2, e2 = a.events(P, t, mod)
        return mod.certify(g2, P.all - P.hard, a.M, a.G, a.X, e2)
    return islands.certify(g, P.all - P.hard, a.M, a.G, a.X, early, P.all)


def one(x):
    s, r = x
    P, t = cran.Pkg(a.ix, r["package"], a.inst), r["topic"]
    g, early, _ = run(P, t, "guarded")
    ok, tr = certified(s, P, t, g, early), truth(P, t, REPS + MORE)
    k = ok.index(False) if False in ok else len(ok)
    d = [i + 1 for i, (l, st, e) in enumerate(tr) if st is not None and (len(l) != len(g[i].out) or any(l[j] != g[i].out[j] for j in st) or bool(e) != bool(g[i].error))]
    return {"sample": s, "package": P.name, "topic": t, "early": early, "refused": [i + 1 for i, q in enumerate(g) if q.refused], "certified": "".join("01"[bool(o)] for o in ok), "reference": [len(l[0]) for l in tr],
            "monitored": [len(q.out) for q in g], "differs": d, "conditional": sum(ok[k:]), "lists_loaded": [i + 1 for i in range(k, len(g)) if ok[i] and g[i].names & LISTS]}


if __name__ == "__main__":
    with ProcessPoolExecutor(20) as ex:
        rows = list(ex.map(one, rc.todo(), chunksize=4))
    OUT.mkdir(exist_ok=True)
    (OUT / "steps.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    print(len(rows), "scripts;", sum(r["conditional"] for r in rows), "conditional steps;", sum(bool(r["lists_loaded"]) for r in rows), "scripts with a certified listing of loaded packages or methods")

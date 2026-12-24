"""Steps certified by the strict print rule, and the falsely certified steps of the three tests (D154).  -> results/audit154/strict.jsonl, false_steps.json
Same scripts and order as audit153/steps.jsonl.  The strict rule is the final version of the analysis with `strict`: a missing method for a base generic affects every later step that prints.
false_steps.json holds, for each falsely certified step of the frozen analyses, the lines printed in both executions and whether the step stopped with an error."""
import json
from concurrent.futures import ProcessPoolExecutor

import audit149 as a
import runner_check as rc
from island_study import *  # noqa: F401,F403

OUT = RES0.parent / "audit154"
REC = {(r["package"], r["topic"]): r for r in map(json.loads, open(RES0.parent / "audit153/steps.jsonl"))}


def one(x):
    s, r = x
    P, t = cran.Pkg(a.ix, r["package"], a.inst), r["topic"]
    g, early, _ = run(P, t, "guarded")
    ok, q = islands.certify(g, P.all - P.hard, a.M, a.G, a.X, early, P.all, frozenset(), True), REC[P.name, t]
    bad = [i - 1 for i in q["differs"] if s != "A" and q["certified"][i - 1] == "1"]
    tr = truth(P, t, REPS + MORE) if bad else []
    return ({"sample": s, "package": P.name, "topic": t, "certified": "".join("01"[bool(o)] for o in ok)},
            [{"sample": s, "package": P.name, "topic": t, "step": i + 1, "monitored": len(g[i].out), "reference": len(tr[i][0]), "monitored_error": bool(g[i].error), "reference_error": bool(tr[i][2])} for i in bad])


if __name__ == "__main__":
    with ProcessPoolExecutor(20) as ex:
        rows = list(ex.map(one, rc.todo(), chunksize=4))
    OUT.mkdir(exist_ok=True)
    (OUT / "strict.jsonl").write_text("".join(json.dumps(r) + "\n" for r, _ in rows))
    (OUT / "false_steps.json").write_text("[\n" + ",\n".join(json.dumps(q) for _, b in rows for q in b) + "\n]\n")
    print(len(rows), "scripts;", sum(len(b) for _, b in rows), "falsely certified steps")

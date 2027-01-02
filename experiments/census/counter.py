"""Are apparent counterexamples real?  (protocol D166)  -> results/stable/counter_{cran,articles}.jsonl

Scripts whose output in a stable installation differs from the complete installation (or from the union of superset.py) run five more times in the stable one.  A line counts only if the stable
installation always prints one text and the complete installation always another.   usage: counter.py cran|articles"""
import json
import sys
from concurrent.futures import ThreadPoolExecutor

import stable as S

cran = S.cran


def lines(q, script, mode, reps):
    r = [q.run(script, mode, i) for i in reps]
    return None if any(x["status"] != "ok" for x in r) else [cran.text(x).split(b"\n") for x in r]


def one(x):
    P, v, kind = x
    base = set(P.hard) | set(v["extra"])
    q, m = S.installation(P, base)
    a = lines(q, v["script"], m, range(6))
    if kind == "union":
        b_, mb = S.installation(P, base | set(P.all))
        b = lines(b_, v["script"], mb, range(8))
    else:
        b_, mb = S.installation(P, set(P.hard) | set(P.all))  # new runs of the complete installation: a script can print the date
        b = lines(b_, v["script"], mb, range(8))
    if a is None or b is None:
        return {"unit": v["unit"], "script": v["script"], "kind": kind, "verdict": "a run fails", "lines": []}
    if len({len(z) for z in a} | {len(z) for z in b}) > 1:
        n = [sorted({len(z) for z in y}) for y in (a, b)]
        return {"unit": v["unit"], "script": v["script"], "kind": kind, "verdict": "counterexample" if not set(n[0]) & set(n[1]) and len(n[0]) == len(n[1]) == 1 else "number of lines varies", "lines": [str(n)]}
    d = [i for i in range(len(a[0])) if len({z[i] for z in a}) == 1 and len({z[i] for z in b}) == 1 and a[0][i] != b[0][i]]
    return {"unit": v["unit"], "script": v["script"], "kind": kind, "verdict": "counterexample" if d else "varies by itself", "lines": [[a[0][i].decode(errors="replace")[:120], b[0][i].decode(errors="replace")[:120]] for i in d[:3]]}


corpus = sys.argv[1]
_, _, P, _ = S.setting(corpus)
V = {(v["unit"], v["script"]): v for v in map(json.loads, open(S.RES / f"{corpus}.jsonl"))}
todo = [(P[v["unit"]], v, "complete") for v in V.values() if not v["listed"] and v["final"] == "ok" and v["final_differs"] and not v["outside_declared"]]
todo += [(P[k[0]], V[k], "union") for k in ((r["unit"], r["script"]) for r in map(json.loads, open(S.RES / f"superset_{corpus}.jsonl")) if r["differ"])]
with ThreadPoolExecutor(8) as ex:
    out = list(ex.map(one, todo))
(S.RES / f"counter_{corpus}.jsonl").write_text("".join(json.dumps(r) + "\n" for r in out))
for r in out:
    print(r)

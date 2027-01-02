"""Does the tracer change what a script prints?  (D173, M2)  -> results/stable/neutral.json      usage: neutral.py [--n 300] [--jobs 8]
A random sample (seed 173) of the examples of the study runs three times without the tracer and three times with it, in the default installation.  Lines that are equal in the three runs of both kinds are compared."""
import argparse
import json
import random
from concurrent.futures import ThreadPoolExecutor

import stable as S
from superset import lines

cran = S.cran
a = argparse.ArgumentParser()
a.add_argument("--n", type=int, default=300)
a.add_argument("--jobs", type=int, default=8)
a = a.parse_args()
_, _, P, rows = S.setting("cran")
pick = random.Random(173).sample(sorted((n, t) for n, t, _ in rows), a.n)
TR = cran.STRACE_OUT
OFF = ["sh", "-c", 'shift 2; exec "$@"', "sh"]  # drops `-o FILE` of the tracer


def runs(k, off):
    q, m = S.installation(P[k[0]], set(P[k[0]].hard))
    if off:
        q.runs_in, q.watch = "untraced173", None
    return [q.run(k[1], m, i) for i in range(3)]


def both(k, T, N):
    if {r["status"] for r in T} != {r["status"] for r in N} or len({r["status"] for r in T}) > 1:
        return {"unit": k[0], "script": k[1], "status": [[r["status"] for r in T], [r["status"] for r in N]], "differ": None}
    x, y = [lines(r) for r in T], [lines(r) for r in N]
    if len({len(v) for v in x}) > 1 or len({len(v) for v in y}) > 1:
        return {"unit": k[0], "script": k[1], "status": T[0]["status"], "differ": "length varies"}
    if len(x[0]) != len(y[0]):
        return {"unit": k[0], "script": k[1], "status": T[0]["status"], "differ": "other length"}
    return {"unit": k[0], "script": k[1], "status": T[0]["status"], "differ": sum(len({v[i] for v in x}) == 1 and len({v[i] for v in y}) == 1 and x[0][i] != y[0][i] for i in range(len(x[0])))}


with ThreadPoolExecutor(a.jobs) as ex:
    traced = list(ex.map(lambda k: runs(k, False), pick))
cran.STRACE_OUT = OFF
with ThreadPoolExecutor(a.jobs) as ex:
    plain = list(ex.map(lambda k: runs(k, True), pick))
R = [both(k, t, n) for k, t, n in zip(pick, traced, plain)]
for r, t, n in zip(R, traced, plain):
    z = [lines(x) for x in t + n]
    stable = [i for i in range(len(z[0])) if all(len({v[i] for v in y}) == 1 for y in (z[:3], z[3:]))] if len({len(v) for v in z}) == 1 else []
    r |= {"lines": len(z[0]), "stable_lines": len(stable), "all_runs_identical": all(v == z[0] for v in z)}
(S.RES / "neutral.jsonl").write_text("".join(json.dumps(r) + "\n" for r in R))
out = {"scripts": len(R), "same status and lines": sum(r["differ"] == 0 for r in R), "ended normally": sum(r["status"] == "ok" for r in R), "all six outputs identical": sum(r["all_runs_identical"] for r in R), "other": [r for r in R if r["differ"] != 0], "seconds traced and not": [round(sum(r["wall_s"] for t in z for r in t), 1) for z in (traced, plain)]}
(S.RES / "neutral.json").write_text(json.dumps(out, indent=1))
print(json.dumps(out, indent=1))

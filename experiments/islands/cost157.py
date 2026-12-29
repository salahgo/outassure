"""Cost of tracing, of placeholders and of the step runner (D157); replaces the use of cost.py, whose runs all had the complete installation.  -> results/audit157/cost.json

Forty scripts drawn at random (seed 157), one per package, among requesting CRAN scripts that end normally in all three environments; five interleaved repetitions, one container at a time, exit status checked.
"""
import json
import random
import statistics as S
import sys
from pathlib import Path

from island_study import *  # noqa: E402,F401,F403

ix = cran.index()
inst = {p.name for p in (W / "lib").iterdir() if (p / "DESCRIPTION").exists()}
RES = cran.ROOT / "results"
ok = {}
for d in ("", "skip400/", "skip800/", "skip1200/"):
    for r in map(json.loads, open(RES / f"cran/{d}rows.jsonl")):
        if r["used"] and r["beyond"] and r["default"]["status"] == r["guarded"]["status"] == "ok":
            ok.setdefault(r["package"], []).append(r["topic"])
rng = random.Random(157)
pick = [(p, rng.choice(sorted(ok[p]))) for p in rng.sample(sorted(ok), 40)]
VIEW, PLAIN = ("complete", "default", "guarded"), ["Rscript", "--vanilla", "/tk/out/script.R"]
ARMS = [(v, k) for v in VIEW for k in ("plain", "traced")] + [("guarded", "steps")]
rows = []
for p, t in pick:
    P = cran.Pkg(ix, p, inst)
    d = P.d / "cost157"
    shutil.rmtree(d, ignore_errors=True)
    d.mkdir()
    (d / "script.R").write_text(script(P, t))
    tm, bad = {a: [] for a in ARMS}, []
    for i in range(5):
        for a in random.Random(i).sample(ARMS, len(ARMS)):
            v, k = a
            shutil.rmtree(d / "wd", ignore_errors=True)
            (d / "wd").mkdir()
            m = [(str(W / "lib"), "/tk/all", "ro"), (str(P.view(v)), "/tk/lib", "ro"), (str(W / "shadow"), "/tk/sh", "ro"), (str(d), "/tk/out", "rw"), (str(RUNNER), "/tk/runner.R", "ro")]
            c = sandbox.container(m, f"tk-cost-{uuid.uuid4().hex[:8]}", {"HOME": "/tmp", "R_LIBS": "/tk/lib", "LANG": "en_US.UTF-8", "TZ": "UTC", "OMP_NUM_THREADS": "1"}, cran.IMG, cwd="/tk/out/wd")
            j = c.index(f"{sandbox.SRC}:{sandbox.SRC}:ro")
            del c[j - 1:j + 1]
            x = [] if k == "plain" else [*STRACE, "-o", "/tk/out/s.txt"]
            t0 = time.perf_counter()
            q = subprocess.run([*c, *x, *(["Rscript", "--vanilla", "/tk/runner.R", "/tk/out/script.R", "/tk/out"] if k == "steps" else PLAIN)], capture_output=True)
            tm[a].append(time.perf_counter() - t0)
            bad += [f"{v} {k}"] * (q.returncode != 0)
    rows.append({"package": p, "topic": t, "nonzero_exit": sorted(set(bad)), **{f"{v} {k}": S.median(z) for (v, k), z in tm.items()}})
    print(rows[-1], flush=True)
    shutil.rmtree(d, ignore_errors=True)
use = [r for r in rows if not r["nonzero_exit"]]
q = lambda a, b: (lambda v: [S.median(v), v[int(.05 * len(v))], v[min(len(v) - 1, int(.95 * len(v)))]])(sorted(r[a] / r[b] for r in use))  # noqa: E731
out = {"scripts": len(rows), "used": len(use), "plain_default_s": S.median(r["default plain"] for r in use), "ratios": {f"{a} / {b}": q(a, b) for a, b in (("complete traced", "complete plain"), ("default traced", "default plain"), ("guarded traced", "guarded plain"), ("guarded plain", "default plain"), ("guarded traced", "default plain"), ("guarded traced", "complete plain"), ("guarded steps", "default plain"))}, "rows": rows}
(RES / "audit157").mkdir(exist_ok=True)
(RES / "audit157/cost.json").write_text(json.dumps(out, indent=1))
print(json.dumps({k: v for k, v in out.items() if k != "rows"}, indent=1))

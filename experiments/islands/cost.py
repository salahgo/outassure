"""Cost of the two assurance levels (D144): plain run, monitored run, monitored run step by step; interleaved, five repetitions, one at a time."""
import json
import random
import statistics as S
import sys
from pathlib import Path

from island_study import *  # noqa: E402,F401,F403
ix = cran.index()
inst = {p.name for p in (W / "lib").iterdir() if (p / "DESCRIPTION").exists()}
rows = [r for r in map(json.loads, open(cran.ROOT / "results/cran/skip1200/rows.jsonl")) if r.get("beyond")]
one_each = {}
for r in rows:
    one_each.setdefault(r["package"], r["topic"])
pick = random.Random(144).sample(sorted(one_each.items()), 25)
out = []
for p, t in pick:
    P = cran.Pkg(ix, p, inst)
    d = P.d / "cost"
    shutil.rmtree(d, ignore_errors=True)
    (d / "wd").mkdir(parents=True)
    (d / "script.R").write_text(script(P, t))
    base = [(str(W / "lib"), "/tk/all", "ro"), (str(P.view("complete")), "/tk/lib", "ro"), (str(d), "/tk/out", "rw"), (str(RUNNER), "/tk/runner.R", "ro")]
    kinds = {"plain": ["Rscript", "--vanilla", "/tk/out/script.R"], "monitored": [*STRACE, "-o", "/tk/out/s.txt", "Rscript", "--vanilla", "/tk/out/script.R"],
             "stepwise": [*STRACE, "-o", "/tk/out/s.txt", "Rscript", "--vanilla", "/tk/runner.R", "/tk/out/script.R", "/tk/out"]}
    tm = {k: [] for k in kinds}
    for i in range(5):
        for k in random.Random(i).sample(sorted(kinds), 3):
            name = f"tk-cost-{uuid.uuid4().hex[:8]}"
            c = sandbox.container(base, name, {"HOME": "/tmp", "R_LIBS": "/tk/lib", "LANG": "en_US.UTF-8", "TZ": "UTC", "OMP_NUM_THREADS": "1"}, cran.IMG, cwd="/tk/out/wd")
            j = c.index(f"{sandbox.SRC}:{sandbox.SRC}:ro")
            del c[j - 1:j + 1]
            t0 = time.perf_counter()
            subprocess.run([*c, *kinds[k]], capture_output=True)
            tm[k].append(time.perf_counter() - t0)
    out.append({"package": p, "topic": t, **{k: S.median(v) for k, v in tm.items()}})
    shutil.rmtree(d, ignore_errors=True)
r1, r2 = [o["monitored"] / o["plain"] for o in out], [o["stepwise"] / o["plain"] for o in out]
q = lambda v: [S.median(v), min(v), max(v)]  # noqa: E731
json.dump({"rows": out, "monitored": q(r1), "stepwise": q(r2), "plain_s": S.median(o["plain"] for o in out)}, open(RES0 / "cost.json", "w"), indent=1)
print("plain", S.median(o["plain"] for o in out), "monitored", q(r1), "stepwise", q(r2))

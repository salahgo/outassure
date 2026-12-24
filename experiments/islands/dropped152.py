"""File accesses by relative path that the recorder of the step analysis drops (D152 A1).  -> results/audit152/dropped.json
One monitored run per script keeps every file call; the same trace is classified with the recorded filter and without it."""
import collections
import json
from concurrent.futures import ThreadPoolExecutor

import numpy as np

import audit149 as a
import runner_check as rc
from island_study import *  # noqa: F401,F403

KEPT = lambda l: "/tk/mark/" in l or "EACCES" in l or "EPERM" in l or "unfinished" in l or "resumed" in l or "/tk/out/wd" in l or '"/tmp/' in l or "</tmp" in l  # noqa: E731  (island_study.run)
REL = re.compile(r'"(?!/)[^"]*"') if "re" in globals() else __import__("re").compile(r'"(?!/)[^"]*"')


def one(x):
    s, r = x
    P, t = cran.Pkg(a.ix, r["package"], a.inst), r["topic"]
    out = P.d / "d152" / ("full-" + hashlib.sha256(t.encode()).hexdigest()[:12])
    if not (out / "done").exists():
        shutil.rmtree(out, ignore_errors=True)
        (out / "wd").mkdir(parents=True)
        (out / "script.R").write_text(script(P, t))
        env = {"HOME": "/tmp", "R_LIBS": "/tk/lib", "LANG": "en_US.UTF-8", "TZ": "UTC", "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "COLUMNS": "80", "NO_COLOR": "1", "R_DEFAULT_INTERNET_TIMEOUT": "5"}
        m = [(str(W / "lib"), "/tk/all", "ro"), (str(P.view("guarded")), "/tk/lib", "ro"), (str(out), "/tk/out", "rw"), (str(RUNNER), "/tk/runner.R", "ro"), (str(W / "shadow"), "/tk/sh", "ro")]
        cmd = sandbox.container(m, f"tk-{os.getpid()}-{uuid.uuid4().hex[:10]}", env, cran.IMG, cwd="/tk/out/wd")
        i = cmd.index(f"{sandbox.SRC}:{sandbox.SRC}:ro")
        del cmd[i - 1:i + 1]
        p = subprocess.run([*cmd, *STRACE, "-o", "/tk/out/strace.txt", "Rscript", "--vanilla", "/tk/runner.R", "/tk/out/script.R", "/tk/out"], capture_output=True, timeout=cran.TIME * 4)
        with open(out / "strace.txt", errors="surrogateescape") as f, gzip.open(out / "events.gz", "wt", errors="surrogateescape") as h:
            h.writelines(l for l in f if KEPT(l) or REL.search(l))
        (out / "strace.txt").unlink()
        shutil.rmtree(out / "wd", ignore_errors=True)
        (out / "done").write_text("ok" if not p.returncode else "error")
    with gzip.open(out / "events.gz", "rt", errors="surrogateescape") as f:
        lines = f.readlines()
    text = (out / "steps.txt").read_text(errors="replace")
    ref = run(P, t, "complete", 0)[0]
    st = truth(P, t, 8)
    n = [len(q.out) for q in ref]
    res = {}
    for k, L in (("old", [l for l in lines if KEPT(l)]), ("new", lines)):
        g = islands.read_steps(text)
        early = islands.locate(L, g, "/tk/out/wd")
        res[k] = (islands.certify(g, P.all - P.hard, a.M, a.G, a.X, early, P.all), g)
    (o, g), (w, h) = res["old"], res["new"]
    if len(g) != len(ref):
        return {"sample": s, "package": P.name, "topic": t, "steps_differ": True}
    bad = lambda ok: [i for i, (l, q, e) in enumerate(st) if ok[i] and q is not None and (len(l) != len(g[i].out) or any(l[j] != g[i].out[j] for j in q) or bool(e) != bool(g[i].error))]  # noqa: E731
    return {"sample": s, "package": P.name, "topic": t, "lines": sum(n), "old": sum(b for b, k in zip(n, o) if k), "new": sum(b for b, k in zip(n, w) if k), "access_missed": [i + 1 for i in range(len(g)) if g[i].reads_files != h[i].reads_files],
            "lost": [[i + 1, n[i], g[i].out[:2]] for i in range(len(g)) if o[i] and not w[i]], "gained": sum(w[i] and not o[i] for i in range(len(g))), "false_old": len(bad(o)), "false_new": len(bad(w))}


if __name__ == "__main__":
    with ThreadPoolExecutor(18) as ex:
        rows = list(ex.map(one, rc.todo()))
    ok = [r for r in rows if "lines" in r]
    res = {"scripts": len(rows), "other_steps": len(rows) - len(ok)}
    for s in ("A", "B", "C", "D", "all"):
        q = [r for r in ok if s in (r["sample"], "all")]

        def cov(k):
            per = collections.defaultdict(list)
            for r in q:
                per[r["package"]].append(r[k] / r["lines"])
            return float(np.mean([np.mean(v) for v in per.values()]))
        res[s] = {"scripts": len(q), "scripts_with_dropped_access": sum(bool(r["access_missed"]) for r in q), "scripts_changed": sum(bool(r["lost"]) for r in q), "packages_changed": len({r["package"] for r in q if r["lost"]}), "steps_lost": sum(len(r["lost"]) for r in q),
                  "steps_lost_with_output": sum(sum(z[1] > 0 for z in r["lost"]) for r in q), "lines_lost": sum(r["old"] - r["new"] for r in q), "coverage_old": cov("old"), "coverage_new": cov("new"), "false_scripts_old": sum(r["false_old"] > 0 for r in q), "false_scripts_new": sum(r["false_new"] > 0 for r in q)}
    res["changed"] = [r for r in ok if r["lost"]]
    p = RES0.parent / "audit152"
    p.mkdir(exist_ok=True)
    (p / "dropped.json").write_text(json.dumps(res, indent=1))
    print(json.dumps({k: v for k, v in res.items() if k != "changed"}, indent=1))
    for r in res["changed"]:
        print(r["sample"], r["package"], r["topic"], r["lost"][:3])

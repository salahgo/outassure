"""All monitored R runs of the study once more with version 2 of the monitor (D164); raw traces are kept.  -> results/audit164/{cran,articles,projects,steps}.jsonl

usage: rerun164.py cran|articles|projects|steps [--jobs 14]      Resumable; needs the work directories of the study.
cran, articles  every script with a monitored run: outcome, number of refused reads, certified bytes and output are compared with the record
projects        every monitored run of the 20 R projects (writable project trees); complete runs are those of the study
steps           searches the kept events of all monitored step runs for refusals that version 1 ignored
"""
import argparse
import gzip
import json
import sys
import threading
import traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[0] / "src"), str(HERE), str(HERE / "cran"), str(HERE / "jss")]
RES, L = HERE.parents[0] / "results", threading.Lock()
OUT = RES / "audit164"


def pool(todo, f, out, key, jobs):
    done = {tuple(r[k] for k in key) for r in map(json.loads, open(out))} if out.exists() else set()

    def g(x):
        try:
            r = f(x)
            with L, open(out, "a") as h:
                h.write(json.dumps(r) + "\n")
        except Exception:
            print("EXC", x, traceback.format_exc()[-500:], flush=True)
    todo = [(k, x) for k, x in todo if k not in done]
    print("to do", len(todo), flush=True)
    with ThreadPoolExecutor(jobs) as ex:
        list(ex.map(lambda t: g(t[1]), todo))
    print("DONE", sum(1 for _ in open(out)), flush=True)


def scripts(corpus, jobs):
    import study as cran
    if corpus == "articles":
        sys.path.insert(0, str(HERE / "articles"))
        import study155 as T
        ix, inst, A = T.articles()
        P = {a["id"]: T.Art(ix, a, inst) for a in A}
        rows = [(r["article"], r["script"], r) for r in map(json.loads, open(RES / "articles/rows.jsonl")) if r.get("guarded")]
    else:
        ix = cran.index()
        inst = {p.name for p in (cran.W / "lib").iterdir() if (p / "DESCRIPTION").exists()}
        rows = [(r["package"], r["topic"], r) for d in ("", "skip400", "skip800", "skip1200") for r in map(json.loads, open(RES / "cran" / d / "rows.jsonl")) if r.get("guarded")]
        P = {n: cran.Pkg(ix, n, inst) for n in {n for n, *_ in rows}}

    def f(x):
        n, t, row = x
        p = P[n]
        old = p.run(t, "guarded")
        q = type(p).__new__(type(p))
        q.__dict__.update(p.__dict__)
        q.runs_in, q.keep = "runs164", True
        new = q.run(t, "guarded")
        d = cran.compare(p, t, new) if new["status"] == "ok" else None
        c = cran.prefix_ok(p, t, new) if new["n_flags"] else None
        return {"unit": n, "script": t, "old": [old["status"], old["n_flags"], old["certified"], row["guarded"].get("n_differ")], "new": [new["status"], new["n_flags"], new["certified"], None if d is None else len(d)],
                "flags": new["flags"][:5], "same_output": cran.text(old) == cran.text(new), "certified_wrong": c[1] if c else None}
    pool([((n, t), (n, t, r)) for n, t, r in rows], f, OUT / f"{corpus}.jsonl", ("unit", "script"), jobs)


def projects(jobs):
    sys.path.insert(0, str(HERE / "jss"))  # its run.py, not the one of the Python projects
    import run as R
    D = OUT / "projects"
    (D / "runs").mkdir(parents=True, exist_ok=True)

    class Y(R.X):
        runs_in, keep = "runs164", True

        def __init__(self, rec):
            super().__init__(rec)
            old = {k: r for k, r in self.done.items() if r["mode"] in ("full", "bare")}  # everything without placeholders is taken from the study
            self.before = {k: r for k, r in self.done.items() if r["mode"] == "shadow"}
            self.log = D / "runs" / f"{self.id}.jsonl"
            self.done = {**old, **({x["key"]: x for x in map(json.loads, open(self.log))} if self.log.exists() else {})}
    R.RES = D
    for r in map(json.loads, open(RES / "jss/enrol.jsonl")):
        if r["enrolled"]:
            y = Y(r)
            y.all(jobs)
            new = {k: x for k, x in y.done.items() if x["mode"] == "shadow"}
            print(r["id"], "monitored before", len(y.before), "now", len(new), "same keys", new.keys() == y.before.keys(), "same outcome", sum((x["status"], bool(x["flags"]), x["sha"]) == (b["status"], bool(b["flags"]), b["sha"]) for k, x in new.items() for b in [y.before.get(k)] if b), flush=True)


def steps():
    import re
    import study as cran
    pat, res = re.compile(r'"(/dev/shm|/dev/mqueue|/var/tmp|/var/lock|/run/lock)[/"].*= -1 E(?:ACCES|PERM)'), {}
    for name, g in (("cran", (cran.W / "pkgs").glob("*/islands/*/events.gz")), ("articles", (cran.workdir("articles") / "articles").glob("*/steps/*/events.gz"))):
        n = hit = 0
        for f in g:
            n += 1
            with gzip.open(f, "rt", errors="surrogateescape") as h:
                hit += any(pat.search(x) for x in h)
        res[name] = {"step runs": n, "with a refusal that version 1 ignored": hit}
    print(res)
    (OUT / "steps.json").write_text(json.dumps(res, indent=1))


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("what", choices=["cran", "articles", "projects", "steps"])
    a.add_argument("--jobs", type=int, default=14)
    a = a.parse_args()
    OUT.mkdir(exist_ok=True)
    {"cran": lambda: scripts("cran", a.jobs), "articles": lambda: scripts("articles", 4), "projects": lambda: projects(a.jobs), "steps": steps}[a.what]()

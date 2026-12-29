"""Causes by restoration, and isolated repetitions of default and monitored runs (D157, retrospective).  -> results/audit157/{restore,isolated,seeds}.jsonl

usage: cause157.py restore | isolated | seeds | columns [--jobs 14] [--corpus cran|articles]      Resumable; needs the work directories of the studies.

restore   altered scripts: default environment plus one suggested package and what it requires; reference environment without this package and what requires it; two more default runs
isolated  requesting scripts: default and monitored run in containers that mount no content of a package outside the default environment; placeholders from a tree whose directories have their original times
seeds     the example of Fig. 1 with seeds 1 to 10
columns   (with --corpus articles) headers of tables of microbenchmark with the column `cld` in the runs of `restore`
A trace is complete if the bytes that it saw on standard output are the bytes that arrived; this can be checked for runs without a refusal.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
import shutil
import subprocess
import sys
import threading
import time
import traceback
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE)]
import study as cran  # noqa: E402

A = argparse.ArgumentParser()
A.add_argument("what", choices=["restore", "isolated", "seeds", "columns"])
A.add_argument("--jobs", type=int, default=14)
A.add_argument("--corpus", default="cran", choices=["cran", "articles"])
A = A.parse_args()
if A.corpus == "articles":
    sys.path[:0] = [str(HERE.parent / "articles")]
    import study155 as art  # noqa: E402  (redirects cran.W to its own library)
from outassure import package, sandbox  # noqa: E402
from outassure.record import STRACE_OUT, Trace, parse  # noqa: E402

RES, L = cran.ROOT / "results", threading.Lock()
OUT = RES / "audit157"
W, V = cran.W, cran.workdir("audit157") / A.corpus


def shadow(p):
    """Placeholders of a package with the times of its directories."""
    d = V / "shadow" / p
    if not d.exists():
        s = cran.W / "lib" / p
        e = package.scan(s)
        package.build(s, d, {f for f in e if cran.META.match(f)}, "shadow", e, link=False)
        for r in sorted((r for r, x in e.items() if x[0] == "d"), key=len, reverse=True) + ["."]:
            t = os.stat(s / r)
            os.utime(d / r, ns=(t.st_mtime_ns, t.st_mtime_ns))
    return d


class Isolated:
    """A script in a container that mounts `real` packages and placeholders for `hidden` ones, and nothing else of the library."""

    def __init__(self, P, script):
        self.P, self.s = P, script

    def run(self, tag, real, hidden=(), code=None, trace=True):
        P, real, hidden = self.P, sorted(real), sorted(hidden)
        out = V / "runs" / hashlib.sha256(json.dumps([P.name, self.s, tag, real, hidden]).encode()).hexdigest()[:20]
        if (out / "rec.json").exists():
            return {**json.loads((out / "rec.json").read_text()), "path": str(out)}
        shutil.rmtree(out, ignore_errors=True)
        (out / "lib").mkdir(parents=True)
        for p in real + hidden:
            os.symlink(f"/tk/{'sh' if p in hidden else 'all'}/{p}", out / "lib" / p)
        m = [(str(out / "lib"), "/tk/lib", "ro"), (str(out), "/tk/out", "rw"), *((str(W / "lib" / p), f"/tk/all/{p}", "ro") for p in real), *((str(shadow(p)), f"/tk/sh/{p}", "ro") for p in hidden)]
        env = {"HOME": "/tmp", "R_LIBS": "/tk/lib", "LANG": "en_US.UTF-8", "TZ": "UTC", "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "COLUMNS": "80", "NO_COLOR": "1", "R_DEFAULT_INTERNET_TIMEOUT": "5"}
        if A.corpus == "cran":
            (out / "wd").mkdir()
            cwd, limit, more = "/tk/out/wd", cran.TIME * 3, []
            code = code or f"library({P.name}); options(device.ask.default=FALSE); set.seed(1); example({json.dumps(self.s)}, package={json.dumps(P.name)}, ask=FALSE, echo=TRUE)"
        else:
            shutil.copytree(P.d / "state", out / "wd", symlinks=True)
            subprocess.run(["chmod", "-R", "u+rwX", str(out / "wd")])
            cwd, limit, more = os.path.normpath("/tk/out/wd/" + os.path.dirname(self.s)), 2 * art.LIMIT, ["--memory", "8g", "--memory-swap", "8g", "--cpus", "4"]
            code = f"options(device.ask.default=FALSE); set.seed(1); source({json.dumps(os.path.basename(self.s))}, echo=FALSE, print.eval=TRUE)"
        name = f"tk-{os.getpid()}-{uuid.uuid4().hex[:10]}"
        cmd = sandbox.container(m, name, env, cran.IMG, cwd=cwd)
        i = cmd.index(f"{sandbox.SRC}:{sandbox.SRC}:ro")
        del cmd[i - 1:i + 1]
        cmd[2:2] = more
        t0 = time.time()
        try:
            p = subprocess.run([*cmd, *([*STRACE_OUT, "-o", "/tk/out/strace.txt"] if trace else []), "stdbuf", "-oL", "Rscript", "--vanilla", "-e", code], capture_output=True, timeout=limit)
            st, so, se = "ok" if p.returncode == 0 else "error", p.stdout, p.stderr.decode(errors="replace")
        except subprocess.TimeoutExpired:
            subprocess.run(["docker", "kill", name], capture_output=True)
            st, so, se = "timeout", b"", ""
        tr = Trace()
        if (out / "strace.txt").exists():
            with open(out / "strace.txt", errors="surrogateescape") as f:
                tr = parse(f, cwd)
            (out / "strace.txt").unlink()
        subprocess.run(["chmod", "-R", "u+rwX", str(out / "wd")], capture_output=True)
        shutil.rmtree(out / "wd", ignore_errors=True)
        with gzip.open(out / "stdout.gz", "wb") as f:
            f.write(so)
        n = len(sandbox.flagged(tr))
        rec = {"status": st, "wall_s": round(time.time() - t0, 2), "n_flags": n, "trace_complete": None if n or st == "timeout" or not trace else tr.certified == len(so), "stderr": se[-300:]}
        (out / "rec.json").write_text(json.dumps(rec))
        return {**rec, "path": str(out)}

    def judge(self, r):
        """Class of a run against the recorded reference executions, by the rule of the study."""
        if r["status"] != "ok":
            return "fails"
        d = cran.compare(self.P, self.s, r)
        return "open" if d is None else "altered" if d else "same"


def scripts():
    """Requesting scripts with their recorded default and monitored outcome."""
    ix = cran.index()
    inst = {p.name for p in (cran.W / "lib").iterdir() if (p / "DESCRIPTION").exists()}
    kl = lambda x: "fails" if x["status"] != "ok" else "open" if x["n_differ"] is None else "altered" if x["n_differ"] else "same"  # noqa: E731
    if A.corpus == "cran":
        rows = [r for d in ("", "skip400/", "skip800/", "skip1200/") for r in map(json.loads, open(RES / f"cran/{d}rows.jsonl"))]
        P = {}
        for r in rows:
            if r["used"] and r["beyond"]:
                q = P.setdefault(r["package"], None) or cran.Pkg(ix, r["package"], inst)
                P[r["package"]] = q
                yield q, r["topic"], ix, ix[r["package"]]["sug"], r["beyond_pkgs"], kl(r["default"]), kl(r["guarded"]), r["guarded"]["n_flags"]
    else:
        a = {x["id"]: x for x in map(json.loads, open(RES / "articles/scripts.jsonl"))}
        for r in map(json.loads, open(RES / "articles/rows.jsonl")):
            if r["used"] and r["beyond"]:
                q = art.Art(ix, a[r["article"]], inst)
                sug = set().union(*(ix[p]["sug"] for p in a[r["article"]]["named"] if p in ix))
                yield q, r["script"], ix, sug, r["beyond_pkgs"], kl(r["default"]), kl(r["guarded"]), r["guarded"]["n_flags"]


def restore(P, s, ix, sug, beyond, dflt, mon, flags):
    I = Isolated(P, s)
    close = {c: (cran.closure(ix, [c]) - cran.BASE) & P.all for c in (sug & P.all) - P.hard}
    cand = sorted(c for c, x in close.items() if x & set(beyond))
    out = {"unit": P.name, "script": s, "default": dflt, "requested": beyond, "candidates": cand, "repeats": [I.judge(I.run(f"default{i}", P.hard)) for i in (1, 2)], "restore": {}, "remove": {}}
    for c in cand:
        out["restore"][c] = I.judge(I.run("restore", P.hard | close[c]))
        gone = {q for q in P.all - P.hard if c in cran.closure(ix, [q])}
        out["remove"][c] = I.judge(I.run("remove", P.all - gone))
    if cand and "same" not in out["restore"].values():
        out["all candidates"] = I.judge(I.run("restore all", P.hard | set().union(*close.values())))
        if out["all candidates"] != "same":  # output that depends on the date: compare with a reference of the same day (D157 A1)
            new = cran.text(I.run("reference again", P.all))
            out["same day"] = {c: cran.text(I.run("restore", P.hard | close[c])) == new for c in cand}
    return out


def isolated(P, s, ix, sug, beyond, dflt, mon, flags):
    I = Isolated(P, s)
    d, m = I.run("default", P.hard), I.run("monitored", P.hard, P.all - P.hard)
    return {"unit": P.name, "script": s, "recorded": [dflt, mon], "isolated": [I.judge(d), I.judge(m)], "refused": [flags > 0, m["n_flags"] > 0], "trace_complete": d["trace_complete"], "default_flags": d["n_flags"]}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    if A.what == "seeds":
        P = cran.Pkg(cran.index(), "wsyn", {p.name for p in (cran.W / "lib").iterdir()})
        res = []
        for k in range(1, 11):
            code = f"library(wsyn); options(device.ask.default=FALSE); set.seed({k}); example(\"clust_methods\", package=\"wsyn\", ask=FALSE, echo=FALSE, setRNG=FALSE)"
            I = Isolated(P, f"clust_methods, seed {k}")
            v = [cran.text(I.run(m, x, code=code)).decode().split("\n") for m, x in (("reference", P.all), ("default", P.hard))]
            m = [next(x for x in y if x.startswith("Modularity values")).split(":")[1].split() for y in v]
            res.append({"seed": k, "reference": m[0], "default": m[1]})
            print(res[-1], flush=True)
        (OUT / "seeds.json").write_text(json.dumps(res, indent=1))
        return
    if A.what == "columns":
        res = []
        for P, s, ix, sug, *_ in scripts():
            if P.name in ("v091i04", "v103i02", "v104i05", "v104i06"):
                I, c = Isolated(P, s), "multcomp"
                close, gone = (cran.closure(ix, [c]) - cran.BASE) & P.all, {q for q in P.all - P.hard if c in cran.closure(ix, [q])}
                n = lambda r: sum("cld" in x.split() for x in cran.text(r).decode(errors="replace").splitlines())  # noqa: E731
                res.append({"article": P.name, "script": s, "headers with cld": {"reference": n(P.run(s, "complete")), "default": n(I.run("default1", P.hard)), f"default and {c}": n(I.run("restore", P.hard | close)), f"reference without {c}": n(I.run("remove", P.all - gone))}})
                print(res[-1])
        (OUT / "columns.json").write_text(json.dumps(res, indent=1))
        return
    f = {"restore": restore, "isolated": isolated}[A.what]
    path = OUT / f"{A.what}{'_articles' if A.corpus == 'articles' else ''}.jsonl"
    done = {(r["unit"], r["script"]) for r in map(json.loads, open(path))} if path.exists() else set()
    todo = [x for x in scripts() if (x[0].name, x[1]) not in done and (A.what == "isolated" or x[5] == "altered" or x[5] == "open")]

    def g(x):
        try:
            r = f(*x)
            with L, open(path, "a") as h:
                h.write(json.dumps(r) + "\n")
        except Exception:
            print("EXC", x[0].name, x[1], traceback.format_exc()[-600:], flush=True)
    need = sorted({p for x in todo for p in x[0].all - x[0].hard}) if A.what == "isolated" else []
    with ThreadPoolExecutor(A.jobs) as ex:
        list(ex.map(shadow, need))
        list(ex.map(g, todo))
    print("DONE", A.what, A.corpus, len(todo), flush=True)


if __name__ == "__main__":
    main()

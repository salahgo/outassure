"""Replication scripts of published articles in reference, default and monitored environments (D155).

usage: study155.py install | run [--jobs 12] | steps [--jobs 12]
  install   library of all named packages, what they suggest, and what these require
  run       -> results/articles/rows.jsonl    (one line per script)
  steps     -> results/articles/steps.jsonl   (one line per script with a request; per step: certified, printed, refused, differing; as audit153/steps.jsonl)
Resumable.  The functions for environments, comparison and certificates are those of the study of CRAN; only the script, its data and the limits differ.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
import re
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
sys.path[:0] = [str(HERE.parent / "cran"), str(HERE.parent / "islands")]
import study as cran  # noqa: E402

cran.W = W = cran.workdir("articles")  # own library; before island_study is imported
import island_study as S  # noqa: E402
from outassure import islands, sandbox, user  # noqa: E402
from outassure.record import STRACE, STRACE_OUT, Trace, parse  # noqa: E402

RES = cran.ROOT / "results/articles"
LIMIT, STEP_LIMIT = 600, 1200
L = threading.Lock()
SAY = re.compile(r"no package called|not installed|(package|library)s?\b.*\b(required|needed|missing|unavailable|not available)|(required|needed|install)\b.*\b(package|library)|requires the", re.I)  # cran/notices.py


class Art:
    """An article: the packages its scripts name take the place of the package under test."""

    def __init__(self, ix, a, inst):
        self.name, self.d, self.scripts = a["id"], W / "articles" / a["id"], a["scripts"]
        n = set(a["named"]) - cran.BASE
        sug = set().union(*(ix[p]["sug"] for p in n if p in ix), set()) - cran.BASE
        self.hard = (cran.closure(ix, n) - cran.BASE) & inst
        self.all = (self.hard | (cran.closure(ix, sug) - cran.BASE)) & inst
        self.missing_named, self.missing_suggests = sorted(n - inst), sorted(sug - inst)

    view = cran.Pkg.view

    def container(self, out, mode, trace, limit, argv, script):
        """Run argv in a private copy of the material; the working directory is that of the script."""
        shutil.copytree(self.d / "state", out / "wd", symlinks=True)
        subprocess.run(["chmod", "-R", "u+rwX", str(out / "wd")])
        name = f"tk-{os.getpid()}-{uuid.uuid4().hex[:10]}"
        env = {"HOME": "/tmp", "R_LIBS": "/tk/lib", "LANG": "en_US.UTF-8", "TZ": "UTC", "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "COLUMNS": "80", "NO_COLOR": "1", "R_DEFAULT_INTERNET_TIMEOUT": "5"}
        m = [(str(W / "lib"), "/tk/all", "ro"), (str(self.view(mode)), "/tk/lib", "ro"), (str(out), "/tk/out", "rw"), (str(S.RUNNER), "/tk/runner.R", "ro")]
        if mode == "guarded":
            m.append((str(W / "shadow"), "/tk/sh", "ro"))
        cmd = sandbox.container(m, name, env, cran.IMG, cwd=os.path.normpath("/tk/out/wd/" + os.path.dirname(script)))
        i = cmd.index(f"{sandbox.SRC}:{sandbox.SRC}:ro")
        del cmd[i - 1:i + 1]
        cmd[2:2] = ["--memory", "8g", "--memory-swap", "8g", "--cpus", "4"]
        t0 = time.time()
        try:
            p = subprocess.run([*cmd, *trace, "-o", "/tk/out/strace.txt", *argv], capture_output=True, timeout=limit)
            st, so, se = "ok" if p.returncode == 0 else "error", p.stdout, p.stderr.decode(errors="replace")
        except subprocess.TimeoutExpired:
            subprocess.run(["docker", "kill", name], capture_output=True)
            st, so, se = "timeout", b"", ""
        subprocess.run(["chmod", "-R", "u+rwX", str(out / "wd")], capture_output=True)
        shutil.rmtree(out / "wd", ignore_errors=True)
        return st, so, se, round(time.time() - t0, 2)

    def run(self, script, mode, rep=0):
        key = hashlib.sha256(json.dumps([script, mode, rep]).encode()).hexdigest()[:16]
        out = self.d / "runs" / key
        if (out / "rec.json").exists():
            rec = json.loads((out / "rec.json").read_text())
        else:
            shutil.rmtree(out, ignore_errors=True)
            out.mkdir(parents=True)
            code = f"options(device.ask.default=FALSE); set.seed(1); source({json.dumps(os.path.basename(script))}, echo=FALSE, print.eval=TRUE)"
            st, so, se, wall = self.container(out, mode, STRACE_OUT, LIMIT, ["stdbuf", "-oL", "Rscript", "--vanilla", "-e", code], script)
            tr = Trace()
            if (out / "strace.txt").exists():
                with open(out / "strace.txt", errors="surrogateescape") as f:
                    tr = parse(f, os.path.normpath("/tk/out/wd/" + os.path.dirname(script)))
                (out / "strace.txt").unlink()
            extra = sorted({p for p in tr.reads if p.startswith("/tk/all/") and p.split("/")[3] not in self.hard and not cran.META.match("/".join(p.split("/")[4:]))})
            for n, b in (("stdout.gz", so), ("stderr.gz", se.encode())):
                with gzip.open(out / n, "wb") as f:
                    f.write(b)
            rec = {"status": st, "wall_s": wall, "bytes": len(so), "certified": tr.certified, "flags": sandbox.flagged(tr)[:20], "n_flags": len(sandbox.flagged(tr)), "first": next((p for p in tr.refusals if sandbox.concerns_package(p)), None),
                   "beyond": len(extra), "beyond_pkgs": sorted({p.split("/")[3] for p in extra}), "stderr": se[-400:]}
            (out / "rec.json").write_text(json.dumps(rec))
        rec["path"] = str(out)
        return rec


def step_run(P, script, mode, rep=0):
    """As island_study.run, with the material of the article."""
    out = P.d / "steps" / hashlib.sha256(json.dumps([script, mode, rep]).encode()).hexdigest()[:16]
    if not (out / "done").exists():
        shutil.rmtree(out, ignore_errors=True)
        out.mkdir(parents=True)
        (out / "script.R").write_text("options(device.ask.default = FALSE)\nset.seed(1)\n" + (P.d / "state" / script).read_text(errors="replace") + "\n")
        st, _, se, _ = P.container(out, mode, STRACE, STEP_LIMIT, ["Rscript", "--vanilla", "/tk/runner.R", "/tk/out/script.R", "/tk/out"], script)
        keep = []
        if (out / "strace.txt").exists():
            with open(out / "strace.txt", errors="surrogateescape") as f:
                keep = [x for x in f if "/tk/mark/" in x or "EACCES" in x or "EPERM" in x or "unfinished" in x or "resumed" in x or "/tk/out/wd" in x or '"/tmp/' in x or "</tmp" in x]
            (out / "strace.txt").unlink()
        with gzip.open(out / "events.gz", "wt", errors="surrogateescape") as f:
            f.writelines(keep)
        (out / "done").write_text(st if st != "error" else "error " + se[-200:])
    steps = islands.read_steps((out / "steps.txt").read_text(errors="replace")) if (out / "steps.txt").exists() else []
    with gzip.open(out / "events.gz", "rt", errors="surrogateescape") as f:
        early = islands.locate(f, steps, "/tk/out/wd")
    return steps, early, (out / "done").read_text()


S.run = step_run  # truth() and one() of island_study use it


def notice(P, full, dflt):
    """Lines of the default run that the reference run does not print and that name an absent package or say that something is missing (criterion of cran/notices.py)."""
    rd = lambda x, n: gzip.open(Path(x["path"]) / n, "rb").read().decode(errors="replace").splitlines()  # noqa: E731
    known = set(rd(full, "stdout.gz")) | set(rd(full, "stderr.gz"))
    absent = P.all - P.hard
    new = [(s, x) for s in ("stdout.gz", "stderr.gz") for x in rd(dflt, s) if x.strip() and x not in known]
    return [[s[:6], x[:160]] for s, x in new if (SAY.search(x) and "Loading required package" not in x) or any(re.search(r"(?<![\w.])%s(?![\w.])" % re.escape(q), x) for q in absent)][:3]


def one(P, script):
    full = P.run(script, "complete")
    row = {"article": P.name, "script": script, "complete": full["status"], "wall_s": full["wall_s"], "lines": cran.text(full).count(b"\n"), "beyond": full["beyond"], "beyond_pkgs": full["beyond_pkgs"],
           "missing_named": P.missing_named, "missing_suggests": P.missing_suggests, "used": full["status"] == "ok"}
    if not row["used"]:
        return {**row, "stderr": full["stderr"][-300:]}
    for m in ("default", "guarded") if full["beyond"] else ("default",):
        r = P.run(script, m)
        row[m] = {"status": r["status"], "n_flags": r["n_flags"], "first": r["first"], "stderr": r["stderr"][-200:] if r["status"] != "ok" else None}
        if r["status"] == "ok":
            d = cran.compare(P, script, r)
            row[m]["n_differ"], row[m]["differ"] = (None, None) if d is None else (len(d), d[:4])
            if m == "default" and d:
                row[m]["notice"] = notice(P, full, r)
        if m == "guarded" and r["n_flags"]:
            c = cran.prefix_ok(P, script, r)
            row[m]["certified_lines"], row[m]["certified_wrong"] = c if c else (None, None)
    return row


def steps(P, script, M, G, X):
    """The fourth test (same scoring as island_study.one) and the record per step with eight reference executions."""
    r = S.one(P, script, M, G, X)
    out = {"sample": "R", "article": P.name, "script": script, **{k: v for k, v in r.items() if k not in ("package", "topic", "wrong")}}
    if not r["judged"]:
        return out
    g, early, _ = step_run(P, script, "guarded")
    absent = P.all - P.hard
    ok, strict = (islands.certify(g, absent, M, G, X, early, P.all, frozenset(), s) for s in (False, True))
    tr = S.truth(P, script, S.REPS + S.MORE)
    d = [i + 1 for i, (x, st, e) in enumerate(tr) if st is not None and (len(x) != len(g[i].out) or any(x[j] != g[i].out[j] for j in st) or bool(e) != bool(g[i].error))]
    k = ok.index(False) if False in ok else len(ok)
    bits = lambda v: "".join("01"[bool(o)] for o in v)  # noqa: E731
    return {**out, "refused_steps": [i + 1 for i, q in enumerate(g) if q.refused], "certified": bits(ok), "strict": bits(strict), "reference": [len(x[0]) for x in tr], "monitored": [len(q.out) for q in g], "differs": d,
            "open": [i + 1 for i, x in enumerate(tr) if x[1] is None], "errors": {str(i + 1): [bool(q.error), bool(tr[i][2])] for i, q in enumerate(g) if q.error or tr[i][2]}, "conditional": sum(ok[k:]),
            "false_steps": [{"step": i, "monitored": g[i - 1].out[:3], "reference": tr[i - 1][0][:3], "monitored_error": g[i - 1].error, "reference_error": tr[i - 1][2]} for i in d if ok[i - 1]]}


def warm(tasks, jobs):
    """Make runs in advance and in parallel: (function, arguments)."""
    def g(x):
        try:
            x[0](*x[1:])
        except Exception:
            print("EXC", x[1:], traceback.format_exc()[-500:], flush=True)
    with ThreadPoolExecutor(jobs) as ex:
        list(ex.map(g, tasks))
    print("warm", len(tasks), flush=True)


def articles():
    ix = cran.index()
    inst = {p.name for p in (W / "lib").iterdir() if (p / "DESCRIPTION").exists()} if (W / "lib").exists() else set()
    return ix, inst, [a for a in map(json.loads, open(RES / "scripts.jsonl")) if a["scripts"]]


def pool(todo, out, f, jobs):
    done = {(r["article"], r["script"]) for r in map(json.loads, open(out))} if out.exists() else set()

    def g(x):
        if (x[0].name, x[1]) in done:
            return
        try:
            r = f(*x)
            with L, open(out, "a") as h:
                h.write(json.dumps(r) + "\n")
            print(r["article"], r["script"], {k: v for k, v in r.items() if k in ("complete", "wall_s", "beyond", "judged", "n_wrong", "ok_lines", "lines")}, {m: (r[m]["status"], r[m].get("n_differ")) for m in ("default", "guarded") if m in r}, flush=True)
        except Exception:
            print("EXC", x[0].name, x[1], traceback.format_exc()[-700:], flush=True)
    with ThreadPoolExecutor(jobs) as ex:
        list(ex.map(g, todo))
    print("DONE", flush=True)


def main():
    a = argparse.ArgumentParser()
    a.add_argument("what")
    a.add_argument("--jobs", type=int, default=12)
    a.add_argument("--limit", type=int, default=0)
    a = a.parse_args()
    ix, inst, A = articles()
    if a.what == "install":
        names = sorted({p for x in A for p in x["named"]} & set(ix))
        lost = cran.install(ix, names)
        sys.exit(f"{len(lost)} downloads failed; run the command again: {lost[:20]}" if lost else 0)
    cran.complete_library()
    P = [Art(ix, x, inst) for x in A]
    todo = [(p, s) for p in P for s in p.scripts][: a.limit or None]
    if a.what == "run":
        warm([(p.run, s, "complete", 0) for p, s in todo], a.jobs)
        el = [(p, s, r) for p, s in todo for r in [p.run(s, "complete", 0)] if r["status"] == "ok"]
        warm([(p.run, s, m, i) for p, s, r in el for m, i in [("default", 0), ("complete", 1), ("complete", 2)] + [("guarded", 0)] * bool(r["beyond"])], a.jobs)
        again = [f.parent for p, s, r in el for f in (p.d / "runs").glob("*/rec.json") if json.loads(f.read_text())["status"] == "timeout" and str(f.parent) != r["path"] and not (f.parent / "second").exists()]  # A2
        ours = {str(p.d / "runs" / hashlib.sha256(json.dumps([s, m, i]).encode()).hexdigest()[:16]): (p, s, m, i) for p, s, r in el for m, i in [("default", 0), ("guarded", 0)] + [("complete", i) for i in range(1, 8)]}
        print("second attempt:", len(set(map(str, again)) & set(ours)), flush=True)

        def second(p, s, m, i):
            d = p.d / "runs" / hashlib.sha256(json.dumps([s, m, i]).encode()).hexdigest()[:16]
            shutil.rmtree(d)
            p.run(s, m, i)
            (d / "second").write_text("")
        warm([(second, *ours[k]) for k in sorted(set(map(str, again)) & set(ours))], min(4, a.jobs))
        return pool(todo, RES / "rows.jsonl", one, a.jobs)
    M, G, X = S.meta(inst)
    req = {(r["article"], r["script"]) for r in map(json.loads, open(RES / "rows.jsonl")) if r["used"] and r["beyond"]}
    todo = [x for x in todo if (x[0].name, x[1]) in req]
    warm([(step_run, p, s, m, i) for p, s in todo for m, i in [("guarded", 0)] + [("complete", i) for i in range(S.REPS + S.MORE)]], a.jobs)
    pool(todo, RES / "steps.jsonl", lambda p, s: steps(p, s, M, G, X), a.jobs)


if __name__ == "__main__":
    main()

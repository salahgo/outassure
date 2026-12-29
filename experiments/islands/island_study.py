"""TK14 (D143): certified islands on flagged CRAN examples, against the certified prefix.
usage: island_study.py ROWS OUT [--jobs 16]     (ROWS: rows.jsonl of a CRAN sample; OUT: one line per flagged example)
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

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "cran"))
import study as cran  # noqa: E402  (this file is run as a script, so `study` is the CRAN module)
from outassure import islands, sandbox, user  # noqa: E402
from outassure.record import STRACE  # noqa: E402

W, RES0 = cran.W, cran.ROOT / "results/islands"
RUNNER = cran.ROOT / "src/outassure/runner.R"
REPS, MORE = 3, 5
L = threading.Lock()


def meta(inst) -> tuple[dict, set, set]:
    f = W / "meta.json"
    have = json.loads(f.read_text()) if f.exists() else {"p": {}, "g": [], "x": []}
    todo = sorted(inst - set(have["p"]))
    if todo or not have.get("x"):
        (W / "todo.txt").write_text("\n".join(todo))
        code = r'''j <- function(x) paste0("[", paste(encodeString(as.character(x), quote='"', justify="none"), collapse=","), "]")
        for (p in readLines("/w/todo.txt")) { f <- file.path("/tk/all", p, "Meta/nsInfo.rds"); n <- if (file.exists(f)) readRDS(f) else list()
          d <- file.path("/tk/all", p, "Meta/data.rds"); dt <- if (file.exists(d)) sub(" .*", "", readRDS(d)[, 1]) else character()
          m <- n$S3methods; k <- readRDS(file.path("/tk/all", p, "Meta/package.rds"))
          cat(p, "\t", j(c(n$exports, dt)), "\t", length(n$exportPatterns) > 0, "\t", j(if (length(m)) m[, 1]), "\t", j(if (length(m)) m[, 2]), "\t", j(names(k$Depends)), "\t",
              j(c(names(k$Depends), names(k$Imports))), "\n", sep = "") }
        cat("@G\t", j(unique(c(names(.knownS3Generics), .S3PrimitiveGenerics, "str", "summary", "plot", "Ops", "Math", "Summary", "head", "tail", "all.equal"))), "\n", sep = "")
        cat("@X\t", j(unique(c(getNamespaceExports("graphics"), getNamespaceExports("grid"), grep("^dev[.]|^recordPlot|^replayPlot", getNamespaceExports("grDevices"), value = TRUE)))), "\n", sep = "")'''
        r = subprocess.run(["docker", "run", "--rm", "-u", user(), "-v", f"{W}/lib:/tk/all:ro", "-v", f"{W}:/w:ro", cran.IMG, "Rscript", "--vanilla", "-e", code], capture_output=True, text=True, errors="replace")
        for l in r.stdout.splitlines():
            c = l.split("\t")
            lo = lambda s: json.loads(s.replace("\\'", "'"), strict=False)  # noqa: E731
            if c[0] == "@G":
                have["g"] = lo(c[1])
            elif c[0] == "@X":
                have["x"] = lo(c[1])
            elif len(c) == 7:
                try:
                    have["p"][c[0]] = {"exports": None if c[2] == "TRUE" else lo(c[1]), "methods": list(zip(lo(c[3]), lo(c[4]))), "attaches": lo(c[5]), "needs": lo(c[6])}
                except ValueError:
                    have["p"][c[0]] = {"exports": None, "methods": [], "attaches": [], "needs": []}
        f.write_text(json.dumps(have))
        print("metadata", len(have["p"]), "generics", len(have["g"]), r.stderr[-200:])
    m = {p: {"exports": None if v["exports"] is None else set(v["exports"]), "methods": {tuple(x) for x in v["methods"]}, "attaches": set(v["attaches"]), "needs": set(v["needs"])}
         for p, v in have["p"].items()}
    for p in m:  # attaching a package attaches what it depends on, transitively
        todo, seen = list(m[p]["attaches"]), set()
        while todo:
            q = todo.pop()
            if q in m and q not in seen:
                seen.add(q)
                todo += m[q]["attaches"]
        m[p]["attaches_all"] = seen
    for p in m:
        m[p]["attaches"] = m[p]["attaches_all"]
    return m, set(have["g"]), set(have["x"])


def script(P, topic) -> str:
    f = P.d / "ex" / f"{topic}.R"
    if not f.exists():
        f.parent.mkdir(exist_ok=True)
        subprocess.run(["docker", "run", "--rm", "--network", "none", "-u", user(), "-v", f"{W}/lib:/tk/all:ro", "-v", f"{f.parent}:/o", cran.IMG, "Rscript", "--vanilla", "-e",
                        f'db <- tools::Rd_db("{P.name}", lib.loc="/tk/all"); for (n in names(db)) tools::Rd2ex(db[[n]], file.path("/o", sub("[.]Rd$", ".R", n)))'], capture_output=True)
    t = f.read_text(errors="replace")
    return f"library({P.name})\noptions(device.ask.default = FALSE)\nset.seed(1)\n{t}\n"


def run(P, topic, mode, rep=0):
    """(steps, early, status): steps of the instrumented run, refusals located."""
    key = hashlib.sha256(json.dumps(["islands4" if mode == "guarded" else "islands3", topic, mode, rep]).encode()).hexdigest()[:16]
    out = P.d / "islands" / key
    if not (out / "done").exists():
        shutil.rmtree(out, ignore_errors=True)
        (out / "wd").mkdir(parents=True)
        (out / "script.R").write_text(script(P, topic))
        name = f"tk-{os.getpid()}-{uuid.uuid4().hex[:10]}"
        env = {"HOME": "/tmp", "R_LIBS": "/tk/lib", "LANG": "en_US.UTF-8", "TZ": "UTC", "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "COLUMNS": "80", "NO_COLOR": "1", "R_DEFAULT_INTERNET_TIMEOUT": "5"}
        m = [(str(W / "lib"), "/tk/all", "ro"), (str(P.view(mode)), "/tk/lib", "ro"), (str(out), "/tk/out", "rw"), (str(RUNNER), "/tk/runner.R", "ro")]
        if mode == "guarded":
            m.append((str(W / "shadow"), "/tk/sh", "ro"))
        cmd = sandbox.container(m, name, env, cran.IMG, cwd="/tk/out/wd")
        i = cmd.index(f"{sandbox.SRC}:{sandbox.SRC}:ro")
        del cmd[i - 1:i + 1]
        st = "ok"
        try:
            p = subprocess.run([*cmd, *STRACE, "-o", "/tk/out/strace.txt", "Rscript", "--vanilla", "/tk/runner.R", "/tk/out/script.R", "/tk/out"], capture_output=True, timeout=cran.TIME * 4)
            if p.returncode:
                st = "error " + p.stderr.decode(errors="replace")[-200:]
        except subprocess.TimeoutExpired:
            subprocess.run(["docker", "kill", name], capture_output=True)
            st = "timeout"
        keep = []
        if (out / "strace.txt").exists():
            with open(out / "strace.txt", errors="surrogateescape") as f:
                keep = [l for l in f if "/tk/mark/" in l or "EACCES" in l or "EPERM" in l or "unfinished" in l or "resumed" in l or "/tk/out/wd" in l or '"/tmp/' in l or "</tmp" in l]
            (out / "strace.txt").unlink()
        with gzip.open(out / "events.gz", "wt", errors="surrogateescape") as f:
            f.writelines(keep)
        shutil.rmtree(out / "wd", ignore_errors=True)
        (out / "done").write_text(st)
    steps = islands.read_steps((out / "steps.txt").read_text(errors="replace")) if (out / "steps.txt").exists() else []
    with gzip.open(out / "events.gz", "rt", errors="surrogateescape") as f:
        early = islands.locate(f, steps, "/tk/out/wd")
    return steps, early, (out / "done").read_text()


def truth(P, topic, reps):
    """Per step of the complete run: (lines, stable positions or None, error)."""
    R = [run(P, topic, "complete", i)[0] for i in range(reps)]
    n = min(map(len, R))
    out = []
    for i in range(n):
        o = [r[i].out for r in R]
        st = None if len({len(x) for x in o}) > 1 else {j for j in range(len(o[0])) if all(x[j] == o[0][j] for x in o)}
        out.append((o[0], st, R[0][i].error))
    return out


def one(P, topic, M, G, X):
    absent = P.all - P.hard
    g, early, st = run(P, topic, "guarded")
    ok = islands.certify(g, absent, M, G, X, early, P.all)
    t = truth(P, topic, REPS)
    row = {"package": P.name, "topic": topic, "status": st, "steps": len(t), "steps_guarded": len(g), "early": early}
    if len(t) != len(g) or not t:
        return {**row, "judged": False}

    def wrong(t):
        w = []
        for i, (lines, stable, err) in enumerate(t):
            if ok[i] and stable is not None and (len(lines) != len(g[i].out) or any(lines[j] != g[i].out[j] for j in stable) or bool(err) != bool(g[i].error)):
                w.append(i)
        return w
    w = wrong(t)
    if w:
        t = truth(P, topic, REPS + MORE)
        w = wrong(t)
    pre = ok.index(False) if False in ok else len(ok)
    n = [len(x[0]) for x in t]
    first_error = next((i for i, s in enumerate(g) if s.error), len(g))
    return {**row, "judged": True, "refused": sum(s.refused for s in g), "ok": sum(ok), "prefix_steps": pre, "lines": sum(n), "ok_lines": sum(a for a, b in zip(n, ok) if b), "prefix_lines": sum(n[:pre]),
            "stops_at": first_error, "same_lines": sum(a for a, x, s in zip(n, t, g) if x[0] == s.out), "wrong": [[i, g[i].out[:3], t[i][0][:3], t[i][2], g[i].error] for i in w[:3]], "n_wrong": len(w)}


def main():
    a = argparse.ArgumentParser()
    a.add_argument("rows")
    a.add_argument("out")
    a.add_argument("--jobs", type=int, default=16)
    a.add_argument("--limit", type=int, default=0)
    a = a.parse_args()
    ix = cran.index()
    inst = {p.name for p in (W / "lib").iterdir() if (p / "DESCRIPTION").exists()}
    M, G, X = meta(inst)
    todo = [(r["package"], r["topic"]) for r in map(json.loads, open(cran.ROOT / a.rows)) if r.get("beyond") and r["used"]]
    if a.limit:
        todo = todo[:: max(1, len(todo) // a.limit)]
    Ps = {n: cran.Pkg(ix, n, inst) for n in {p for p, _ in todo}}
    for n in Ps:
        script(Ps[n], next(t for p, t in todo if p == n))
    out = []

    def f(x):
        try:
            out.append(one(Ps[x[0]], x[1], M, G, X))
        except Exception:
            print("EXC", x, traceback.format_exc()[-500:], flush=True)
    t0 = time.time()
    with ThreadPoolExecutor(a.jobs) as ex:
        list(ex.map(f, todo))
    RES0.mkdir(parents=True, exist_ok=True)
    (cran.ROOT / a.out).write_text("".join(json.dumps(r) + "\n" for r in out))
    j = [r for r in out if r["judged"] and r["lines"]]
    print("examples", len(todo), "judged", len(j), "wrong", sum(r["n_wrong"] > 0 for r in j), "of", len({r["package"] for r in j}), "packages", round(time.time() - t0), "s")
    if not j:
        return
    import collections
    import statistics as S
    for k in ("prefix_lines", "ok_lines", "same_lines"):
        per = collections.defaultdict(list)
        for r in j:
            per[r["package"]].append(r[k] / r["lines"])
        print(k, round(S.mean(S.mean(v) for v in per.values()), 3))
    for r in j:
        if r["n_wrong"]:
            print("  WRONG", r["package"], r["topic"], r["wrong"][:1])


if __name__ == "__main__":
    main()

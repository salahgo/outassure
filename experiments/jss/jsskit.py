"""Execution of the second corpus: R scripts and package examples in complete and partial copies (protocol D141)."""
from __future__ import annotations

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
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "experiments")]
from outassure import package, sandbox, user, workdir  # noqa: E402
from outassure.record import STRACE, Trace, parse_file  # noqa: E402

W = workdir("jss")
RES = ROOT / "results/jss"
IMG = "outassure/r:1"
LIB, STATE, OUT = "/tk/lib", "/tk/state", "/tk/out"
LIMIT = 600
META = re.compile(r"^[^/]+/(DESCRIPTION|Meta/.*|INDEX|MD5)$")
_lk = threading.Lock()
_locks: dict = {}


def lock(k):
    with _lk:
        return _locks.setdefault(k, threading.Lock())


def run(argv: list[str], state: Path, lib: Path, out: Path, timeout=LIMIT * 3, keep=False) -> dict:
    """Run argv with ``state`` (writable private copy) and ``lib`` (read-only); returns status, output lines, trace."""
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    name = f"tk-{os.getpid()}-{uuid.uuid4().hex[:10]}"
    env = {"HOME": "/tmp", "R_LIBS": LIB, "LANG": "en_US.UTF-8", "TZ": "UTC", "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1",
           "R_DEFAULT_INTERNET_TIMEOUT": "5", "DISPLAY": "", "COLUMNS": "80", "NO_COLOR": "1"}
    cmd = sandbox.container([(str(state), STATE, "rw"), (str(lib), LIB, "ro"), (str(out), OUT, "rw")], name, env, IMG, cwd=STATE)
    cmd = [x for x in cmd if x != f"{sandbox.SRC}:{sandbox.SRC}:ro"]
    while "-v" in cmd and not re.match(r"^/", cmd[cmd.index("-v") + 1]):
        i = cmd.index("-v")
        del cmd[i]
    t0 = time.perf_counter()
    try:
        p = subprocess.run([*cmd, *STRACE, "-o", f"{OUT}/strace.txt", *argv], capture_output=True, text=True, timeout=timeout, errors="replace")
        status, so, se = ("ok" if p.returncode == 0 else "error"), p.stdout, p.stderr
    except subprocess.TimeoutExpired:
        subprocess.run(["docker", "kill", name], capture_output=True)
        status, so, se = "timeout", "", ""
    wall = time.perf_counter() - t0
    tr = parse_file(out / "strace.txt", STATE, keep)
    return {"status": status, "stdout": so, "stderr": se[-1500:], "wall_s": round(wall, 2), "trace": tr}


class JCase:
    runs_in, keep = "runs", False  # directory of new runs; whether raw traces are kept (D164)

    def __init__(self, rec: dict):
        self.r, self.id, self.pkg = rec, rec["id"], rec["package"]
        self.d = W / "cases" / rec["id"]
        self.log = RES / "runs" / f"{self.id}.jsonl"
        self.log.parent.mkdir(parents=True, exist_ok=True)
        self.done = {x["key"]: x for x in map(json.loads, open(self.log))} if self.log.exists() else {}
        # the package under study is supplied by each version; a copy pulled in by a dependency is ignored
        self.lib_entries = {f: e for f, e in package.scan(self.d / "lib").items() if f.split("/")[0] != self.pkg}
        self.state_entries = package.scan(self.d / "state")
        self._tr = {}
        self._dep = None

    # -- experiments ------------------------------------------------------------------
    def argv(self, exp: str) -> list[str]:
        if exp.startswith("script:"):
            s = exp[7:]
            wd = os.path.dirname(s)
            code = (f"setwd({json.dumps(os.path.join(STATE, wd))}); options(browser=\"false\", device.ask.default=FALSE); "
                    f"source({json.dumps(os.path.basename(s))}, echo=TRUE, max.deparse.length=Inf, encoding=\"UTF-8\")")
        else:
            code = f"library({self.pkg}); options(device.ask.default=FALSE); set.seed(1); example({json.dumps(exp[8:])}, package={json.dumps(self.pkg)}, ask=FALSE, echo=TRUE)"
        return ["Rscript", "--vanilla", "-e", code]

    # -- trees -------------------------------------------------------------------------
    def lib_tree(self, version: str, keep, mode: str, dirs=()) -> Path:
        """Library = dependencies (kept files or shadows) + the complete files of the package at ``version``."""
        h = hashlib.sha256(json.dumps([version, None if keep is None else sorted(keep), mode, sorted(dirs) if mode == "bare" and keep is not None else []]).encode()).hexdigest()[:16]
        t = self.d / "trees" / h
        with lock(str(t)):
            if not t.exists():
                t.parent.mkdir(exist_ok=True)
                tmp = Path(str(t) + ".b")
                shutil.rmtree(tmp, ignore_errors=True)
                package.build(self.d / "lib", tmp, keep, mode, self.lib_entries, dirs_seen=set(dirs))
                shutil.copytree(self.d / "pkg" / version / self.pkg, tmp / self.pkg, copy_function=os.link, dirs_exist_ok=True, symlinks=True)
                os.rename(tmp, t)
        return t

    def execute(self, version, exp, keep_lib=None, keep_state=None, mode="full", dirs=((), ()), rep=0) -> dict:
        fm = "shadow" if mode in ("shadow", "guarded") else "bare"
        part = keep_lib is not None or keep_state is not None
        key = hashlib.sha256(json.dumps([version, exp, None if keep_lib is None else sorted(keep_lib), None if keep_state is None else sorted(keep_state),
                                         fm if part else "full", [sorted(x) for x in dirs] if part and fm == "bare" else [], rep]).encode()).hexdigest()[:20]
        with lock((self.id, key)):
            if key in self.done:
                return self.done[key]
            lib = self.lib_tree(version, keep_lib, fm if keep_lib is not None else "full", dirs[0])
            out = self.d / self.runs_in / key
            st = self.d / "tmp" / key
            shutil.rmtree(st, ignore_errors=True)
            st.parent.mkdir(exist_ok=True)
            package.build(self.d / "state", st, keep_state, fm if keep_state is not None else "full", self.state_entries, link=False, dirs_seen=set(dirs[1]))
            r = run(self.argv(exp), st, lib, out, keep=self.keep)
            subprocess.run(["chmod", "-R", "u+rwX", str(st)])
            shutil.rmtree(st, ignore_errors=True)
            tr = r["trace"]
            with gzip.open(out / "trace.json.gz", "wt") as f:
                json.dump({k: ([p for p in v if p.startswith((STATE, LIB))] if isinstance(v, list) and k not in ("denied", "network") else v)
                           for k, v in tr.to_json().items()}, f)
            with gzip.open(out / "stdout.gz", "wt") as f:
                f.write(r["stdout"])
            rec = {"key": key, "version": version, "exp": exp, "mode": fm if part else "full", "rep": rep, "in": self.runs_in, "status": r["status"], "lines": r["stdout"].count("\n"),
                   "sha": hashlib.sha256(r["stdout"].encode()).hexdigest()[:20], "wall_s": r["wall_s"], "flags": sandbox.flagged(tr), "network": sorted(tr.network)[:3],
                   "stderr": r["stderr"][-400:] if r["status"] != "ok" else None}
            with _lk:
                with open(self.log, "a") as f:
                    f.write(json.dumps(rec) + "\n")
                self.done[key] = rec
            return rec

    def stdout(self, rec) -> list[str]:
        with gzip.open(self.d / rec.get("in", "runs") / rec["key"] / "stdout.gz", "rt") as f:
            return f.read().split("\n")

    def trace(self, rec) -> Trace:
        if rec["key"] not in self._tr:
            with gzip.open(self.d / rec.get("in", "runs") / rec["key"] / "trace.json.gz", "rt") as f:
                self._tr[rec["key"]] = Trace.from_json(json.load(f))
        return self._tr[rec["key"]]

    # -- package kinds ---------------------------------------------------------------------
    def deps(self) -> dict[str, set]:
        if self._dep is None:
            dep = {}
            for p in (self.d / "lib").iterdir():
                if (p / "DESCRIPTION").exists():
                    t = re.sub(r"\n[ \t]+", " ", (p / "DESCRIPTION").read_text(errors="replace"))
                    dep[p.name] = {re.sub(r"[\s(].*", "", y.strip()) for f in ("Depends", "Imports", "LinkingTo") for m in [re.search(rf"^{f}:(.*)$", t, re.M)] if m
                                         for y in m[1].split(",")} - {"", "R"}
            self._dep = dep  # assigned once complete: worker threads read it
        return self._dep

    def kept(self, traces: list[Trace], mode: str):
        """(library files, state files, directories) shipped by a package made from ``traces``."""
        files = {f for f, e in self.lib_entries.items() if e[0] == "f"}
        rel = lambda s, root: {p[len(root) + 1:] for p in s if p.startswith(root + "/")}  # noqa: E731
        reads = set().union(*(rel(t.reads, LIB) for t in traces))
        stats = set().union(*(rel(t.stats, LIB) for t in traces))
        dirs = (stats | set().union(*(rel(t.dirs, LIB) for t in traces)),
                set().union(*(rel(t.stats, STATE) | rel(t.dirs, STATE) for t in traces)))
        if mode in ("shadow", "bare"):
            sr = set().union(*(rel(t.reads, STATE) | rel(t.stats, STATE) for t in traces))
            return (reads | stats) & files, sr & {f for f, e in self.state_entries.items() if e[0] == "f"}, dirs
        use = {f.split("/")[0] for f in reads if not META.match(f)} & set(self.deps())
        todo = list(use)
        while todo:
            for q in self.deps()[todo.pop()]:
                if q in self.deps() and q not in use:
                    use.add(q)
                    todo.append(q)
        k = {f for f in files if f.split("/")[0] in use or (mode == "guarded" and META.match(f))}
        return k, None, dirs

    def predict(self, full: dict, keep_lib, keep_state) -> list[str]:
        t = self.trace(full)
        rel = lambda s, root: {p[len(root) + 1:] for p in s if p.startswith(root + "/")}  # noqa: E731
        out = [f for f in rel(t.reads, LIB) if f in self.lib_entries and self.lib_entries[f][0] == "f" and keep_lib is not None and f not in keep_lib]
        out += [f for f in rel(t.reads, STATE) if f in self.state_entries and self.state_entries[f][0] == "f" and keep_state is not None and f not in keep_state]
        return sorted(out)


def first_run(rec: dict) -> dict:
    """Last enrolment step: at least one script of the article runs to completion offline at the published version."""
    from enrol import Exclude
    x = JCase(rec)
    ok, why = [], ""
    for s in rec["scripts"][:8]:
        r = x.execute(rec["versions"][0][0], "script:" + s)
        if r["status"] == "ok" and r["wall_s"] <= LIMIT:
            ok.append(s)
        elif r["status"] == "ok":
            why = "over 10 minutes"
        else:
            why = r["status"] + " " + (r["stderr"] or "")[-160:]
    if not ok:
        raise Exclude("5 no script completes: " + why)
    return {"runnable": ok}

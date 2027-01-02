"""TK12 (D142): how often do R packages lose results silently when suggested packages are absent, and what does a guarded installation certify?

frame    all CRAN packages of the snapshot that suggest at least one CRAN package, in hash order
install  one library with the sample's packages, their dependencies, suggestions, and the suggestions' dependencies
run      every documented example (at most 20 per package, hash order): complete; and where the complete run reads a file that a default
         installation lacks: default installation (hard dependencies only) and guarded installation (the same plus shadows)
usage: study.py frame|install|run|analyse [--n 400] [--jobs 16] [--dev]
"""
from __future__ import annotations

import argparse
import collections
import gzip
import hashlib
import json
import os
import random
import re
import shutil
import subprocess
import sys
import threading
import time
import traceback
import urllib.request
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "experiments")]
from outassure import package, sandbox, user, workdir  # noqa: E402
from outassure.record import STRACE_OUT, parse_file  # noqa: E402

W = workdir("cran")
RES = ROOT / "results/cran"
IMG, SNAP = "outassure/r:1", "2024-10-15"
REPO = f"https://packagemanager.posit.co/cran/__linux__/jammy/{SNAP}"
META = re.compile(r"^(DESCRIPTION|Meta/.*|INDEX|MD5)$")
BASE = set("base compiler datasets graphics grDevices grid methods parallel splines stats stats4 tcltk tools utils boot class cluster codetools foreign KernSmooth lattice "
           "MASS Matrix mgcv nlme nnet rpart spatial survival".split())
TOPICS, TIME, REPS, MORE = 20, 60, 3, 5
L = threading.Lock()


def index() -> dict:
    p = W / "PACKAGES"
    if not p.exists():
        W.mkdir(parents=True, exist_ok=True)
        p.write_bytes(urllib.request.urlopen(f"https://packagemanager.posit.co/cran/{SNAP}/src/contrib/PACKAGES", timeout=120).read())
    out = {}
    for b in p.read_text(errors="replace").split("\n\n"):
        b = re.sub(r"\n[ \t]+", " ", b)
        f = dict(m.groups() for m in re.finditer(r"^([\w@]+): ?(.*)$", b, re.M))
        if "Package" in f:
            dep = lambda k: {re.sub(r"[\s(].*", "", x.strip()) for x in f.get(k, "").split(",")} - {"", "R"}  # noqa: E731
            out[f["Package"]] = {"hard": dep("Depends") | dep("Imports") | dep("LinkingTo"), "sug": dep("Suggests"), "version": f.get("Version")}
    return out


def closure(ix, roots):
    out, todo = set(), list(roots)
    while todo:
        p = todo.pop()
        if p not in out:
            out.add(p)
            todo += [q for q in ix.get(p, {"hard": ()})["hard"] if q not in out]
    return out


def sample(ix, n, dev, skip=0):
    fr = sorted((p for p, d in ix.items() if (d["sug"] - BASE) & set(ix)), key=lambda p: hashlib.sha256(("D142" + p).encode()).hexdigest())
    return fr, (fr[-10:] if dev else fr[skip:skip + n])


class Pkg:
    runs_in, keep, watch = "runs", False, None  # directory of the runs; whether raw traces are kept (D164); library whose failed lookups are recorded (D166)

    def __init__(self, ix, name, inst):
        self.name, self.d = name, W / "pkgs" / name
        self.hard = (closure(ix, [name]) - BASE) & inst
        self.all = (self.hard | (closure(ix, ix[name]["sug"]) - BASE)) & inst
        self.missing = sorted(((ix[name]["sug"] | ix[name]["hard"]) - BASE - {name}) - inst)
        self.runs = {}
        self.d.mkdir(parents=True, exist_ok=True)

    def view(self, mode):
        v = self.d / mode
        if not v.exists():
            t = Path(str(v) + f".{uuid.uuid4().hex[:6]}")
            t.mkdir()
            for p in sorted(self.all if mode != "default" else self.hard):
                os.symlink(f"/tk/{'all' if mode == 'complete' or p in self.hard else 'sh'}/{p}", t / p)
            try:
                t.rename(v)
            except OSError:
                shutil.rmtree(t)
        return v

    def topics(self):
        f = self.d / "topics.json"
        if not f.exists():
            p = subprocess.run(["docker", "run", "--rm", "--network", "none", "-u", user(), "-v", f"{W}/lib:/tk/all:ro", IMG, "Rscript", "--vanilla", "-e",
                                f'db <- tools::Rd_db("{self.name}", lib.loc="/tk/all"); for (n in names(db)) {{ t <- tempfile(); tools::Rd2ex(db[[n]], t); if (file.exists(t)) cat("TOPIC", sub("[.]Rd$", "", n), "\\n") }}'],
                               capture_output=True, text=True, errors="replace")
            t = [l.split()[1] for l in p.stdout.splitlines() if l.startswith("TOPIC ")]
            f.write_text(json.dumps(sorted(t, key=lambda t: hashlib.sha256((self.name + t).encode()).hexdigest())[:TOPICS]))
        return json.loads(f.read_text())

    def run(self, topic, mode, rep=0):
        key = hashlib.sha256(json.dumps([topic, mode, rep]).encode()).hexdigest()[:16]
        out = self.d / self.runs_in / key
        if (out / "rec.json").exists():
            rec = json.loads((out / "rec.json").read_text())
        else:
            shutil.rmtree(out, ignore_errors=True)
            (out / "wd").mkdir(parents=True)
            name = f"tk-{os.getpid()}-{uuid.uuid4().hex[:10]}"
            env = {"HOME": "/tmp", "R_LIBS": "/tk/lib", "LANG": "en_US.UTF-8", "TZ": "UTC", "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "COLUMNS": "80", "NO_COLOR": "1",
                   "R_DEFAULT_INTERNET_TIMEOUT": "5"}
            m = [(str(W / "lib"), "/tk/all", "ro"), (str(self.view(mode)), "/tk/lib", "ro"), (str(out), "/tk/out", "rw")]
            if mode == "guarded":
                m.append((str(W / "shadow"), "/tk/sh", "ro"))
            cmd = [x for x in sandbox.container(m, name, env, IMG, cwd="/tk/out/wd")]
            i = cmd.index(f"{sandbox.SRC}:{sandbox.SRC}:ro")
            del cmd[i - 1:i + 1]
            code = f"library({self.name}); options(device.ask.default=FALSE); set.seed(1); example({json.dumps(topic)}, package={json.dumps(self.name)}, ask=FALSE, echo=TRUE)"
            t0 = time.time()
            try:
                p = subprocess.run([*cmd, *STRACE_OUT, "-o", "/tk/out/strace.txt", "stdbuf", "-oL", "Rscript", "--vanilla", "-e", code], capture_output=True, timeout=TIME * 3)
                st, so, se = "ok" if p.returncode == 0 else "error", p.stdout, p.stderr.decode(errors="replace")
            except subprocess.TimeoutExpired:
                subprocess.run(["docker", "kill", name], capture_output=True)
                st, so, se = "timeout", b"", ""
            tr = parse_file(out / "strace.txt", "/tk/out/wd", self.keep, self.watch)
            shutil.rmtree(out / "wd", ignore_errors=True)
            extra = sorted({p for p in tr.reads if p.startswith("/tk/all/") and p.split("/")[3] not in self.hard and not META.match("/".join(p.split("/")[4:]))})
            with gzip.open(out / "stdout.gz", "wb") as f:
                f.write(so)
            with gzip.open(out / "stderr.gz", "wb") as f:
                f.write(se.encode())
            rec = {"status": st, "wall_s": round(time.time() - t0, 2), "bytes": len(so), "certified": tr.certified, "flags": sandbox.flagged(tr)[:20], "n_flags": len(sandbox.flagged(tr)),
                   "first": next((p for p in tr.refusals if sandbox.concerns_package(p)), None), "beyond": len(extra), "beyond_pkgs": sorted({p.split("/")[3] for p in extra}), "stderr": se[-300:], **({"asked": tr.asked, "listed": tr.listed} if self.watch else {})}
            (out / "rec.json").write_text(json.dumps(rec))
        rec["path"] = str(out)
        return rec


def text(rec) -> bytes:
    with gzip.open(Path(rec["path"]) / "stdout.gz", "rb") as f:
        return f.read()


def stable(P, topic, reps):
    """Lines of the first complete run, and the positions on which all complete runs agree; None if they differ in length or fail."""
    R = [P.run(topic, "complete", i) for i in range(reps)]
    o = [text(r).split(b"\n") for r in R]
    if any(r["status"] != "ok" for r in R) or len({len(x) for x in o}) > 1:
        return o[0], None
    return o[0], {i for i in range(len(o[0])) if all(x[i] == o[0][i] for x in o)}


def compare(P, topic, rec):
    def diff(reps):
        ref, st = stable(P, topic, reps)
        if st is None:
            return None
        out = text(rec).split(b"\n")
        if len(out) != len(ref):
            return ["length %d -> %d" % (len(ref), len(out))]
        return ["%r -> %r" % (ref[i][:70], out[i][:70]) for i in sorted(st) if out[i] != ref[i]]
    d = diff(REPS)
    return diff(REPS + MORE) if d else d


def prefix_ok(P, topic, rec):
    """Do all complete lines inside the certified bytes equal the complete run's stable lines?  (lines checked, wrong)"""
    ref, st = stable(P, topic, REPS)
    if st is None:
        return None
    pre = text(rec)[:rec["certified"]].split(b"\n")[:-1]
    wrong = [i for i in range(len(pre)) if (i >= len(ref)) or (i in st and pre[i] != ref[i])]
    if wrong:
        ref, st = stable(P, topic, REPS + MORE)
        if st is None:
            return None
        wrong = [i for i in range(len(pre)) if (i >= len(ref)) or (i in st and pre[i] != ref[i])]
    return len(pre), len(wrong)


def one(P, topic):
    full = P.run(topic, "complete")
    row = {"package": P.name, "topic": topic, "complete": full["status"], "wall_s": full["wall_s"], "lines": text(full).count(b"\n"), "beyond": full["beyond"], "beyond_pkgs": full["beyond_pkgs"]}
    if full["status"] != "ok" or full["wall_s"] > TIME:
        row["used"] = False
        return row
    row["used"] = True
    control = random.Random(P.name + topic).random() < 0.05
    if not full["beyond"] and not control:
        return row
    row["control"] = control and not full["beyond"]
    for m in ("default", "guarded"):
        r = P.run(topic, m)
        row[m] = {"status": r["status"], "n_flags": r["n_flags"], "first": r["first"], "stderr": r["stderr"][-160:] if r["status"] != "ok" else None}
        if r["status"] == "ok":
            d = compare(P, topic, r)
            row[m]["n_differ"], row[m]["differ"] = (None, None) if d is None else (len(d), d[:4])
        if m == "guarded" and r["n_flags"]:
            c = prefix_ok(P, topic, r)
            row[m]["certified_lines"], row[m]["certified_wrong"] = c if c else (None, None)
    return row


def do_run(ix, names, inst, jobs):
    out = RES / "rows.jsonl"
    done = {json.loads(l)["package"] for l in open(out)} if out.exists() else set()

    def pkg(n):
        if n in done:
            return
        try:
            if n not in inst:
                rows = [{"package": n, "topic": None, "used": False, "complete": "not installed"}]
            else:
                P = Pkg(ix, n, inst)
                rows = [one(P, t) for t in P.topics()] or [{"package": n, "topic": None, "used": False, "complete": "no examples"}]
                for r in rows:
                    r["missing_suggests"] = P.missing
            with L, open(out, "a") as f:
                f.write("".join(json.dumps(r) + "\n" for r in rows))
            print(n, len(rows), sum(r["used"] for r in rows), sum(bool(r.get("beyond")) for r in rows), flush=True)
        except Exception:
            print("EXC", n, traceback.format_exc()[-600:], flush=True)
    with ThreadPoolExecutor(jobs) as ex:
        list(ex.map(pkg, names))


def install(ix, names):
    """One library with the packages, their dependencies and suggestions, and the suggestions' dependencies; and placeholders for all of them.
    Returns the packages whose download failed for another reason than that the snapshot does not serve them."""
    lib = W / "lib"
    lib.mkdir(parents=True, exist_ok=True)
    need = sorted((set().union(*(closure(ix, [n]) | closure(ix, ix[n]["sug"]) for n in names)) - BASE) & set(ix))
    print("packages", len(need), flush=True)
    todo = [p for p in need if not (lib / p / "DESCRIPTION").exists()]
    ua = {"User-Agent": "R/4.4.1 R (4.4.1 x86_64-pc-linux-gnu x86_64 linux-gnu)"}  # selects the binary builds of the snapshot
    import io
    import tarfile

    def get(p):
        for k in range(4):
            try:
                b = urllib.request.urlopen(urllib.request.Request(f"{REPO}/src/contrib/{p}_{ix[p]['version']}.tar.gz", headers=ua), timeout=60).read()
                t = lib / f".{p}.tmp"
                shutil.rmtree(t, ignore_errors=True)
                with tarfile.open(fileobj=io.BytesIO(b)) as z:
                    z.extractall(t, filter="data")
                if not (t / p / "Meta" / "package.rds").exists():
                    shutil.rmtree(t)
                    return "source only"
                (t / p).rename(lib / p)
                shutil.rmtree(t)
                return "ok"
            except Exception as e:
                err = repr(e)[:80]
                time.sleep(5 * (k + 1))
        if not err.startswith("<HTTPError"):
            lost.append(p)
        return err
    lost = []
    with ThreadPoolExecutor(12) as ex:
        for n, (p, r) in enumerate(zip(todo, ex.map(get, todo))):
            if r != "ok":
                print("FAIL", p, r, flush=True)
            if n % 200 == 0:
                print(n, "of", len(todo), flush=True)
    for p in lib.glob(".*.tmp"):
        shutil.rmtree(p, ignore_errors=True)
    # shadows of everything except names and metadata; metadata are hard links
    sh = W / "shadow"
    sh.mkdir(exist_ok=True)

    def shadow(p):
        if (lib / p / "DESCRIPTION").exists() and not (sh / p).exists():
            e = package.scan(lib / p)
            package.build(lib / p, sh / p, {f for f in e if META.match(f)}, "shadow", e)
    with ThreadPoolExecutor(8) as ex:
        list(ex.map(shadow, need))
    print("installed", sum((lib / p / "DESCRIPTION").exists() for p in need), "of", len(need), "shadows", len(list(sh.iterdir())))
    (W / "lost.json").write_text(json.dumps(sorted(lost)))
    return sorted(lost)


def complete_library():
    """Stop if the last installation lost a download: a script would then fail, or change its output, because of the network."""
    f = W / "lost.json"
    if f.exists() and (lost := json.loads(f.read_text())):
        sys.exit(f"{len(lost)} downloads failed ({', '.join(lost[:10])}); repeat install before the runs")


def main():
    global RES
    a = argparse.ArgumentParser()
    a.add_argument("what")
    a.add_argument("--n", type=int, default=400)
    a.add_argument("--jobs", type=int, default=16)
    a.add_argument("--dev", action="store_true")
    a.add_argument("--skip", type=int, default=0, help="400: the replication sample of D143")
    a = a.parse_args()
    ix = index()
    frame, names = sample(ix, a.n, a.dev, a.skip)
    if a.skip:
        RES = RES / f"skip{a.skip}"
        RES.mkdir(exist_ok=True)
    if a.what == "frame":
        (RES / ("sample_dev.json" if a.dev else "sample.json")).write_text(json.dumps({"snapshot": SNAP, "packages": len(ix), "frame": len(frame), "sample": names}, indent=0))
        print(len(ix), len(frame), names[:8])
        return
    if a.what == "install":
        lost = install(ix, names)
        sys.exit(f"{len(lost)} downloads failed; run the command again" if lost else 0)
    complete_library()
    lib = W / "lib"
    inst = {p.name for p in lib.iterdir() if (p / "DESCRIPTION").exists()}
    if a.what == "run":

        if a.dev:
            RES = RES / "dev"
            RES.mkdir(exist_ok=True)
        do_run(ix, names, inst, a.jobs)


if __name__ == "__main__":
    main()

"""Judges the default runs of the study with the command `stable` (D170).  -> results/stable/default_{cran,articles}.jsonl

usage: default_check.py cran|articles [--jobs 18] [--only PACKAGE,...]
stable.py found open questions by comparing paths with the directory of the library.  Here every script runs once more in the default installation, and the trace is judged by src/outassure/stable.py, which follows
paths as the kernel does.  Needs the work directories of the study.  Resumable; the traces are kept there, so that the judgement can be repeated (remove the output file)."""
import argparse
import gzip
import json
import os
import shutil
import subprocess
import sys
import threading
import traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import stable as S

cran, L = S.cran, threading.Lock()
INSIDE = r'''
import glob, gzip, json, sys
sys.path.insert(0, "/src")
from outassure.stable import installed, judge
libs = ["/tk/lib", "/usr/local/lib/R/site-library", "/usr/local/lib/R/library"]
have = installed(libs)
for f, cwd in json.load(sys.stdin):
    with gzip.open(f"/runs/{f}/strace.txt.gz", "rt", errors="surrogateescape") as t:
        print(json.dumps([f, judge(t, cwd, libs, have)]))
'''


def unit(P, scripts):
    q, m = S.installation(P, set(P.hard))
    q.runs_in, q.keep = "stable170", True
    R = {}
    for s in scripts:
        r = q.run(s, m)
        if not (Path(r["path"]) / "strace.txt.gz").exists():
            shutil.rmtree(r["path"])
            r = q.run(s, m)
        R[s] = r
    D = {Path(r["path"]).name: s for s, r in R.items() if (Path(r["path"]) / "strace.txt.gz").exists()}
    todo = [(k, os.path.normpath("/tk/out/wd/" + (os.path.dirname(s) if hasattr(P, "scripts") else ""))) for k, s in D.items()]
    p = subprocess.run(["docker", "run", "--rm", "-i", "--network", "none", "-u", cran.user(), "--memory", "8g", "-v", f"{cran.W}/lib:/tk/all:ro", "-v", f"{q.view(m)}:/tk/lib:ro", "-v", f"{q.d / q.runs_in}:/runs:ro", "-v", f"{cran.sandbox.SRC}:/src:ro", cran.IMG, "python3", "-c", INSIDE],
                       input=json.dumps(todo), capture_output=True, text=True, check=True)
    J = {D[k]: v for k, v in map(json.loads, p.stdout.splitlines())}
    return [{"unit": P.name, "script": s, "status": R[s]["status"], **{k: v for k, v in J.get(s, {"verdict": "no trace"}).items() if v or k == "verdict"}} for s in scripts]


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("corpus")
    a.add_argument("--jobs", type=int, default=18)
    a.add_argument("--only")
    a = a.parse_args()
    _, _, P, rows = S.setting(a.corpus)
    out = S.RES / f"default_{a.corpus}.jsonl"
    done = {json.loads(x)["unit"] for x in open(out)} if out.exists() else set()
    U = {}
    for n, s, _ in rows:
        if n not in done and (not a.only or n in a.only.split(",")):
            U.setdefault(n, []).append(s)
    print("units", len(U), "scripts", sum(map(len, U.values())), flush=True)
    c = [0]

    def f(n):
        try:
            r = unit(P[n], U[n])
            with L, open(out, "a") as h:
                h.writelines(json.dumps(x) + "\n" for x in r)
        except Exception:
            print("EXC", n, traceback.format_exc()[-500:], flush=True)
        with L:
            c[0] += 1
            if c[0] % 100 == 0:
                print(c[0], flush=True)
    with ThreadPoolExecutor(a.jobs) as ex:
        list(ex.map(f, U))
    print("DONE", flush=True)

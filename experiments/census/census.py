"""Counterfactual census of the snapshot (D165): every example of every package, without each optional package that a call asks for.  -> workdir census/out/ARM/PACKAGE.jsonl

usage: census.py --arm main|planted|dev|devplanted [--n N] [--skip N] [--jobs 18] [--only P,...]       Resumable: a package is done if its file ends with a record of kind "end".
Packages come in the order of a hash of their names, so that every prefix is a random sample.  The last DEV packages of the order serve for development and never enter a result.
"""
import argparse
import hashlib
import json
import os
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "cran"))
import study as cran  # noqa: E402

W, DEV, TOPICS, LIMIT = Path(os.environ.get("CENSUS_WORK") or cran.workdir("census")), 400, 20, 1800
FROZEN = Path(os.environ.get("CENSUS_CODE", HERE))  # a frozen copy of the R files during the census
L = threading.Lock()


def arms():
    """Directories of the second program: the study repeated all cells once (main2, main7), a replay has them in main."""
    return [d for d in ("main2", "main7") if (W / "absent" / d).exists()] or ["main"]


def order():
    if os.environ.get("CENSUS_ONLY"):  # a replay of a few packages
        return os.environ["CENSUS_ONLY"].split(",") + ["-"] * DEV
    p = sorted(d.name for d in (W / "lib").iterdir() if (d / "DESCRIPTION").exists() and d.name not in cran.BASE)
    return sorted(p, key=lambda n: hashlib.sha256(("D165" + n).encode()).hexdigest())


def finished(f):
    if not f.exists():
        return False
    with open(f, "rb") as h:
        h.seek(max(0, f.stat().st_size - 4000))
        t = h.read().decode(errors="replace").strip().split("\n")[-1]
    return '"kind":"end"' in t or '"not loadable"' in t or '"killed"' in t


def one(p, arm, seed):
    d = W / "out" / arm
    f = d / f"{p}.jsonl"
    if finished(f):
        return None
    f.unlink(missing_ok=True)
    name = "tk-cen-" + hashlib.sha256((arm + p).encode()).hexdigest()[:12]
    cmd = ["docker", "run", "--rm", "--name", name, "--network", "none", "--cap-drop", "ALL", "--security-opt", "no-new-privileges", "-u", cran.user(), "--memory", "8g", "--memory-swap", "8g", "--cpus", "1", "--pids-limit", "512",
           "--tmpfs", "/tmp:exec,size=3g"]
    for k, v in {"HOME": "/tmp", "R_LIBS": "/tk/all", "LANG": "en_US.UTF-8", "TZ": "UTC", "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "NO_COLOR": "1", "COLUMNS": "80", "INJECT": seed, "CONTROLS": "6" if arm.startswith("confirm") else "1", "R_DEFAULT_INTERNET_TIMEOUT": "5", "_R_CHECK_LENGTH_1_CONDITION_": "",
                 "MC_CORES": "1", "RCPP_PARALLEL_NUM_THREADS": "1"}.items():
        cmd += ["-e", f"{k}={v}"]
    for a, b, m in ((W / "lib", "/tk/all", "ro"), (W / "meta", "/tk/meta", "ro"), (FROZEN, "/tk/census", "ro"), (d, "/tk/out", "rw")):
        cmd += ["-v", f"{a}:{b}:{m}"]
    t0, why = time.time(), None
    try:
        r = subprocess.run([*cmd, cran.IMG, "Rscript", "--vanilla", "/tk/census/ablate.R", p, f"/tk/out/{p}.jsonl", str(TOPICS)], capture_output=True, timeout=LIMIT)
        if not finished(f):
            why = f"exit {r.returncode} " + r.stderr.decode(errors="replace")[-300:]
    except subprocess.TimeoutExpired:
        subprocess.run(["docker", "kill", name], capture_output=True)
        why = "time limit"
    if why:
        with open(f, "a") as h:
            h.write(json.dumps({"kind": "killed", "package": p, "why": why}).replace('": ', '":') + "\n")
    return p, round(time.time() - t0, 1), why


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--arm", required=True)
    a.add_argument("--n", type=int)
    a.add_argument("--skip", type=int, default=0)
    a.add_argument("--jobs", type=int, default=18)
    a.add_argument("--only")
    a = a.parse_args()
    o = order()
    P = o[-DEV:] if a.arm.startswith("dev") else o[:-DEV]
    P = a.only.split(",") if a.only else P[a.skip:][:a.n]
    (W / "out" / a.arm).mkdir(parents=True, exist_ok=True)
    seed = "1" if "planted" in a.arm else ""
    n, t0 = [0, 0], time.time()

    def f(p):
        r = one(p, a.arm, seed)
        with L:
            n[0] += 1
            if r and r[2]:
                n[1] += 1
                print("KILLED", p, r[1], r[2][:200].replace("\n", " "), flush=True)
            if n[0] % 200 == 0:
                print(n[0], "of", len(P), "killed", n[1], round(time.time() - t0), "s", flush=True)
    print("frame", len(o), "to do", len(P), flush=True)
    with ThreadPoolExecutor(a.jobs) as ex:
        list(ex.map(f, P))
    print("DONE", n, round(time.time() - t0), "s", flush=True)


if __name__ == "__main__":
    main()

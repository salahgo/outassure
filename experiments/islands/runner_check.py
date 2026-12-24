"""Runs of D152: the scripts of the step analysis without inspection (`bare`) and as ordinary Rscript runs (`plain`), and eight reference executions of the step runner for every script.
usage: runner_check.py [--limit N] [--jobs 18]     resumable; the runs are kept below work/cran, runner152.py evaluates them
"""
import argparse
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import island_study as I
from island_study import *  # noqa: F401,F403
from outassure.record import STRACE_OUT, parse  # noqa: E402

BARE = Path(__file__).resolve().parent / "bare_runner.R"
FILES = (("dev_v3", "A"), ("test_v1", "B"), ("test2_v2", "C"), ("test3", "D"))


def todo():
    return [(s, r) for f, s in FILES for r in map(json.loads, open(RES0 / f"{f}.jsonl")) if r["judged"] and r["lines"]]


def arm(P, topic, kind, mode, rep=0):
    """bare: (steps, early, status); plain: (lines, number of complete lines printed before the first refusal, status)."""
    out = P.d / "d152" / hashlib.sha256(json.dumps([kind, topic, mode, rep]).encode()).hexdigest()[:16]
    if not (out / "done").exists():
        shutil.rmtree(out, ignore_errors=True)
        (out / "wd").mkdir(parents=True)
        (out / "script.R").write_text(script(P, topic))
        name = f"tk-{os.getpid()}-{uuid.uuid4().hex[:10]}"
        env = {"HOME": "/tmp", "R_LIBS": "/tk/lib", "LANG": "en_US.UTF-8", "TZ": "UTC", "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "COLUMNS": "80", "NO_COLOR": "1", "R_DEFAULT_INTERNET_TIMEOUT": "5"}
        m = [(str(W / "lib"), "/tk/all", "ro"), (str(P.view(mode)), "/tk/lib", "ro"), (str(out), "/tk/out", "rw"), (str(BARE), "/tk/runner.R", "ro")]
        if mode == "guarded":
            m.append((str(W / "shadow"), "/tk/sh", "ro"))
        cmd = sandbox.container(m, name, env, cran.IMG, cwd="/tk/out/wd")
        i = cmd.index(f"{sandbox.SRC}:{sandbox.SRC}:ro")
        del cmd[i - 1:i + 1]
        if kind == "bare":
            tail = [*STRACE, "-o", "/tk/out/strace.txt", "Rscript", "--vanilla", "/tk/runner.R", "/tk/out/script.R", "/tk/out"]
        else:
            tail = [*STRACE_OUT, "-o", "/tk/out/strace.txt", "stdbuf", "-oL", "Rscript", "--vanilla", "/tk/out/script.R"]
        st, so = "ok", b""
        try:
            p = subprocess.run([*cmd, *tail], capture_output=True, timeout=cran.TIME * 4)
            so = p.stdout
            if p.returncode:
                st = "error " + p.stderr.decode(errors="replace")[-200:]
        except subprocess.TimeoutExpired:
            subprocess.run(["docker", "kill", name], capture_output=True)
            st = "timeout"
        tr = out / "strace.txt"
        if kind == "plain":
            with open(tr, errors="surrogateescape") as f:
                c = parse(f, "/tk/out/wd").certified
            (out / "out.json").write_text(json.dumps([so.decode(errors="replace").split("\n")[:-1] if so.endswith(b"\n") or not so else so.decode(errors="replace").split("\n"), so[:c].count(b"\n")]))
        else:
            with open(tr, errors="surrogateescape") as f:
                keep = [l for l in f if "/tk/mark/" in l or "EACCES" in l or "EPERM" in l or "unfinished" in l or "resumed" in l]
            with gzip.open(out / "events.gz", "wt", errors="surrogateescape") as f:
                f.writelines(keep)
        tr.unlink()
        shutil.rmtree(out / "wd", ignore_errors=True)
        (out / "done").write_text(st)
    st = (out / "done").read_text()
    if kind == "plain":
        return (*json.loads((out / "out.json").read_text()), st)
    steps = islands.read_steps((out / "steps.txt").read_text(errors="replace")) if (out / "steps.txt").exists() else []
    with gzip.open(out / "events.gz", "rt", errors="surrogateescape") as f:
        return steps, islands.locate(f, steps, "/tk/out/wd"), st


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--limit", type=int, default=0)
    a.add_argument("--jobs", type=int, default=18)
    a = a.parse_args()
    ix = cran.index()
    inst = {p.name for p in (W / "lib").iterdir() if (p / "DESCRIPTION").exists()}
    T = todo()
    if a.limit:
        T = T[:: max(1, len(T) // a.limit)]
    Ps = {r["package"]: cran.Pkg(ix, r["package"], inst) for _, r in T}
    jobs = [(r["package"], r["topic"], k, m, i) for _, r in T for k, m, n in (("bare", "complete", 3), ("plain", "complete", 3), ("bare", "guarded", 1), ("plain", "guarded", 1), ("steps", "complete", 8)) for i in range(n)]
    t0, n = time.time(), [0, 0]

    def go(j):
        p, t, k, m, i = j
        try:
            run(Ps[p], t, m, i) if k == "steps" else arm(Ps[p], t, k, m, i)
        except Exception:
            n[1] += 1
            print("EXC", j, traceback.format_exc()[-400:], flush=True)
        n[0] += 1
        if n[0] % 500 == 0:
            print(n[0], "of", len(jobs), round(time.time() - t0), "s", flush=True)
    with ThreadPoolExecutor(a.jobs) as ex:
        list(ex.map(go, jobs))
    print("done", len(jobs), "exceptions", n[1], round(time.time() - t0), "s")

"""Stable installations of the scripts of the study (D166).  -> results/stable/{cran,articles}.jsonl

usage: stable.py cran|articles [--jobs 18] [--limit N]      Resumable; needs the work directories of the study.
A script starts in the default installation.  The trace shows every name that is looked up in the library and does not exist: an open question.  Without one, the output is that of every larger installation.
Otherwise the package asked for first is installed with what it requires, and the script runs again, until no question about a package of the snapshot is open.  By Theorem "least stable installation" the
packages installed are in every stable installation that contains the start.  The output of the last round is compared with that of the complete installation, which this procedure never uses.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import sys
import threading
import traceback
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "cran")]
import study as cran  # noqa: E402

RES, L, ROUNDS = Path(os.environ.get("STABLE_RESULTS") or cran.ROOT / "results/stable"), threading.Lock(), 60  # a repetition needs another directory: finished scripts are skipped


def setting(corpus):
    ix = cran.index()
    if corpus == "articles":
        sys.path.insert(0, str(HERE.parent / "articles"))
        import study155 as T
        ix, inst, A = T.articles()
        P = {a["id"]: T.Art(ix, a, inst) for a in A}
        rows = [(r["article"], r["script"], r) for r in map(json.loads, open(cran.ROOT / "results/articles/rows.jsonl")) if r["used"]]
        return ix, inst, P, rows
    inst = {p.name for p in (cran.W / "lib").iterdir() if (p / "DESCRIPTION").exists()}
    rows = [(r["package"], r["topic"], r) for d in ("", "skip400", "skip800", "skip1200") for r in map(json.loads, open(cran.ROOT / "results/cran" / d / "rows.jsonl")) if r["used"]]
    return ix, inst, {n: cran.Pkg(ix, n, inst) for n in {n for n, *_ in rows}}, rows


def installation(P, S):
    """Environment that contains exactly the packages S (in the form of cran.Pkg)."""
    q = type(P).__new__(type(P))
    q.__dict__.update(P.__dict__)
    q.runs_in, q.watch = "stable", "/tk/lib"
    h = hashlib.sha256("\n".join(sorted(S)).encode()).hexdigest()[:12]

    def view(mode):
        v = q.d / "installations" / h
        if not v.exists():
            t = v.with_name(f"{h}.{uuid.uuid4().hex[:6]}")
            t.mkdir(parents=True)
            for p in sorted(S):
                os.symlink(f"/tk/all/{p}", t / p)
            try:
                t.rename(v)
            except OSError:
                shutil.rmtree(t)
        return v
    q.view = view
    return q, "s" + h


def one(ix, inst, P, script, row):
    S, added, rounds = set(P.hard), [], []
    while True:
        q, mode = installation(P, S)
        r = q.run(script, mode)
        opened = [n for n in r["asked"] if n not in S and n not in cran.BASE and n != "translations"]  # the language files of R itself
        inside = [n for n in opened if n in inst]
        rounds.append({"status": r["status"], "asked": opened[:20], "listed": r["listed"], "wall_s": r["wall_s"]})
        if not inside or len(rounds) == ROUNDS:
            break
        S |= (cran.closure(ix, [inside[0]]) - cran.BASE) & inst
        added.append(inside[0])
    first = q0 = None
    q0, m0 = installation(P, set(P.hard))
    first = q0.run(script, m0)

    def differs(x):
        d = cran.compare(P, script, x) if x["status"] == "ok" else None
        return None if d is None else len(d)
    full = P.all
    return {"unit": P.name, "script": script, "beyond": row["beyond"], "default": first["status"], "default_differs": differs(first), "open": rounds[0]["asked"], "open_in_snapshot": [n for n in rounds[0]["asked"] if n in inst], "listed": any(x["listed"] for x in rounds),
            "added": added, "size": [len(P.hard), len(S), len(P.all | P.hard)], "extra": sorted(S - P.hard)[:200], "outside_declared": sorted(S - full - P.hard)[:50], "rounds": rounds, "final": r["status"], "final_differs": differs(r), "unknown": [n for n in rounds[-1]["asked"] if n not in inst][:20]}


def main():
    a = argparse.ArgumentParser()
    a.add_argument("corpus", choices=["cran", "articles"])
    a.add_argument("--jobs", type=int, default=18)
    a.add_argument("--limit", type=int)
    a.add_argument("--only")
    a = a.parse_args()
    ix, inst, P, rows = setting(a.corpus)
    if a.only:
        rows = [r for r in rows if r[0] in a.only.split(",")]
    RES.mkdir(parents=True, exist_ok=True)
    out = RES / f"{a.corpus}{'_dev' if a.only else ''}.jsonl"
    done = {(r["unit"], r["script"]) for r in map(json.loads, open(out))} if out.exists() else set()
    todo = [r for r in rows if (r[0], r[1]) not in done][: a.limit]
    print("to do", len(todo), flush=True)
    n = [0]

    def f(x):
        try:
            r = one(ix, inst, P[x[0]], x[1], x[2])
            with L, open(out, "a") as h:
                h.write(json.dumps(r) + "\n")
        except Exception:
            print("EXC", x[:2], traceback.format_exc()[-600:], flush=True)
        with L:
            n[0] += 1
            if n[0] % 500 == 0:
                print(n[0], flush=True)
    with ThreadPoolExecutor(a.jobs) as ex:
        list(ex.map(f, todo))
    print("DONE", flush=True)


if __name__ == "__main__":
    main()

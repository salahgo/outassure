"""Default runs of the eligible scripts that the prevalence study did not select (D149, post hoc sensitivity analysis).  -> results/audit149/unscreened.jsonl
usage: unscreened.py [--jobs 18]   (resumable)"""
import argparse
import json
from concurrent.futures import ThreadPoolExecutor

from study import RES, W, L, Pkg, compare, index, text

a = argparse.ArgumentParser()
a.add_argument("--jobs", type=int, default=18)
a = a.parse_args()
OUT = RES.parent / "audit149"
OUT.mkdir(exist_ok=True)
f = OUT / "unscreened.jsonl"
done = {(r["package"], r["topic"]) for r in map(json.loads, open(f))} if f.exists() else set()
ix = index()
inst = {p.name for p in (W / "lib").iterdir() if (p / "DESCRIPTION").exists()}
todo = [(d or "A", r["package"], r["topic"]) for d in ("", "skip400", "skip800", "skip1200") for r in map(json.loads, open(RES / d / "rows.jsonl")) if r["used"] and "default" not in r and (r["package"], r["topic"]) not in done]
P = {n: Pkg(ix, n, inst) for n in {x[1] for x in todo}}
print(len(todo), "scripts", flush=True)


def one(x):
    d, n, t = x
    r = P[n].run(t, "default")
    row = {"sample": d, "package": n, "topic": t, "status": r["status"], "n_differ": None, "stderr": r["stderr"][-200:] if r["status"] != "ok" else None}
    if r["status"] == "ok":
        if text(r) == text(P[n].run(t, "complete")):
            row["n_differ"], row["differ"] = 0, []
        else:
            c = compare(P[n], t, r)
            row["n_differ"], row["differ"] = (None, None) if c is None else (len(c), c[:4])
    with L, open(f, "a") as g:
        g.write(json.dumps(row) + "\n")
    return row


with ThreadPoolExecutor(a.jobs) as ex:
    for i, r in enumerate(ex.map(one, todo)):
        if i % 1000 == 0:
            print(i, flush=True)
print("done", flush=True)

"""Adding all absent packages of a run at once, against adding only the first one.  (D173, M3)  -> results/stable/batch_{cran,articles}.jsonl

usage: batch.py cran|articles [--jobs 14]
Same scripts, same start and same library as stable.py; only scripts to which stable.py added packages and that do not list the library.  A round installs every name of the library that the run looked up and did not
find, with requirements.  Compared: packages added, runs, and the output at the end against that of the first-open policy.  Needs the work directories of the study.  Resumable."""
import argparse
import json
import threading
import traceback
from concurrent.futures import ThreadPoolExecutor

import stable as S
from stable_summary import scripts
from superset import lines

cran, L = S.cran, threading.Lock()


def one(ix, inst, P, v):
    add, runs, seen = set(P.hard), 0, []
    while True:
        q, m = S.installation(P, add)
        r = q.run(v["script"], m)
        runs += 1
        new = [n for n in r["asked"] if n not in add and n not in cran.BASE and n != "translations" and n in inst]
        if not new or runs == S.ROUNDS:
            break
        seen.append(new)
        add |= (cran.closure(ix, new) - cran.BASE) & inst
    first, mf = S.installation(P, set(P.hard) | set(v["extra"]))
    f = first.run(v["script"], mf)
    same = None
    if r["status"] == f["status"] == "ok":
        a, b = lines(r), lines(f)
        same = a == b
        if not same:  # a difference counts only at lines that are equal in four runs of each installation
            A, B = [a, *(lines(q.run(v["script"], m, i)) for i in range(1, 4))], [b, *(lines(first.run(v["script"], mf, i)) for i in range(1, 4))]
            if len({len(x) for x in A + B}) > 1:
                same = None if len({len(x) for x in A}) > 1 or len({len(x) for x in B}) > 1 else False
            else:
                same = not any(len({x[i] for x in A}) == 1 and len({x[i] for x in B}) == 1 and A[0][i] != B[0][i] for i in range(len(a)))
    return {"unit": v["unit"], "script": v["script"], "start": len(P.hard), "first": len(v["extra"]), "batch": len(add - set(P.hard)), "runs_first": len(v["rounds"]), "runs_batch": runs, "contains": set(v["extra"]) <= add, "only_batch": sorted(add - set(P.hard) - set(v["extra"]))[:40],
            "status": [f["status"], r["status"]], "listed": r["listed"], "same_output": same}


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("corpus")
    a.add_argument("--jobs", type=int, default=14)
    a = a.parse_args()
    ix, inst, P, _ = S.setting(a.corpus)
    V = [v for v in scripts(a.corpus) if v["added"] and not v["listed"]]
    out = S.RES / f"batch_{a.corpus}.jsonl"
    done = {(r["unit"], r["script"]) for r in map(json.loads, open(out))} if out.exists() else set()
    V = [v for v in V if (v["unit"], v["script"]) not in done]
    print("to do", len(V), flush=True)
    n = [0]

    def f(v):
        try:
            r = one(ix, inst, P[v["unit"]], v)
            with L, open(out, "a") as h:
                h.write(json.dumps(r) + "\n")
        except Exception:
            print("EXC", v["unit"], v["script"], traceback.format_exc()[-400:], flush=True)
        with L:
            n[0] += 1
            if n[0] % 200 == 0:
                print(n[0], flush=True)
    with ThreadPoolExecutor(a.jobs) as ex:
        list(ex.map(f, V))
    print("DONE", flush=True)

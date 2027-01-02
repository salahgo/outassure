"""Direct test of the certificate (protocol D166, A1): the output in the least stable installation against the output in that installation together with everything that the package suggests.  -> results/stable/superset_{cran,articles}.jsonl

usage: superset.py cran|articles [--jobs 18]"""
import argparse
import json
import sys
import threading
import traceback
from concurrent.futures import ThreadPoolExecutor

import stable as S  # noqa: E402  (experiments/census/stable.py)

cran, L = S.cran, threading.Lock()


def lines(r):
    return cran.text(r).split(b"\n")


def one(P, v):
    base = set(P.hard) | set(v["extra"])
    a, ma = S.installation(P, base)
    big = base | set(P.all)
    b, mb = S.installation(P, big)
    x, ys = a.run(v["script"], ma), [b.run(v["script"], mb, i) for i in range(3)]

    def differs(ys):
        if any(y["status"] != x["status"] for y in ys):
            return -1
        o, t = lines(x), [lines(y) for y in ys]
        if len({len(q) for q in t}) > 1:
            return None
        if len(o) != len(t[0]):
            return -2
        return sum(o[i] != t[0][i] for i in range(len(o)) if all(q[i] == t[0][i] for q in t))
    d = differs(ys)
    if d:
        ys += [b.run(v["script"], mb, i) for i in range(3, 8)]
        d = differs(ys)
        if d:  # does the stable installation itself vary?
            o = [lines(a.run(v["script"], ma, i)) for i in range(1, 6)]
            varies = any(q != lines(x) for q in o)
        else:
            varies = None
    else:
        varies = None
    asked = [n for n in ys[0]["asked"] if n not in big and n not in cran.BASE and n != "translations"]
    return {"unit": v["unit"], "script": v["script"], "stable": len(base), "union": len(big), "status": [x["status"], ys[0]["status"]], "differ": d, "varies_by_itself": varies, "asked_in_union": asked[:5]}


def main():
    a = argparse.ArgumentParser()
    a.add_argument("corpus")
    a.add_argument("--jobs", type=int, default=18)
    a = a.parse_args()
    _, _, P, _ = S.setting(a.corpus)
    todo = [v for v in map(json.loads, open(S.RES / f"{a.corpus}.jsonl")) if v["added"] and not v["listed"]]
    out = S.RES / f"superset_{a.corpus}.jsonl"
    done = {(r["unit"], r["script"]) for r in map(json.loads, open(out))} if out.exists() else set()
    todo = [v for v in todo if (v["unit"], v["script"]) not in done]
    print("to do", len(todo), flush=True)

    def f(v):
        try:
            r = one(P[v["unit"]], v)
            with L, open(out, "a") as h:
                h.write(json.dumps(r) + "\n")
        except Exception:
            print("EXC", v["unit"], v["script"], traceback.format_exc()[-500:], flush=True)
    with ThreadPoolExecutor(a.jobs) as ex:
        list(ex.map(f, todo))
    print("DONE", flush=True)


if __name__ == "__main__":
    sys.exit(main())

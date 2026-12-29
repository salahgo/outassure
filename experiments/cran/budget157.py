"""Second primary estimate of D142, estimates by number of examples, default against monitored class, agreement of two rules (D157, retrospective).  Uses the records only.  -> results/audit157/records.json"""
import json
import sys
from collections import Counter
from math import comb
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parent / "articles")]
import recovery  # noqa: E402

R = Path(__file__).resolve().parents[2] / "results"
read = lambda f: [json.loads(x) for x in open(R / f)]  # noqa: E731
kind = lambda x: "fails" if x["status"] != "ok" else "open" if x["n_differ"] is None else "altered" if x["n_differ"] else "same"  # noqa: E731


def boot(v, seed=157):
    v = np.array(v)
    b = np.concatenate([v[np.random.default_rng(seed + i).integers(0, len(v), (2000, len(v)))].mean(1) for i in range(5)])
    return [100 * float(v.mean()), 100 * float(np.quantile(b, .025)), 100 * float(np.quantile(b, .975))]


def summary():
    rows = [r for d in ("", "skip400/", "skip800/", "skip1200/") for r in read(f"cran/{d}rows.jsonl") if r["used"]]
    quiet = {(o["package"], o["topic"]) for d in ("", "skip400/", "skip800/", "skip1200/") for o in json.loads((R / f"cran/{d}notices.json").read_text()) if not o["notice"]}
    n, m, q = Counter(r["package"] for r in rows), Counter(), Counter()
    for r in rows:
        if r.get("default") and kind(r["default"]) == "altered":
            m[r["package"]] += 1
            q[r["package"]] += (r["package"], r["topic"]) in quiet
    P = sorted(n)
    hit = lambda c, k: boot([1 - comb(n[p] - c[p], min(k, n[p])) / comb(n[p], min(k, n[p])) for p in P])  # noqa: E731
    out = {"mean_share": {"altered": boot([m[p] / n[p] for p in P]), "no message": boot([q[p] / n[p] for p in P])}, "budget": {str(k): {"altered": hit(m, k), "no message": hit(q, k)} for k in (1, 3, 5, 10, 20)}}
    out["default_monitored"] = {f"{a}, {b}": c for (a, b), c in sorted(Counter((kind(r["default"]), kind(r["guarded"])) for r in rows if r["beyond"]).items())}
    st = recovery.load()[0]
    sets = {s: [r for r in st if r["sample"] == s] for s in "BCD"}
    import summary155
    ar = [r for r in summary155.read("articles/steps.jsonl") if r["judged"] and sum(r["reference"]) and r["refused_steps"]]
    fl = {(r["article"], r["script"]): r["certified"] for r in summary155.read("articles/flowr.jsonl")}
    sets["articles"] = [recovery.classify({"package": r["article"], "topic": r["script"], "refused": r["refused_steps"], "certified": r["certified"], "reference": r["reference"], "monitored": r["monitored"], "differs": r["differs"],
                                           "default": None, "rules": {"frozen": r["certified"], "strict": r["strict"], "flowr": fl[r["article"], r["script"]]}}) for r in ar]
    dflt = {(r["article"], r["script"]): summary155.outcome(r) for r in summary155.read("articles/rows.jsonl") if r["used"]}
    for r in sets["articles"]:
        r["default"] = dflt[r["package"], r["topic"]]
    out["harmed"] = {}  # D158: scripts by default run: all, with a gain in coverage, with a gain and without a detected false certificate
    for s, rr in sets.items():
        for r in rr:
            gain = any(r["certified"][i] == "1" and r["reference"][i] for i in range(r["first"], len(r["certified"])))
            v = out["harmed"].setdefault(s, {}).setdefault(r["default"], [0, 0, 0])
            for i, x in enumerate((True, gain, gain and not any(r["certified"][i - 1] == "1" for i in r["differs"]))):
                v[i] += x
    P0 = lambda f: {r["package"] for r in rows if r.get("default") and f(kind(r["default"]))}  # noqa: E731
    alt, err = P0(lambda x: x == "altered"), P0(lambda x: x == "fails")
    out["no error in any example"] = {"altered": [len(alt - err), len(alt)], "no message": [len({p for p, _ in quiet} - err), len({p for p, _ in quiet})]}
    out["combined"] = {}
    for s, rr in sets.items():
        out["combined"][s] = {}
        for k, f in (("both", lambda a, b: a == b == "1"), ("either", lambda a, b: "1" in (a, b))):
            z = [{**r, "certified": "".join("01"[f(a, b)] for a, b in zip(r["rules"]["frozen"], r["rules"]["flowr"]))} for r in rr]
            rec = sum(any(r["certified"][i] == "1" for i in r["open"]) for r in z if r["group"] != "equal")
            out["combined"][s][k] = {**recovery.coverage(z), "recovered": [rec, sum(bool(r["open"]) for r in z if r["group"] != "equal")]}
    return out


if __name__ == "__main__":
    s = summary()
    (R / "audit157").mkdir(exist_ok=True)
    (R / "audit157/records.json").write_text(json.dumps(s, indent=1))
    print(json.dumps(s, indent=0)[:5000])

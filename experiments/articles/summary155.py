"""Results of the study on replication scripts (D155) from its records.  -> results/articles/summary.json; macros.py imports `summary`

usage: summary155.py      Units are articles; a unit shows an event if one of its scripts does.  Uses the records only.
"""
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np
from scipy.stats import beta

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import recovery  # noqa: E402

R = Path(__file__).resolve().parents[2] / "results"
read = lambda f: [json.loads(x) for x in open(R / f)]  # noqa: E731


def exact(k, n):
    return [100 * k / n, 0. if k == 0 else 100 * float(beta.ppf(.025, k, n - k + 1)), 100. if k == n else 100 * float(beta.ppf(.975, k + 1, n - k))]


def outcome(r):
    d = r["default"]
    return "fails" if d["status"] != "ok" else "not comparable" if d["n_differ"] is None else "altered" if d["n_differ"] else "same"


def prevalence(rows):
    """Counts of scripts and articles; `requesting` scripts read content of a package that is not required."""
    u = [r for r in rows if r["used"]]
    n = {r["article"] for r in u}
    A = lambda f: {r["article"] for r in u if f(r)}  # noqa: E731
    ev = {"requesting": lambda r: r["beyond"] > 0, "fails": lambda r: outcome(r) == "fails", "altered": lambda r: outcome(r) == "altered", "no message": lambda r: outcome(r) == "altered" and not r["default"]["notice"],
          "not comparable": lambda r: outcome(r) == "not comparable"}
    out = {"articles": len(n), "scripts": len(u)}
    for k, f in ev.items():
        out[k] = {"articles": len(A(f)), "scripts": sum(map(f, u)), "ci": exact(len(A(f)), len(n))}
    q = [r for r in u if r["beyond"]]
    out["both"] = len(A(ev["fails"]) & A(ev["altered"]))
    out["alarm"] = {"requesting": dict(Counter(map(outcome, q))), "others": dict(Counter(outcome(r) for r in u if not r["beyond"])), "refusal in all requesting": all(r["guarded"]["n_flags"] > 0 for r in q)}
    g = [r["guarded"] for r in q if r["guarded"].get("certified_lines") is not None]
    out["prefix"] = {"runs": len(g), "nonempty": sum(x["certified_lines"] > 0 for x in g), "wrong": sum(bool(x["certified_wrong"]) for x in g)}
    return out


def test(rows, steps):
    """The fourth test: as tests 1 to 3, with articles instead of packages."""
    dflt = {(r["article"], r["script"]): outcome(r) for r in rows if r["used"]}
    fl = {(r["article"], r["script"]): r["certified"] for r in read("articles/flowr.jsonl")} if (R / "articles/flowr.jsonl").exists() else {}
    q = []
    for r in steps:
        if r["judged"] and sum(r["reference"]) and r["refused_steps"]:
            k = (r["article"], r["script"])
            x = {"package": k[0], "topic": k[1], "refused": r["refused_steps"], "certified": r["certified"], "reference": r["reference"], "monitored": r["monitored"], "differs": r["differs"], "default": {"not comparable": "same"}.get(dflt[k], dflt[k])}
            x["rules"] = {"frozen": r["certified"], "strict": r["strict"], "flowr": fl.get(k) or "0" * len(r["certified"])}
            recovery.classify(x)
            if r["early"]:
                x["first"] = 0
            q.append(x)
    out = {"with_request": len(steps), "judged": sum(r["judged"] for r in steps), "early": sum(r["early"] for r in steps), "scripts": len(q)}
    if not q:
        return out
    w = recovery.weights(q)
    out["coverage"] = recovery.coverage(q)
    out["unchanged"] = float(100 * np.mean([np.mean([sum(x for i, x in enumerate(r["reference"], 1) if i not in r["differs"]) / sum(r["reference"]) for r in q if r["package"] == p]) for p in sorted({r["package"] for r in q})]))
    per = {}
    for r in q:  # as D149: all lines of a falsely certified step count as false
        per.setdefault(r["package"], []).append(sum(n for i, n in enumerate(r["reference"], 1) if r["certified"][i - 1] == "1" and i not in r["differs"]) / sum(r["reference"]))
    both = [r for r in q if any(r["certified"][i - 1] == "1" for i in r["differs"]) and sum(n for n, c in zip(r["reference"], r["certified"]) if c == "1") > sum(r["reference"][:r["first"]])]
    out["false_with_gain"] = [len(both), len({r["package"] for r in both})]
    out["false_steps"] = sum(sum(r["certified"][i - 1] == "1" for i in r["differs"]) for r in q)
    out["correct"] = float(100 * np.mean([np.mean(v) for v in per.values()]))
    out["pooled"] = {k: 100 * sum(f(r) for r in q) / sum(sum(r["reference"]) for r in q) for k, f in (("baseline", lambda r: sum(r["reference"][:r["first"]])), ("coverage", lambda r: sum(n for n, c in zip(r["reference"], r["certified"]) if c == "1")))}
    for k in ("strict", "flowr"):
        out[k] = {**recovery.coverage([{**r, "certified": r["rules"][k]} for r in q])}
    per = {}
    for r in q:  # paired difference in coverage as in D153/D154
        per.setdefault(r["package"], []).append([sum(n for n, c in zip(r["reference"], r["rules"][k]) if c == "1") / sum(r["reference"]) for k in ("flowr", "frozen")])
    v = 100 * np.array([np.mean(x, 0) for x in per.values()])
    d = v[:, 0] - v[:, 1]
    b = d[np.random.default_rng(153).integers(0, len(d), (10000, len(d)))].mean(1)
    out["flowr_minus_frozen"] = [float(d.mean()), float(np.quantile(b, .025)), float(np.quantile(b, .975))]
    out["origin"] = {}
    for k in ("altered", "fails", "same"):
        s = [r for r in q if r["default"] == k]
        g = lambda r: sum(x for i, x in enumerate(r["reference"]) if i >= r["first"] and r["certified"][i] == "1")  # noqa: E731
        out["origin"][k] = {"scripts": len(s), "gain": sum(w[r["package"], r["topic"]] * g(r) for r in s), "gained": sum(g(r) > 0 for r in s), "false": sum(any(r["certified"][i - 1] == "1" for i in r["differs"]) for r in s)}
    out["recovery"] = recovery.recovery([r for r in q if r["group"] != "equal"], w)
    out["received"] = recovery.received(q, "frozen")
    out["conditional_steps"] = sum(r["certified"][r["first"]:].count("1") for r in q)
    return out


def sensitivity(rows, steps, old):
    """D156: the fourth test on parts of its population, and without the steps that call sessionInfo()."""
    u = [r for r in rows if r["used"]]
    short, named = ({r["article"] for r in u if r[k]} for k in ("missing_suggests", "missing_named"))
    calls = {(c["article"], c["script"], c["step"]) for c in json.loads((R / "articles/false.json").read_text())["calls"]}

    def without(r):
        out = {i for i in range(1, len(r["certified"]) + 1) if (r["article"], r["script"], i) in calls}
        z = lambda v: [0 if i in out else x for i, x in enumerate(v, 1)]  # noqa: E731
        return {**r, "reference": z(r["reference"]), "monitored": z(r["monitored"]), "differs": [i for i in r["differs"] if i not in out]}
    res = {}
    for k, gone in (("without D141", old), ("without incomplete", short), ("without incomplete or unnamed", short | named), ("without sessionInfo", set())):
        x = test(rows, [without(r) if k == "without sessionInfo" else r for r in steps if r["article"] not in gone])
        n = {r["article"] for r in u} - gone
        res[k] = {"articles": len(n), **x["coverage"], "recovered": [x["recovery"]["frozen"]["recovered_scripts"], x["recovery"]["with_opportunity"]], **{e: len({r["article"] for r in u if outcome(r) == e} & n) for e in ("fails", "altered")}}
    return res


def summary():
    sel, rows = read("articles/scripts.jsonl"), read("articles/rows.jsonl")
    old = {r["id"] for r in read("jss/enrol.jsonl") if r["enrolled"]}
    used = {r["article"] for r in rows if r["used"]}
    lost = Counter()
    for a in sel:
        if a["scripts"] and a["id"] not in used:
            q = [r for r in rows if r["article"] == a["id"]]
            lost["named package not available" if any(r["missing_named"] for r in q) else "time limit" if any(r["complete"] == "timeout" for r in q) else "error"] += 1
    ex = [[r for r in rows if r["article"] == a["id"]] for a in sel if a["scripts"] and a["id"] not in used]
    seen = {"time limit in some script": sum(any(r["complete"] == "timeout" for r in q) for q in ex), "of these also with a named package not available": sum(any(r["complete"] == "timeout" for r in q) and any(r["missing_named"] for r in q) for q in ex),
            "only time limits although a named package is not available": sum(all(r["complete"] == "timeout" for r in q) and any(r["missing_named"] for r in q) for q in ex), "eligible with a named package not available": len({r["article"] for r in rows if r["used"] and r["missing_named"]})}
    out = {"flow": {"frame": len(sel), "status": dict(Counter(a["status"] for a in sel)), "with_script": sum(bool(a["scripts"]) for a in sel), "scripts": sum(len(a["scripts"]) for a in sel), "not_chosen": sum(a["not_chosen"] for a in sel), "lost": dict(lost), "observed": seen},
           "all": prevalence(rows), "without D141": prevalence([r for r in rows if r["article"] not in old])}
    if (R / "articles/steps.jsonl").exists():
        st = read("articles/steps.jsonl")
        out["test"] = test(rows, st)
        out["test without D141"] = test(rows, [r for r in st if r["article"] not in old])
        out["sensitivity"] = sensitivity(rows, st, old)
    return out


if __name__ == "__main__":
    s = json.loads(json.dumps(summary()))
    (R / "articles/summary.json").write_text(json.dumps(s, indent=1))
    print(json.dumps(s, indent=1))

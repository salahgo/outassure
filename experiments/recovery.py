"""Partial recovery, lines a user receives, incomplete references (D154, retrospective).  Uses the per-script records only.
usage: recovery.py     prints the results and writes results/audit154/summary.json; macros.py imports `summary`

Steps count from 1 in the records and from 0 here.  An output step prints a line in the reference or in the monitored run.  It is changed if the two differ on stable lines, in the number of lines or in the error
status.  The opportunity of a script are the unchanged output steps with reference lines from the first refused step on; a rule recovers those of them that it certifies.
"""
import json
from collections import Counter
from pathlib import Path

import numpy as np

R = Path(__file__).resolve().parents[1] / "results"
read = lambda f: [json.loads(l) for l in open(R / f)]  # noqa: E731
key = lambda r: (r["package"], r["topic"])  # noqa: E731
RULES = ("frozen", "strict", "flowr")


def classify(r):
    """First refused step, group and opportunity of a script."""
    n = len(r["certified"])
    r["first"] = min(r["refused"]) - 1
    out = [i for i in range(n) if r["reference"][i] or r["monitored"][i]]
    ch = [i for i in out if i + 1 in r["differs"]]
    r["group"] = "equal" if not ch else "all changed" if len(ch) == len(out) else "mixed"
    r["open"] = [i for i in out if i not in ch and r["reference"][i] and i >= r["first"]]
    return r


def load():
    st = read("audit153/steps.jsonl")
    fl, sr = ({key(r): r["certified"] for r in read(f)} for f in ("audit153/flowr.jsonl", "audit154/strict.jsonl"))
    rows = {key(r): r for d in ("", "skip400/", "skip800/", "skip1200/") for r in read(f"cran/{d}rows.jsonl")}
    short = {r["package"] for r in rows.values() if r["used"] and r.get("missing_suggests")}
    for r in st:
        d, n = rows[key(r)]["default"], len(r["certified"])
        r["default"] = "fails" if d["status"] != "ok" else "altered" if d.get("n_differ") else "same"
        r["rules"] = {"frozen": r["certified"], "flowr": fl[key(r)], "strict": sr[key(r)]}
        classify(r)
        assert all(c[:r["first"]] == "1" * r["first"] and c[r["first"]] == "0" and len(c) == n for c in r["rules"].values()), key(r)
    return st, rows, short


def weights(q):
    """Points of the mean over packages that one reference line of a script is worth."""
    n = Counter(r["package"] for r in q)
    return {key(r): 100 / sum(r["reference"]) / n[r["package"]] / len(n) for r in q}


def recovery(q, w):
    """Opportunity and what each rule recovers of it in a set of scripts."""
    pts = lambda f: sum(w[key(r)] * sum(r["reference"][i] for i in f(r)) for r in q)  # noqa: E731
    o = {"scripts": len(q), "packages": len({r["package"] for r in q}), "with_opportunity": sum(bool(r["open"]) for r in q), "opportunity_steps": sum(len(r["open"]) for r in q), "opportunity_points": pts(lambda r: r["open"])}
    for k in RULES:
        got = lambda r, k=k: [i for i in r["open"] if r["rules"][k][i] == "1"]  # noqa: E731
        o[k] = {"recovered_scripts": sum(bool(got(r)) for r in q), "recovered_packages": len({r["package"] for r in q if got(r)}), "recovered_steps": sum(len(got(r)) for r in q), "recovered_points": pts(got),
                "false_scripts": sum(any(r["rules"][k][i - 1] == "1" for i in r["differs"]) for r in q)}
    return o


def received(q, k):
    """Lines that the monitored run prints: all, in certified steps, in steps with a false certificate."""
    cert = lambda r: [i for i, c in enumerate(r["rules"][k]) if c == "1"]  # noqa: E731
    bad = lambda r: [i for i in cert(r) if i + 1 in r["differs"]]  # noqa: E731
    lines = lambda r, s: sum(r["monitored"][i] for i in s)  # noqa: E731
    per = {}
    for r in q:
        if sum(r["monitored"]):
            per.setdefault(r["package"], []).append([lines(r, cert(r)) / sum(r["monitored"]), lines(r, bad(r)) / sum(r["monitored"])])
    m = np.array([np.mean(v, 0) for v in per.values()])
    c, f = sum(lines(r, cert(r)) for r in q), sum(lines(r, bad(r)) for r in q)
    return {"lines": sum(sum(r["monitored"]) for r in q), "certified": c, "false": f, "false_share": f / c if c else 0, "mean_certified": 100 * float(m[:, 0].mean()), "mean_false": 100 * float(m[:, 1].mean()), "scripts": sum(sum(r["monitored"]) > 0 for r in q)}


def coverage(q):
    """Baseline, coverage and gain of the frozen analysis with paired intervals over packages; scripts with a gain or a false certificate."""
    per, ext, bad = {}, [], []
    for r in q:
        n, c = sum(r["reference"]), r["certified"]
        b, a = sum(r["reference"][:r["first"]]), sum(l for l, x in zip(r["reference"], c) if x == "1")
        per.setdefault(r["package"], []).append([b / n, a / n])
        ext += [r] * (a > b)
        bad += [r] * any(c[i - 1] == "1" for i in r["differs"])
    v = 100 * np.array([np.mean(x, 0) for x in per.values()])
    d = v[np.random.default_rng(143).integers(0, len(v), (10000, len(v)))].mean(1)
    g = d[:, 1] - d[:, 0]
    return {"scripts": len(q), "packages": len(per), "baseline": float(v[:, 0].mean()), "coverage": float(v[:, 1].mean()), "gain": float((v[:, 1] - v[:, 0]).mean()), "gain_ci": [float(np.quantile(g, .025)), float(np.quantile(g, .975))],
            "gain_scripts": len(ext), "gain_packages": len({r["package"] for r in ext}), "false_scripts": len(bad), "false_packages": len({r["package"] for r in bad})}


def covered(q):
    """Scripts that end normally by default: altered ones among all, among those whose printed lines are all certified, and among those that print nothing."""
    s = [r for r in q if r["default"] != "fails"]
    cov = lambda r: any(r["monitored"]) and all(c == "1" for m, c in zip(r["monitored"], r["certified"]) if m)  # noqa: E731
    a = lambda x: sum(r["default"] == "altered" for r in x)  # noqa: E731
    c, z = [r for r in s if cov(r)], [r for r in s if not any(r["monitored"])]
    o = [r for r in s if not cov(r) and any(r["monitored"])]
    return {"scripts": len(s), "altered": a(s), "covered": len(c), "covered_altered": a(c), "covered_packages": len({r["package"] for r in c}), "silent": len(z), "silent_altered": a(z), "other": len(o), "other_altered": a(o)}


def cluster_interval(groups, seed=154):
    """Percentile interval for the share of altered scripts among covered ones; packages are drawn within each test."""
    rng, num, den = np.random.default_rng(seed), np.zeros(10000), np.zeros(10000)
    for q in groups:
        per = {}
        for r in q:
            if r["default"] != "fails":
                x = per.setdefault(r["package"], [0, 0])
                if any(r["monitored"]) and all(c == "1" for m, c in zip(r["monitored"], r["certified"]) if m):
                    x[1] += 1
                    x[0] += r["default"] == "altered"
        v = np.array(list(per.values()))
        s = v[rng.integers(0, len(v), (10000, len(v)))].sum(1)
        num, den = num + s[:, 0], den + s[:, 1]
    p = 100 * num[den > 0] / den[den > 0]
    return [float(np.quantile(p, .025)), float(np.quantile(p, .975))]


def summary():
    st, rows, short = load()
    T = {s: [r for r in st if r["sample"] == s] for s in "BCD"}
    out = {"recovery": {}, "received": {}, "without_incomplete": {}, "covered": {}, "conditional": {}, "flowr_overlap": {}}
    for s, q in T.items():
        w = weights(q)
        out["recovery"][s] = {g: recovery([r for r in q if g in (r["group"], "all")], w) for g in ("all", "equal", "mixed", "all changed")}
        out["recovery"][s]["mixed, normal exit"] = recovery([r for r in q if r["group"] == "mixed" and r["default"] != "fails"], w)
        out["recovery"][s]["not equal"] = recovery([r for r in q if r["group"] != "equal"], w)
        out["received"][s] = {k: received(q, k) for k in RULES}
        out["without_incomplete"][s] = {"dropped_packages": len({r["package"] for r in q} & short), "dropped_scripts": sum(r["package"] in short for r in q), "all": coverage(q), "complete": coverage([r for r in q if r["package"] not in short])}
        out["covered"][s] = covered(q)
        c = [(r, i) for r in q for i in range(r["first"], len(r["certified"])) if r["certified"][i] == "1"]
        out["conditional"][s] = {"steps": len(c), "with_output": sum(r["reference"][i] > 0 or r["monitored"][i] > 0 for r, i in c)}
        gp = {k: {r["package"] for r in q if any(r["rules"][k][i] == "1" and r["reference"][i] for i in range(r["first"], len(r["certified"])))} for k in RULES}
        out["flowr_overlap"][s] = {"frozen": len(gp["frozen"]), "flowr": len(gp["flowr"]), "both": len(gp["frozen"] & gp["flowr"])}
    out["covered"]["all"] = covered([r for q in T.values() for r in q])
    out["covered"]["ci"], out["covered"]["ci_D"] = cluster_interval(T.values()), cluster_interval([T["D"]])
    use = [r for r in rows.values() if r["used"]]
    P = lambda f, x: {r["package"] for r in x if f(r)}  # noqa: E731
    alt = lambda r: r.get("default", {}).get("status") == "ok" and bool(r["default"].get("n_differ"))  # noqa: E731
    quiet = {(o["package"], o["topic"]) for d in ("", "skip400/", "skip800/", "skip1200/") for o in json.loads((R / f"cran/{d}notices.json").read_text()) if not o["notice"]}
    out["incomplete"] = {"packages": len(short), "requesting": len(short & P(lambda r: r["beyond"] > 0, use)), "altered": len(short & P(alt, use)), "no_message": len(short & {p for p, _ in quiet})}
    n = {r["package"] for r in use}
    out["incomplete"]["complete_packages"], out["incomplete"]["complete_altered"], out["incomplete"]["complete_no_message"] = len(n - short), len(P(alt, use) - short), len({p for p, _ in quiet} - short)
    return out


if __name__ == "__main__":
    s = summary()
    (R / "audit154/summary.json").write_text(json.dumps(s, indent=1))
    f = lambda x: {k: (round(v, 1) if isinstance(v, float) else v) for k, v in x.items() if not isinstance(v, dict)}  # noqa: E731
    for t in "BCD":
        print("== test", "BCD".index(t) + 1)
        for g, v in s["recovery"][t].items():
            print(f"  {g:20}", f(v), *(f"| {k}: {f(v[k])}" for k in RULES))
        for k in RULES:
            print("  received", k, f(s["received"][t][k]))
        x = s["without_incomplete"][t]
        print("  incomplete references: packages", x["dropped_packages"], "scripts", x["dropped_scripts"], "\n     all     ", f(x["all"]), "\n     complete", f(x["complete"]))
        print("  covered", s["covered"][t], "| conditional", s["conditional"][t], "| packages with a gain", s["flowr_overlap"][t])
    print("covered, all tests", s["covered"]["all"], "interval", s["covered"]["ci"], "test 3", s["covered"]["ci_D"])
    print("incomplete", s["incomplete"])

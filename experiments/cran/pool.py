"""Pool the four CRAN samples (D142, D143) and the island tests -> results/cran/pooled.json"""
import collections
import json
import statistics as S
from pathlib import Path

import numpy as np
from scipy.stats import beta

R = Path(__file__).resolve().parents[2] / "results"
cp = lambda k, n: [float(beta.ppf(.025, k, n - k + 1)), float(beta.ppf(.975, k + 1, n - k))]  # noqa: E731
out, tot = {"samples": []}, collections.Counter()
for d in ("", "skip400", "skip800", "skip1200"):
    s = json.loads((R / "cran" / d / "summary.json").read_text())
    q = {o["package"] for o in json.loads((R / "cran" / d / "notices.json").read_text()) if not o["notice"]}
    r = {k: s[k] for k in ("sample", "packages", "examples", "packages_beyond", "reads_beyond", "failed_packages", "failed_examples", "silent_packages", "silent_examples", "silent_flagged", "guarded_n",
                           "guarded_exact", "n_unflagged_differ", "controls", "controls_differ", "flagged", "prefix_judged", "prefix_wrong")}
    r["no_notice"] = len(q)
    out["samples"].append(r)
    tot.update(r)
out["total"] = dict(tot)
out["incomplete_ci"], out["no_notice_ci"] = cp(tot["silent_packages"], tot["packages"]), cp(tot["no_notice"], tot["packages"])


def shares(f):
    j = [r for r in map(json.loads, open(R / "islands" / f)) if r["judged"] and r["lines"]]
    per = collections.defaultdict(list)
    for r in j:
        per[r["package"]].append([r[k] / r["lines"] for k in ("prefix_lines", "ok_lines", "same_lines")])
    m = np.array([np.mean(v, 0) for v in per.values()])
    b = m[np.random.default_rng(143).integers(0, len(m), (10000, len(m)))].mean(1)
    d = b[:, 1] - b[:, 0]
    x = [r for r in j if r["ok_lines"] > r["prefix_lines"]]  # scripts with output certified beyond the prefix (D145)
    return {"extended": len(x), "extended_packages": len({r["package"] for r in x}), "extended_wrong": sum(r["n_wrong"] > 0 for r in x), "extended_wrong_packages": len({r["package"] for r in x if r["n_wrong"]}),
            "scripts": len(j), "packages": len(per), "wrong": sum(r["n_wrong"] > 0 for r in j), "wrong_packages": len({r["package"] for r in j if r["n_wrong"]}),
            "prefix": float(m[:, 0].mean()), "islands": float(m[:, 1].mean()), "same": float(m[:, 2].mean()), "gain": [float((m[:, 1] - m[:, 0]).mean()), float(np.quantile(d, .025)), float(np.quantile(d, .975))],
            "ci": [float(np.quantile(b[:, 1], .025)), float(np.quantile(b[:, 1], .975))]}


out["islands"] = {k: shares(f) for k, f in (("dev", "dev_v3.jsonl"), ("one", "test_v1.jsonl"), ("two", "test2_v2.jsonl"), ("three", "test3.jsonl"))}
out["islands"]["used"] = {"scripts": sum(shares(f)["scripts"] for f in ("dev_v3.jsonl", "test_v3.jsonl", "test2_v3.jsonl")), "wrong": sum(shares(f)["wrong"] for f in ("dev_v3.jsonl", "test_v3.jsonl", "test2_v3.jsonl"))}
(R / "cran/pooled.json").write_text(json.dumps(out, indent=1))
print(json.dumps(out["total"]), out["incomplete_ci"], out["no_notice_ci"])
print(json.dumps(out["islands"], indent=0))

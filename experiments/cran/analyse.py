"""Analysis of the CRAN study -> results/cran/summary.json (protocol D142)."""
import collections
import json
import sys
import statistics as S
from pathlib import Path

import numpy as np
from scipy.stats import beta

RES = Path(__file__).resolve().parents[2] / "results/cran"
if len(sys.argv) > 1:
    RES = RES / sys.argv[1]
rows = [json.loads(l) for l in open(RES / "rows.jsonl")]
by = collections.defaultdict(list)
for r in rows:
    by[r["package"]].append(r)
use = {p: [r for r in v if r["used"]] for p, v in by.items()}
use = {p: v for p, v in use.items() if v}


def cp(k, n):
    return [float(beta.ppf(.025, k, n - k + 1)) if k else 0.0, float(beta.ppf(.975, k + 1, n - k)) if k < n else 1.0]


def boot(v):
    v = np.array(v, float)
    b = v[np.random.default_rng(142).integers(0, len(v), (10000, len(v)))].mean(1)
    return [float(v.mean()), float(np.quantile(b, .025)), float(np.quantile(b, .975))]


silent = lambda r: r.get("default", {}).get("status") == "ok" and bool(r["default"].get("n_differ"))  # noqa: E731
failed = lambda r: r.get("default", {}).get("status") not in (None, "ok")  # noqa: E731
ev = [r for v in use.values() for r in v if "default" in r]
g = [r for r in ev]
inexact = [(r["package"], r["topic"], r["beyond"], r["guarded"]["n_flags"], r["guarded"]["first"]) for r in g if (r["beyond"] > 0) != (r["guarded"]["n_flags"] > 0)]
unfl = [(r["package"], r["topic"], r["guarded"]["differ"]) for r in g if not r["guarded"]["n_flags"] and r["guarded"].get("n_differ")]
fl = [r for r in g if r["guarded"]["n_flags"]]
pre = [r for r in fl if r["guarded"].get("certified_lines") is not None]
ctrl = [r for r in g if r.get("control")]
sil = [r for v in use.values() for r in v if silent(r)]
P = {p: any(silent(r) for r in v) for p, v in use.items()}
s = {"sample": len(by), "status": collections.Counter(r["complete"] for r in rows), "packages": len(use), "examples": sum(map(len, use.values())),
     "reads_beyond": sum(r["beyond"] > 0 for v in use.values() for r in v), "packages_beyond": sum(any(r["beyond"] > 0 for r in v) for v in use.values()),
     "compared": len(ev), "controls": len(ctrl), "controls_differ": sum(bool(r["default"].get("n_differ")) or r["default"]["status"] != "ok" for r in ctrl),
     "silent_examples": len(sil), "silent_packages": sum(P.values()), "silent_packages_ci": cp(sum(P.values()), len(P)),
     "silent_share": boot([sum(map(silent, v)) / len(v) for v in use.values()]), "failed_examples": sum(failed(r) for r in ev), "failed_packages": sum(any(map(failed, v)) for v in use.values()),
     "failed_share": boot([sum(map(failed, v)) / len(v) for v in use.values()]),
     "unjudged": sum(r["default"]["status"] == "ok" and r["default"].get("n_differ") is None for r in ev),
     "guarded_exact": len(g) - len(inexact), "guarded_n": len(g), "inexact": inexact[:40], "guarded_unflagged_differ": unfl[:20], "n_unflagged_differ": len(unfl),
     "silent_flagged": sum(r["guarded"]["n_flags"] > 0 for r in sil), "flagged": len(fl), "prefix_judged": len(pre), "prefix_wrong": sum(r["guarded"]["certified_wrong"] > 0 for r in pre),
     "prefix_share": boot([S.mean(r["guarded"]["certified_lines"] / max(1, r["lines"]) for r in v) for v in collections.defaultdict(list, {p: [r for r in pre if r["package"] == p] for p in sorted({r["package"] for r in pre})}).values()]) if pre else None,
     "examples_list": [[r["package"], r["topic"], r["beyond_pkgs"][:4], r["default"]["n_differ"], r["default"]["differ"][:2], r["guarded"]["first"]] for r in sil]}
(RES / "summary.json").write_text(json.dumps(s, indent=1))
for k, v in s.items():
    if k != "examples_list":
        print(k, v)
for x in s["examples_list"][:40]:
    print("  ", x)

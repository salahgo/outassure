"""Analysis of the second corpus -> results/jss/summary.json (protocol D141)."""
import collections
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from outassure import workdir  # noqa: E402

RES = Path(__file__).resolve().parents[2] / "results/jss"
MODES = ("shadow", "bare", "dist", "guarded")


def outcome(r):
    if "status" not in r:
        return None
    if r["n_flags"]:
        return "flagged"
    if r["status"] != "ok":
        return "failed"
    return "unjudged" if r["n_differ"] is None else "silent" if r["n_differ"] else "served"


def boot(v, seed=141, n=10000):
    v = np.array(v, float)
    b = v[np.random.default_rng(seed).integers(0, len(v), (n, len(v)))].mean(1)
    return {"mean": float(v.mean()), "lo": float(np.quantile(b, .025)), "hi": float(np.quantile(b, .975)), "n": len(v)}


def main():
    en = [json.loads(l) for l in open(RES / "enrol.jsonl")]
    ids = [r["id"] for r in en if r["enrolled"]]
    data = {i: [json.loads(l) for l in open(RES / "rows" / f"{i}.jsonl")] for i in ids if (RES / "rows" / f"{i}.jsonl").exists()}
    s = {"frame": sum(1 for _ in open(RES / "frame.jsonl")), "screened": len(en), "enrolled": len(ids), "analysed": len(data),
         "excluded": collections.Counter(r["reason"][:1] for r in en if not r["enrolled"]), "reasons": [[r["id"], r["reason"][:160]] for r in en if not r["enrolled"]],
         "packages": {r["id"]: r["package"] for r in en if r["enrolled"]}, "versions": sum(len(r["versions"]) for r in en if r["enrolled"]),
         "scripts": sum(len(r["runnable"]) for r in en if r["enrolled"]), "runs": sum(1 for i in data for _ in open(RES / "runs" / f"{i}.jsonl"))}
    langs = collections.Counter()
    for r in en:
        if r["enrolled"]:
            so = list((workdir("jss") / "cases" / r["id"] / "lib").glob("*/libs/*.so")) if workdir("jss").exists() else []
            langs[bool(so)] += 1
    s["with_native"] = langs[True]
    ex, silent = {"agree": 0, "disagree": []}, []
    T = {}
    for st in ("reproduce", "continue", "extend", "all"):
        T[st] = {}
        for m in MODES:
            per, tot, masked, mc = {}, collections.Counter(), 0, set()
            for i, rs in data.items():
                pred = {(r["stage"], r["source"], r["version"], r["exp"]): r.get("n_predicted") for r in rs if r["mode"] == ("shadow" if m == "bare" else "guarded")}
                c = collections.Counter()
                for r in rs:
                    if r["mode"] != m or st not in ("all", r["stage"]) or outcome(r) is None:
                        continue
                    o = outcome(r)
                    c[o] += 1
                    if m in ("bare", "dist") and o in ("served", "silent", "unjudged") and pred.get((r["stage"], r["source"], r["version"], r["exp"])):
                        masked += 1
                        mc.add(i)
                    if st == "all":
                        if m in ("shadow", "guarded"):
                            if (r["n_flags"] > 0) == (r["n_predicted"] > 0):
                                ex["agree"] += 1
                            else:
                                ex["disagree"].append({k: r[k] for k in ("case", "stage", "source", "version", "exp", "mode", "status", "flags", "predicted")})
                        if o == "silent":
                            silent.append({k: r[k] for k in ("case", "package", "stage", "source", "version", "exp", "mode", "differ", "n_differ")})
                if c:
                    per[i] = {**{k: c[k] / sum(c.values()) for k in ("served", "flagged", "failed", "silent", "unjudged")}, "n": sum(c.values())}
                tot += c
            T[st][m] = {"n": sum(tot.values()), **{k: tot[k] for k in ("served", "flagged", "failed", "silent", "unjudged")}, "masked": masked, "masked_cases": len(mc),
                        "cases": len(per), "silent_cases": len({x["case"] for x in silent if x["mode"] == m}) if st == "all" else None,
                        "served_mean": boot([p["served"] + p["unjudged"] for p in per.values()]) if per else None, "per_case": per}
    s.update(table=T, exact=ex, silent=silent)
    (RES / "summary.json").write_text(json.dumps(s, indent=1))
    print({k: v for k, v in s.items() if k not in ("table", "exact", "silent", "reasons", "packages")})
    for st, v in T.items():
        for m, w in v.items():
            print(st, m, {k: x for k, x in w.items() if k not in ("per_case",)})
    print("exact", ex["agree"], len(ex["disagree"]), ex["disagree"][:3])
    print("silent", collections.Counter((x["package"], x["mode"]) for x in silent))
    for x in silent[:12]:
        print("  ", x["package"], x["stage"], x["source"][:30], x["exp"][:40], x["version"], x["mode"], x["n_differ"], x["differ"][:2])


main()

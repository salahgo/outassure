"""Analysis of the takeover experiments: results/summary.json and the macros of the manuscript.

usage: analyse.py [--skip-inherit]
"""
from __future__ import annotations

import collections
import json
import math
import statistics as S
import sys
from pathlib import Path

import numpy as np
from kit import CASES, DEV, RES, ROOT, Case, _rel, differing, sandbox

from outassure import inherit, plan


_RUNS: dict = {}


def runs(c):
    if c not in _RUNS:
        p = RES / "runs" / f"{c}.jsonl"
        _RUNS[c] = {r["key"]: r for r in map(json.loads, open(p))} if p.exists() else {}
    return _RUNS[c]


def unstable(c) -> dict[str, set]:
    """Outputs in which two complete runs with the same seed disagree at any version of the case (D140 A3)."""
    g, out = collections.defaultdict(list), collections.defaultdict(set)
    for r in runs(c).values():
        if r.get("mode") == "full" and r["status"] == "ok" and r["image"] == sandbox.IMAGE:
            g[r["sid"], r["task"]].append(r["outputs"])
    for (_, t), v in g.items():
        for o in v[1:]:
            out[t] |= differing(v[0], o)
    return out


def rows(stage):
    out = {}
    for c in CASES:
        p = RES / stage / f"{c}.jsonl"
        if p.exists():
            out[c] = [json.loads(l) for l in open(p)]
            un = unstable(c)
            for r in out[c]:
                if r.get("key") and r.get("status") == "ok" and "full_key" in r:
                    r["n_differ_two_runs"] = r["n_differ"]
                    f, q = runs(c)[r["full_key"]]["outputs"], runs(c)[r["key"]]["outputs"]
                    r["n_differ"] = len(differing(f, q) - un[r["task"]])
                    r["stable"] = len(set(f) - un[r["task"]])
                if stage == "transfer":
                    k = set(r["differ"])  # at most ten names are listed; all are when n_differ <= 10
                    r["n_differ"] = len(k - un[r["task"]]) if r["n_differ"] <= 10 else r["n_differ"]
                    k = set(r["archive_list"])
                    r["archive_differ"] = len(k - un[r["task"]]) if r["archive_differ"] <= 10 else r["archive_differ"]
    return out


def outcome(r):
    if r.get("status") is None:
        return None
    if r.get("flags"):
        return "flagged"
    if r["status"] != "ok":
        return "failed"
    return "silent" if r["n_differ"] else "served"


def boot(per_case: dict, seed=140, n=10000):
    """Mean over cases with a percentile bootstrap over cases."""
    v = np.array([x for x in per_case.values() if x is not None], float)
    if len(v) == 0:
        return None
    rng = np.random.default_rng(seed)
    b = v[rng.integers(0, len(v), (n, len(v)))].mean(1)
    return {"mean": float(v.mean()), "lo": float(np.quantile(b, .025)), "hi": float(np.quantile(b, .975)), "n": len(v)}


def table(data, stages, modes=("shadow", "bare", "dist", "guarded")):
    res = {}
    for m in modes:
        tot, per = collections.Counter(), {}
        masked = masked_cases = 0
        for c, rs in data.items():
            pred = {(r["stage"], r["handover"], r["version"], r["task"], tuple(r["package_tasks"])): r["predicted"]
                    for r in rs if r["mode"] == "shadow"}
            cnt, mk = collections.Counter(), 0
            for r in rs:
                if r["mode"] != m or r["stage"] not in stages or outcome(r) is None:
                    continue
                o = outcome(r)
                cnt[o] += 1
                k = (r["stage"], r["handover"], r["version"], r["task"], tuple(r["package_tasks"]))
                if m == "bare" and o in ("served", "silent") and pred.get(k):
                    mk += 1
            if cnt:
                per[c] = {k: cnt[k] / sum(cnt.values()) for k in ("served", "flagged", "failed", "silent")}
                per[c]["masked"] = mk / sum(cnt.values())
                per[c]["n"] = sum(cnt.values())
            tot += cnt
            masked += mk
            masked_cases += mk > 0
        keys = {(c, r["key"]) for c, rs in data.items() for r in rs if r["mode"] == m and r["stage"] in stages and outcome(r)}
        res[m] = {"distinct": len(keys), "n": sum(tot.values()), **{k: tot[k] for k in ("served", "flagged", "failed", "silent")},
                  "masked": masked, "masked_cases": masked_cases, "cases": len(per), "per_case": per,
                  "served_mean": boot({c: p["served"] for c, p in per.items()})}
    return res


def exactness(*data):
    ok, bad = 0, []
    for d in data:
        for c, rs in d.items():
            for r in rs:
                if r["mode"] in ("shadow", "guarded") and outcome(r) and r["predicted"] is not None:
                    if bool(r["flags"]) == bool(r["predicted"]):
                        ok += 1
                    else:
                        bad.append({k: r[k] for k in ("case", "stage", "handover", "version", "task", "flags", "predicted")})
    return {"agree": ok, "disagree": len(bad), "list": bad[:50]}


def predicted_all(data):
    """Service rate over all pairs, executed or not, from the exact prediction."""
    per, n = {}, 0
    for c, rs in data.items():
        v = [not r["predicted"] for r in rs if r["mode"] == "shadow" and r["predicted"] is not None]
        if v:
            per[c] = sum(v) / len(v)
            n += len(v)
    return {"n": n, "mean": boot(per), "per_case": per}


def inheritance():
    """TK4: inherit from manifests, check against complete runs."""
    from run import Exp
    out = {}
    for c in CASES:
        p = RES / "continue" / f"{c}.jsonl"
        if not p.exists():
            continue
        cont = [r for r in map(json.loads, open(p)) if r["mode"] == "shadow"]
        if not cont:
            continue
        x = Exp(c, 1)
        man, tr = {}, {}

        def manifest(sid):
            if sid not in man:
                man[sid] = {f: ({"dir": True} if e[0] == "d" else {"link": e[1]} if e[0] == "l" else
                                {"sha256": x.C.file_digest(sid, f, e)}) for f, e in x.ent(sid).items()}
            return man[sid]

        def trace(sid, t):
            if (sid, t) not in tr:
                q = x.trace(x.execute(sid, t))
                tr[sid, t] = {k: _rel(getattr(q, k), sandbox.STATE) | ({""} if sandbox.STATE in getattr(q, k) else set())
                              for k in ("reads", "stats", "dirs", "absent")}
            return tr[sid, t]
        n = collections.Counter()
        saved = total = 0.0
        wrong = []
        byk = collections.defaultdict(list)
        for r in cont:
            byk[r["handover"], r["version"]].append(r)
        U = unstable(c)
        for (h, k), rs in byk.items():
            specs = x.C.state(h).spec
            rec = {t for v in x.vers if v["id"] == h for t in x.tasks_at(v)}
            chg = {}

            def hot(t):
                if t not in chg:
                    chg[t] = bool(inherit.changed_reads(trace(h, t), manifest(h), manifest(k))) or \
                        any(hot(p) for p in specs.task(t).needs)
                return chg[t]
            for r in rs:
                t = r["task"]
                fk = x.execute(k, t)
                total += fk["wall_s"]
                n["tasks"] += 1
                if t not in rec:
                    n["new"] += 1
                    o = "new"
                elif hot(t):
                    fh = x.execute(h, t)
                    un = U[t]
                    n["changed"] += 1
                    n["changed_equal"] += not (differing(fh["outputs"], fk["outputs"]) - un)
                    o = "changed"
                else:
                    fh = x.execute(h, t)
                    un = U[t]
                    d = differing(fh["outputs"], fk["outputs"]) - un
                    n["inherited"] += 1
                    n["inherited_unstable_only"] += not (set(fk["outputs"]) - un)
                    if d:
                        wrong.append([c, h, k, t, sorted(d)[:5]])
                    saved += fk["wall_s"]
                    o = "inherited"
                if o != "inherited":
                    n["rerun_flagged" if r["predicted"] else "rerun_unflagged"] += 1
        out[c] = {**n, "saved_s": saved, "total_s": total, "wrong": wrong}
        print("inherit", c, dict(n), len(wrong), flush=True)
    return out


def sizes_and_plans():
    """Package sizes at the reference version and TK6 on the corpus."""
    from run import Exp
    out = {}
    for c in CASES:
        if not (RES / "extend" / f"{c}.jsonl").exists():
            continue
        x = Exp(c, 1)
        C, ts = x.C, x.ref_tasks()
        ent, spec = x.ent("ref"), C.state("ref").spec
        size, reads, needs, outsz = {}, {}, {}, {}
        for f, e in ent.items():
            if e[0] == "f":
                size["s", f] = e[1]
        for f, e in C.env_entries.items():
            if e[0] == "f":
                size["e", f] = e[1]
        from outassure import package
        for a, r in C.data_mounts("ref").items():
            for f, e in package.scan(r).items():
                if e[0] == "f":
                    size[a, f] = e[1]
        for t in ts:
            a = x.apply(x.package("ref", [t]) if not spec.task(t).needs else x.package("ref", [t]), "ref", "ref", "shadow")
            q = x.trace(x.execute("ref", t))
            rd = {("s", f) for f in _rel(q.reads | q.stats, sandbox.STATE)}
            rd |= {("e", f) for f in x.with_bytecode(_rel(q.reads | q.stats, C.env_root))}
            for m in C.data_mounts("ref"):
                rd |= {(m, f) for f in _rel(q.reads | q.stats, m)}
            del a
            reads[t] = {f for f in rd if f in size}
            needs[t] = [p for p in spec.task(t).needs if p in ts]
            rec = x.execute("ref", t)
            art = C.work / "runs" / rec["key"] / "artifacts"
            outsz[t] = len(json.dumps(rec["raw"])) + sum(p.stat().st_size for p in art.rglob("*") if p.is_file())
        shipped = set().union(*reads.values())
        tb, full = sum(size[f] for f in shipped), sum(size.values())
        used = set().union(*(_rel(x.trace(x.execute("ref", t)).reads, C.env_root) for t in ts))
        dk = x.dists(used)
        pin = sum(v for k, v in size.items() if k[0] != "e" or k[1] in dk)
        man = len(json.dumps([[k[1], v] for k, v in size.items()])) + 64 * len(size)
        ed = sorted({f for t in ts for f in reads[t] if f[0] == "s" and f[1].startswith("upstream")
                     and f in {("s", g) for g in _rel(x.trace(x.execute("ref", t)).reads, sandbox.STATE)}})
        ratio = [plan.optimal(needs, reads, size, outsz, [u], ts).cost / tb for u in ed]
        out[c] = {"tasks": len(ts), "files_full": len(size), "files_shipped": len(shipped), "bytes_full": full,
                  "bytes_shipped": tb, "bytes_pinned": pin, "manifest_bytes": man, "editable": len(ed),
                  "plan_ratio_mean": S.mean(ratio) if ratio else None, "plan_ratio_min": min(ratio) if ratio else None,
                  "state_files": sum(k[0] == "s" for k in size), "state_shipped": sum(k[0] == "s" for k in shipped)}
        print("size", c, {k: v for k, v in out[c].items()}, flush=True)
    return out


def main():
    E, K = rows("extend"), rows("continue")
    held = lambda d: {c: v for c, v in d.items() if c not in DEV}  # noqa: E731
    two = collections.Counter((c, r["mode"]) for d in (E, K) for c, rs in d.items() for r in rs
                              if r.get("n_differ_two_runs") and not r["flags"])
    s = {"two_run_rule": {f"{c}/{m}": n for (c, m), n in two.items()},
         "nondeterministic": {c: {t: len(v) for t, v in unstable(c).items() if v} for c in CASES if unstable(c)},
         "extend": {k: table(E, [k]) for k in ("reproduce", "leave-one-out", "one-to-one")},
         "continue": table(K, ["continue"]), "continue_held": table(held(K), ["continue"]),
         "all_held": table({c: E.get(c, []) + K.get(c, []) for c in CASES if c not in DEV},
                           ["reproduce", "leave-one-out", "one-to-one", "continue"]),
         "all": table({c: E.get(c, []) + K.get(c, []) for c in CASES}, ["reproduce", "leave-one-out", "one-to-one", "continue"]),
         "exactness": exactness(E, K), "predicted_continue": predicted_all(K),
         "transfer": rows("transfer"), "complete": rows("complete")}
    g = RES / "generated/test.jsonl"
    if g.exists():
        R = [json.loads(l) for l in open(g)]
        s["generated"] = {"n": len(R), "oracle_agrees": sum(r["full"] == r["expected"] and r["base"] == r["expected_base"] for r in R),
                          "exact": sum(bool(r["shadow_flags"]) == bool(r["reads_dropped"]) for r in R),
                          **{f"{m}_{k}": f(m) for m in ("shadow", "bare") for k, f in {
                              "wrong": lambda m: sum(r[m] != r["expected"] and not r[m + "_flags"] for r in R),
                              "silent": lambda m: sum(r[m] != r["expected"] and not r[m + "_flags"] and r[m + "_status"] == "ok" for r in R),
                              "flagged": lambda m: sum(bool(r[m + "_flags"]) for r in R),
                              "flagged_equal": lambda m: sum(bool(r[m + "_flags"]) and r[m] == r["expected"] for r in R)}.items()}}
    old = json.loads((RES / "summary.json").read_text()) if (RES / "summary.json").exists() else {}
    if "--skip-inherit" in sys.argv:
        for k in ("inherit", "sizes", "versions", "archive_order", "absent"):
            s[k] = old.get(k)
    else:
        from kit import versions
        import gzip
        from kit import HDD
        ab = []
        for c in CASES:
            for r in runs(c).values():
                if r["mode"] == "full" and r["sid"] == "ref" and r["rep"] == 0 and r["status"] == "ok" and s["extend"]["reproduce"]["shadow"]["per_case"].get(c):
                    ab.append(len(json.load(gzip.open(HDD / c / "runs" / r["key"] / "trace.json.gz"))["absent"]))
        s["absent"] = [min(ab), max(ab)]
        s["versions"] = {c: sum(1 for v in versions(c) if v["ok"]) for c in CASES}
        cf = next(r for r in runs("casco").values() if r["task"] == "avg10" and r["sid"] == "ref" and r["mode"] == "full")
        ca = json.loads((ROOT / "results/store/casco@ref/avg10/r0.json").read_text())["outputs"]
        s["archive_order"] = [abs(cf["outputs"][k] - v) for k, v in ca.items() if isinstance(v, float) and v != cf["outputs"][k]]
        s["inherit"], s["sizes"] = inheritance(), sizes_and_plans()
    (RES / "summary.json").write_text(json.dumps(s, indent=1, default=str))
    for k in ("continue", "all_held", "all"):
        for m, v in s[k].items():
            print(k, m, {a: b for a, b in v.items() if a != "per_case"})
    for k, v in s["extend"].items():
        for m, w in v.items():
            print(k, m, {a: b for a, b in w.items() if a != "per_case"})
    print("exact", {k: v for k, v in s["exactness"].items() if k != "list"}, s["exactness"]["list"][:3])
    print("two-run rule", s["two_run_rule"], "nondeterministic", s["nondeterministic"])
    print("generated", s.get("generated"))


if __name__ == "__main__":
    main()

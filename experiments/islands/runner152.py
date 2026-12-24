"""Evaluation of D152 from the recorded runs: runner check, accounting of certified lines, conservative coverage, overlap in sample D, rules on the same scripts.
-> results/audit152/{summary.json,rows.jsonl}          (runner_check.py makes the runs)"""
import collections
import itertools
import json
from concurrent.futures import ProcessPoolExecutor

import numpy as np

import audit149 as a
import runner_check as rc
from island_study import *  # noqa: F401,F403

OUT = RES0.parent / "audit152"
RULES = ("event prefix", "completed steps", "base", "strict", "frozen", "union")


def stab(R, i):
    """Stable positions of step i over runs R; None if the number of lines varies."""
    o = [r[i].out for r in R]
    return None if len({len(x) for x in o}) > 1 else {j for j in range(len(o[0])) if all(x[j] == o[0][j] for x in o)}


def differ(u, v, st):
    """Differences between step u and step v on the positions st."""
    d = []
    if bool(u.error) != bool(v.error):
        d.append("error")
    if len(u.out) != len(v.out):
        d.append("length")
    elif any(u.out[j] != v.out[j] for j in st):
        d.append("lines")
    return d


def raw_steps(d):
    """Step records split at newlines only, so that text after a carriage return is kept (D152 A3)."""
    return islands.read_steps((d / "steps.txt").read_bytes().decode(errors="replace")) if (d / "steps.txt").exists() else []


def cached(P, t, mode, rep):
    return P.d / "islands" / hashlib.sha256(json.dumps(["islands4" if mode == "guarded" else "islands3", t, mode, rep]).encode()).hexdigest()[:16]


def pair(R, B, g, bg):
    """Differences between inspected executions R, g and uninspected executions B, bg."""
    N = len(g)
    if not all(len(q) == N for q in [*R, *B, bg]):
        return {"eligible": False, "agrees": False}
    si, sb = [stab(R, i) for i in range(N)], [stab(B, i) for i in range(N)]
    if any(x is None for x in si + sb):
        return {"eligible": False, "agrees": False}
    d = []
    for i in range(N):
        both = si[i] & sb[i]
        m = len(g[i].out)
        d += [["reference", i + 1, k] for k in differ(R[0][i], B[0][i], both)] + [["monitored", i + 1, k] for k in differ(g[i], bg[i], both if m == len(R[0][i].out) else set(range(m)))]
        d += [["refusal", i + 1, ""]] if g[i].refused != bg[i].refused else []
    return {"eligible": True, "agrees": not d, "differences": d}


def rc_full(P, t):
    """Monitored execution of the step runner made with the uninspected ones (dropped152.py)."""
    d = P.d / "d152" / ("full-" + hashlib.sha256(t.encode()).hexdigest()[:12])
    st = islands.read_steps((d / "steps.txt").read_text(errors="replace"))
    with gzip.open(d / "events.gz", "rt", errors="surrogateescape") as f:
        islands.locate(f, st, "/tk/out/wd")
    return st


def one(x):
    s, r = x
    P, t = cran.Pkg(a.ix, r["package"], a.inst), r["topic"]
    g, early, _ = run(P, t, "guarded")
    absent = P.all - P.hard
    if s in "BC":
        mod = a.frozen_test1 if s == "B" else a.frozen_test2
        g2, e2 = a.events(P, t, mod)
        ok = mod.certify(g2, absent, a.M, a.G, a.X, e2)
    else:
        ok = islands.certify(g, absent, a.M, a.G, a.X, early, P.all)
    R = [run(P, t, "complete", i)[0] for i in range(REPS + MORE)]
    N = len(g)
    n = [len(q.out) for q in R[0]]
    row = {"sample": s, "package": r["package"], "topic": t, "lines": sum(n), "steps": N, "reference_error": any(q.error for q in R[0]), "same_number_of_steps": all(len(q) == N for q in R)}

    # --- runner check
    B, (bg, _, _) = [rc.arm(P, t, "bare", "complete", i)[0] for i in range(3)], rc.arm(P, t, "bare", "guarded")
    pl, pg = [rc.arm(P, t, "plain", "complete", i) for i in range(3)], rc.arm(P, t, "plain", "guarded")
    c = {"steps_ok": all(len(q) == N for q in [*R[:3], *B, bg])}
    if c["steps_ok"]:
        si, sb = [stab(R[:3], i) for i in range(N)], [stab(B, i) for i in range(N)]
        c["eligible"] = all(x is not None for x in si + sb)
        c["fully_stable"] = c["eligible"] and all(len(x) == len(q.out) for S_, run_ in ((si, R[0]), (sb, B[0])) for x, q in zip(S_, run_))
        both = [(p or set()) & (q or set()) for p, q in zip(si, sb)]
        c["reference"] = [[i + 1, d, R[0][i].out[:3], B[0][i].out[:3]] for i in range(N) if si[i] is not None and sb[i] is not None and (d := differ(R[0][i], B[0][i], both[i]))]
        # a single monitored run per arm: lines that the reference repetitions print stably, all lines if the reference has another number of lines
        def pos(i):
            m = len(g[i].out)
            return set(range(m)) if m != len(R[0][i].out) else both[i]
        c["monitored"] = [[i + 1, d, g[i].out[:3], bg[i].out[:3]] for i in range(N) if si[i] is not None and sb[i] is not None and (d := differ(g[i], bg[i], pos(i)))]
        c["refusals"] = [i + 1 for i in range(N) if g[i].refused != bg[i].refused]
        c["agrees"] = c["eligible"] and not (c["reference"] or c["monitored"] or c["refusals"])
        c["false_against_bare"] = [[i + 1, g[i].out[:3], B[0][i].out[:3]] for i in range(N) if ok[i] and sb[i] is not None and differ(B[0][i], g[i], sb[i])]
        c["same_day"] = pair(R[3:], B, rc_full(P, t), bg)
        Q = [raw_steps(cached(P, t, "complete", i)) for i in range(REPS + MORE)]
        q1 = raw_steps(cached(P, t, "guarded", 0))
        w8 = [i for i in range(N) if ok[i] and (z := stab(Q, i)) is not None and differ(Q[0][i], q1[i], z)]
        c["false_raw"], c["length_varies_raw"] = [i + 1 for i in w8], sum(ok[i] and stab(Q, i) is None for i in range(N))
        c["false_utf"] = [i + 1 for i in range(N) if ok[i] and (z := stab(R, i)) is not None and differ(R[0][i], g[i], z)]
        cat = [l for q in Q[0] for l in q.out]
        A = [[l for q in run_ for l in q.out] for run_ in Q[:3]]
        c["plain_status"] = [p[2][:5] for p in pl]
        c["plain_eligible"] = len({len(x) for x in A}) == 1 and len({len(p[0]) for p in pl}) == 1
        if c["plain_eligible"]:
            q = pl[0][0]
            if len(q) == len(cat):
                bad = [j for j in range(len(q)) if len({x[j] for x in A}) == 1 and len({p[0][j] for p in pl}) == 1 and q[j] != cat[j]]
                c["plain"] = "equal" if not bad else "lines"
                c["plain_example"] = [[cat[j][:90], q[j][:90]] for j in bad[:3]]
            else:
                c["plain"] = "line breaks" if "".join(q) == "".join(cat) else "stops at an error" if pl[0][2] != "ok" and row["reference_error"] else "number"
                k = next((j for j, (u, v) in enumerate(zip(q, cat)) if u != v), min(len(q), len(cat)))
                c["plain_example"] = [[u[:90] for u in cat[k:k + 3]], [u[:90] for u in q[k:k + 3]]]
    row["check"] = c

    # --- accounting and conservative coverage
    def judge(ok, k):
        """per certified step: full (all lines compared and equal), wrong, issued, matching and not assessable lines, with k reference executions"""
        o = []
        for i in range(N):
            if not ok[i]:
                continue
            st = stab(R[:k], i)
            w = st is not None and bool(differ(R[0][i], g[i], st))
            o.append({"i": i, "n": n[i], "wrong": w, "st": st is None, "open": 0 if w else n[i] if st is None else n[i] - len(st), "full": st is not None and len(st) == n[i] and not w, "extra": n[i] == 0 and len(g[i].out) > 0, "m": len(g[i].out)})
        return o

    def acc(ok):
        q3 = judge(ok, 3)
        q8 = judge(ok, 8)
        rec = q8 if any(z["wrong"] for z in q3) else q3  # recorded protocol: five more executions only after a difference
        f = lambda q: {"issued": sum(z["n"] for z in q), "wrong_lines": sum(z["n"] for z in q if z["wrong"]), "open_lines": sum(z["open"] for z in q), "full_lines": sum(z["n"] for z in q if z["full"]), "wrong_steps": sum(z["wrong"] for z in q),  # noqa: E731
                       "steps_out": sum(z["n"] > 0 for z in q), "steps_length_varies": sum(z["st"] for z in q), "steps_partial": sum(z["open"] > 0 and not z["st"] for z in q), "steps_full": sum(z["n"] > 0 and z["full"] for z in q),
                       "steps_reference_silent": sum(z["extra"] for z in q)}
        return {"recorded": f(rec), "three": f(q3), "eight": f(q8)}
    pre = ok.index(False) if False in ok else N
    done = [i < pre for i in range(N)]
    fin = islands.certify(g, absent, a.M, a.G, a.X, early, P.all)
    pf = fin.index(False) if False in fin else N
    V = {"completed steps": [i < pf for i in range(N)], "frozen": ok, "base": a.base_only(g, early), "strict": islands.certify(g, absent, a.M, a.G, a.X, early, P.all, frozenset(), True)}
    assert done == V["completed steps"], (s, P.name, t)
    row["rules"] = {k: acc(v) for k, v in V.items()}
    # event prefix of the ordinary run: complete lines printed before the first refusal, placed on the steps of the monitored step run
    k = pg[1]
    cat = [l for q in g for l in q.out]
    row["event"] = {"lines": k, "aligned": pg[0][:k] == cat[:k]}
    left, ev, un, wrong_ev = k, 0, 0, 0
    st8 = [stab(R, i) for i in range(N)]
    for i in range(N):
        m = min(left, len(g[i].out))
        left -= m
        whole = m == len(g[i].out)
        got = n[i] if whole and left >= 0 and (m or done[i]) else min(m, n[i])
        ev += got
        un += n[i] if ok[i] else got
        wrong_ev += sum(1 for j in range(m) if st8[i] is not None and (j >= n[i] or (j in st8[i] and g[i].out[j] != R[0][i].out[j])))
    row["event"].update(issued=ev, union=un, wrong_lines=wrong_ev)
    # --- one reference execution, no filter
    raw = lambda u, v: {i for i in range(N) if ok[i] and (u[i].out != v[i].out or bool(u[i].error) != bool(v[i].error))}  # noqa: E731
    row["raw"] = {"certificate": [[i + 1, g[i].out[:4], R[0][i].out[:4]] for i in sorted(raw(g, R[0]))], "references": [i + 1 for i in sorted(raw(R[1], R[0]))]}
    return row


def main():
    T = rc.todo()
    with ProcessPoolExecutor(20) as ex:
        rows = list(ex.map(one, T, chunksize=4))
    OUT.mkdir(exist_ok=True)
    (OUT / "rows.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))

    def ci(sel, fn, seed=143):
        per = collections.defaultdict(list)
        for r in sel:
            per[r["package"]].append(fn(r) / r["lines"])
        v = np.array([np.mean(x) for x in per.values()])
        if not len(v):
            return None
        b = v[np.random.default_rng(seed).integers(0, len(v), (10000, len(v)))].mean(1)
        return [float(v.mean()), float(np.quantile(b, .025)), float(np.quantile(b, .975))]
    res = {}
    for s in ("A", "B", "C", "D", "all"):
        sel = [r for r in rows if s in (r["sample"], "all")]
        L = lambda rule, how, k: (lambda r: r["rules"][rule][how][k])  # noqa: E731
        c = [r for r in sel if r["check"]["steps_ok"]]
        ag = [r for r in c if r["check"]["agrees"]]
        z = {"scripts": len(sel), "packages": len({r["package"] for r in sel})}
        z["runner"] = {"same_steps": len(c), "eligible": sum(r["check"]["eligible"] for r in c), "fully_stable": sum(r["check"]["fully_stable"] for r in c), "agree": len(ag), "agree_packages": len({r["package"] for r in ag}),
                       "differ": {k: sum(bool(r["check"][k]) for r in c) for k in ("reference", "monitored", "refusals")},
                       "same_day": {"eligible": sum(r["check"]["same_day"]["eligible"] for r in c), "agree": sum(r["check"]["same_day"]["agrees"] for r in c)},
                       "false_raw_records": sum(bool(r["check"]["false_raw"]) for r in c), "raw_records_other_verdict": sum(r["check"]["false_raw"] != r["check"]["false_utf"] for r in c), "length_varies_raw": sum(r["check"]["length_varies_raw"] for r in c),
                       "false_against_bare": sum(bool(r["check"]["false_against_bare"]) for r in c), "plain_eligible": sum(r["check"]["plain_eligible"] for r in c), "plain": collections.Counter(r["check"].get("plain") for r in c if r["check"]["plain_eligible"]),
                       "agreeing": {"completed": ci(ag, L("completed steps", "recorded", "issued")), "issued": ci(ag, L("frozen", "recorded", "issued")), "false_scripts": sum(r["rules"]["frozen"]["recorded"]["wrong_steps"] > 0 for r in ag)}}
        z["accounting"] = {h: {k: sum(r["rules"]["frozen"][h][k] for r in sel) for k in sel[0]["rules"]["frozen"][h]} | {"false_scripts": sum(r["rules"]["frozen"][h]["wrong_steps"] > 0 for r in sel)} for h in ("recorded", "three", "eight")}
        z["conservative"] = {h: {"completed": ci(sel, L("completed steps", h, "full_lines")), "certified": ci(sel, L("frozen", h, "full_lines")), "gain": ci(sel, lambda r: r["rules"]["frozen"][h]["full_lines"] - r["rules"]["completed steps"][h]["full_lines"]),
                                 "false_scripts": sum(r["rules"]["frozen"][h]["wrong_steps"] > 0 for r in sel)} for h in ("recorded", "three", "eight")}
        z["open_share"] = ci(sel, L("frozen", "recorded", "open_lines"))
        tab = {}
        for u in RULES:
            iss = (lambda r: r["event"]["issued"]) if u == "event prefix" else (lambda r: r["event"]["union"]) if u == "union" else L(u, "recorded", "issued")
            q = [r["rules"].get({"union": "frozen", "event prefix": "completed steps"}.get(u, u))["recorded"] for r in sel]
            gain = [r for r in sel if iss(r) > r["rules"]["completed steps"]["recorded"]["issued"]]
            bad = {(r["package"], r["topic"]) for r, y in zip(sel, q) if y["wrong_steps"]} if u != "event prefix" else {(r["package"], r["topic"]) for r in sel if r["event"]["wrong_lines"]}
            gp = {r["package"] for r in gain}
            tab[u] = {"mean": ci(sel, iss), "pooled": sum(map(iss, sel)) / sum(r["lines"] for r in sel), "gain_scripts": len(gain), "gain_packages": len(gp), "false_steps": sum(y["wrong_steps"] for y in q), "false_scripts": len(bad), "false_packages": len({p for p, _ in bad}),
                      "open_steps": sum(y["steps_length_varies"] + y["steps_partial"] for y in q)}
        z["rules"] = tab
        z["event_prefix"] = {"aligned": sum(r["event"]["aligned"] for r in sel), "nonempty": sum(r["event"]["lines"] > 0 for r in sel), "wrong_lines": sum(r["event"]["wrong_lines"] for r in sel)}
        C, F = {(r["package"], r["topic"]) for r in sel if r["raw"]["certificate"]}, {(r["package"], r["topic"]) for r in sel if r["raw"]["references"]}
        z["raw"] = {"certificate": len(C), "references": len(F), "both": len(C & F)}
        res[s] = z
    (OUT / "summary.json").write_text(json.dumps(res, indent=1))
    print(json.dumps({k: res[k]["runner"] for k in res}, indent=1))


if __name__ == "__main__":
    main()

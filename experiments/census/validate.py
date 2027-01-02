"""Validation of the census by protocol D165.  usage: validate.py planted | confirm | absent | repeat      -> results/census/validation_*.json"""
import collections
import gzip
import json
import sys

import analyse as a

TRUTH = dict(same="same", **{"class": "cosmetic"}, attribute="cosmetic", style="cosmetic", tiny="negligible", number="value", logical="value", word="value", component="missing", null="missing", na="missing", shorter="missing", extra="extra")
SAYS = {"silent": "silent", "names": "names", "vague": "vague"}


def planted():
    if not (a.RES / "planted.jsonl.gz").exists():
        a.collect("planted")
    C, M, rows, skipped = collections.Counter(), collections.Counter(), [], collections.Counter()
    kinds = collections.defaultdict(collections.Counter)
    for p in a.packages("planted"):
        plan = {x["topic"]: x for x in p.get("planted", [])}
        for r in p["ablations"]:
            if r["optional"] != "praise" or r["topic"] not in plan:
                continue
            f = f"{p['package']}::{plan[r['topic']]['fn']}"
            if f not in {q["entry"] for q in r["asked"]}:
                skipped["called inside another function"] += 1
                continue
            if r.get("lost") or r["factual_error"] is not None:
                skipped["lost or failing by itself"] += 1
                continue
            k = [x for x in a.listy(r.get("planted")) if x][:4]
            if r["hidden_error"] is not None:
                skipped["error after the planted change"] += 1
                rows.append((k, "error"))
                continue
            if f not in r["levels"] or "class" not in r["levels"][f] or not k:
                skipped["value not captured"] += 1
                continue
            t = max((TRUTH[x] for x in k), key=a.ORDER.index)
            c = r["levels"][f]["class"]
            C[t, c] += 1
            for x in set(k) if len(set(k)) == 1 else ():
                kinds[x][c] += 1
            M[plan[r["topic"]]["says"], a.message(r)] += 1
            rows.append((p["package"], r["topic"], r["i"], k, c, r["levels"][f].get("detail"), r["levels"][f].get("control")))
    con = lambda x: x in a.CONTENT  # noqa: E731
    tp = sum(n for (t, c), n in C.items() if con(t) and con(c))
    pos = sum(n for (t, c), n in C.items() if con(t))
    fp = sum(n for (t, c), n in C.items() if not con(t) and con(c))
    neg = sum(n for (t, c), n in C.items() if not con(t))
    s = {"expressions": sum(C.values()), "packages": len({r[0] for r in rows if len(r) > 2}), "skipped": skipped, "matrix": [[t, c, n] for (t, c), n in sorted(C.items(), key=lambda x: (a.ORDER.index(x[0][0]), a.ORDER.index(x[0][1])))],
         "content_detected": [tp, pos, *a.interval(tp, pos)], "false_content": [fp, neg, *a.interval(fp, neg)], "class_agreement": [sum(n for (t, c), n in C.items() if t == c), sum(C.values())], "by_kind": {k: dict(v) for k, v in kinds.items()},
         "message": [[x, y, n] for (x, y), n in M.items()], "silent_called_announced": [sum(n for (x, y), n in M.items() if x == "silent" and y != "silent"), sum(n for (x, y), n in M.items() if x == "silent")],
         "announced_called_silent": [sum(n for (x, y), n in M.items() if x != "silent" and y == "silent"), sum(n for (x, y), n in M.items() if x != "silent")],
         "wrong": [r for r in rows if len(r) > 2 and con(max((TRUTH[x] for x in r[3]), key=a.ORDER.index)) != con(r[4])]}
    return s


def key(u):
    return u["package"], u["function"], u["optional"]


def store_confirm():
    import census as C
    names = set((C.W / "confirm.txt").read_text().split(","))
    with gzip.open(a.RES / "confirm.jsonl.gz", "wt") as g:
        for p in C.order():
            if p in names and C.finished(C.W / "out/confirm" / f"{p}.jsonl"):
                rec = {"package": p, "status": "ok", "examples": collections.Counter(), "ablations": [], "lost": []}
                for r in map(json.loads, open(C.W / "out/confirm" / f"{p}.jsonl", errors="replace")):
                    if r["kind"] == "ablation":
                        rec["ablations"].append({k: v for k, v in r.items() if k not in ("kind", "package")})
                    elif r["kind"] == "example":
                        rec["examples"][r["status"] if r["status"] in ("ok", "error", "time limit") else "broken"] += 1
                g.write(json.dumps(rec) + "\n")


def confirm():
    """Do the silent differences persist against six controls?"""
    if not (a.RES / "confirm.jsonl.gz").exists():
        store_confirm()
    s = {}
    for rule, am in (("protocol", False), ("amended", True)):
        old, new = a.units("main", amended=am), {key(u): u for u in a.units("confirm", amended=am)}
        for fp in (True, False):
            t = [u for u in old if u["result"] == "silent content" and u["first_party"] == fp]
            c = collections.Counter()
            gone = []
            for u in t:
                n = new.get(key(u))
                x = "not run" if n is None else "persists" if n["result"] == "silent content" else n["result"]
                c[u["purpose"], x] += 1
                if x != "persists":
                    gone.append([*key(u), u["purpose"], x, u["detail"][:80]])
            res = [new[key(u)] for u in t if key(u) in new and new[key(u)]["result"] == "silent content" and new[key(u)]["purpose"] == "result"]
            s[f"{rule}, {'first party' if fp else 'inherited'}"] = {"silent units": len(t), "outcome": [[*k, v] for k, v in sorted(c.items())], "result units that persist": len(res), "packages": len({u["package"] for u in res}), "gone": gone}
    return s


def absent():
    """Second pipeline: verdict of all.equal() in a library without the package, per unit."""
    d = a.RES / "raw"
    V = collections.defaultdict(lambda: collections.defaultdict(dict))
    for line in open(d / "judged.tsv", errors="replace", newline="\n"):
        k, i, level, v, note = (line.rstrip("\n").split("\t") + [""] * 5)[:5]
        V[k][i][level] = (v, note)
    U = collections.defaultdict(list)
    for x in map(json.loads, open(d / "cells.jsonl")):  # in the order of the file
        U[x["package"], x["functions"][0], x["optional"], x["group"]].append((x, V.get(x["cell"], {})))

    def verdict(v, fn):
        """one expression"""
        if "run" in v:
            return {"error": "error"}.get(v["run"][0], "undecided: " + v["run"][0])
        w = [v[k][0] for k in (fn, "value") if k in v]
        if fn not in v and "content" not in w and v.get("output", ("same",))[0] != "content":
            return "undecided: value not captured"  # D165 A5
        q = "content" if "content" in w else "undecided: unstable" if "unstable" in w and "same" not in w else "dress" if "dress" in w else "same"
        if q in ("same", "dress") and v.get("output", ("same",))[0] == "content":
            q = "printed only"
        return q + (" (announced)" if q == "content" and v.get("cond", ("none", ""))[0] == "new" else "")
    order = ["content", "content (announced)", "error", "printed only", "dress", "same"]
    rows, tab = [], collections.Counter()
    for (p, fn, o, g), cells in sorted(U.items()):
        w = [verdict(v, fn) for _, s in cells for v in s.values()] or ["undecided: no result"]
        best = min(w, key=lambda q: order.index(q) if q in order else 99)
        rows.append({"package": p, "function": fn, "optional": o, "group": g, "verdict": best, "all": dict(collections.Counter(w)), "note": next((n[1][:200] for _, s in cells for v in s.values() for n in v.values() if n[1]), "")})
        tab[g, best] += 1
    return {"groups": [[*k, n] for k, n in sorted(tab.items())], "units": rows}


def repeat():
    """Agreement of two runs of the census on the first 1,000 packages."""
    if not (a.RES / "repeat.jsonl.gz").exists():
        a.collect("repeat")
    names = {p["package"] for p in a.packages("repeat")}
    one, two = ({key(u): u for u in a.units(arm) if u["package"] in names} for arm in ("main", "repeat"))
    c = collections.Counter((one[k]["result"] if k in one else "no unit", two[k]["result"] if k in two else "no unit") for k in one.keys() | two.keys())
    same = sum(n for (x, y), n in c.items() if x == y)
    return {"packages": len(names), "units": sum(c.values()), "same outcome": same, "share": a.interval(same, sum(c.values())), "different": [[*k, n] for k, n in sorted(c.items()) if k[0] != k[1]]}


def static():
    """Guards that a syntactic scan finds in the code of all packages, against what the census reached."""
    G, P = [], {}
    dev = set((a.RES / "raw/order.txt").read_text().split()[-400:])
    for x in gzip.open(a.RES / "raw/static.tsv.gz", "rt", errors="replace"):
        v = x.rstrip("\n").split("\t")
        if v[0] == "P":
            if v[1] not in dev:
                P[v[1]] = int(v[3])
        elif v[0] == "G" and v[1] not in dev:
            G.append(v[1:])
    call = [g for g in G if g[2] != "hook"]
    quiet = [g for g in call if g[4] == "silent" and g[6] not in ("error", "message")]
    pub = [g for g in quiet if g[2] in ("exported", "s3")]
    n = lambda v: len({g[0] for g in v})  # noqa: E731
    tested = {(q["asker"], q["guard"]) for p in a.packages("main") for t in p["ablations"] if not t.get("lost") and t["factual_error"] is None for q in t["asked"] if q["o"] == t["optional"] and q["asker"] == p["package"]}  # every observed pair (D168)
    fun = {(g[0], g[1]) for g in quiet}
    return {"packages scanned": len(P), "with suggestions": sum(v > 0 for v in P.values()), "guards in functions": len(call), "packages with a guard": n(call), "branch without the package": collections.Counter(g[4] for g in call), "silent guards": len(quiet), "functions with a silent guard": len(fun),
            "packages with a silent guard": n(quiet), "share of packages": a.interval(n(quiet), len(P)), "silent guards in exported functions or methods": len(pub), "packages with one": n(pub), "functions with a silent guard that the census reached": len(fun & tested)}


if __name__ == "__main__":
    s = globals()[sys.argv[1]]()
    (a.RES / f"validation_{sys.argv[1]}.json").write_text(json.dumps(s, indent=1, default=float))
    w = s.pop("wrong", [])
    print(json.dumps(s, default=float)[:3500])
    for x in w[:40]:
        print(x)

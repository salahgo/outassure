"""Cross-tabulations from the records that the review of 2 January 2027 asked for (D173).  Retrospective; no outcome of the study is changed.  -> results/census/review.json"""
import collections
import gzip
import json
import re

import analyse as a
from final import strict
from stable_summary import R as STABLE
from stable_summary import scripts

R = a.RES
load = lambda f: json.loads((R / f).read_text())  # noqa: E731
key = lambda u: (u["package"], u["function"], u["optional"])  # noqa: E731
pk = lambda S: len({u["package"] for u in S})  # noqa: E731
F, U = load("final.json"), load("units_main.json")
T = [u for u in U if u["result"] not in ("not tested", "not reached")]
DEC = load("raw/declared.json")
out = {}

# stages of the result candidates by origin, in units and packages
C = [x for x in F if x["purpose"] == "result"]
stage = {"candidates": C}
stage["persist"] = [x for x in C if x["persists"]]
stage["decidable"] = [x for x in stage["persist"] if x["final"] != "undecided"]
stage["replay differs"] = [x for x in stage["decidable"] if x["final"] != "refuted"]
stage["no earlier message"] = [x for x in stage["replay differs"] if x["final"] == "confirmed"]
stage["strict"] = [x for x in stage["no earlier message"] if strict(x)]
out["stages"] = {s: {"all": [len(v), pk(v)], "own": [len([x for x in v if x["first_party"]]), pk([x for x in v if x["first_party"]])], "inherited": [len([x for x in v if not x["first_party"]]), pk([x for x in v if not x["first_party"]])]} for s, v in stage.items()}
lost = [x for x in stage["no earlier message"] if not strict(x)]
out["why not strict"] = {("own" if fp else "inherited"): dict(collections.Counter("time" if x["content"] == "clock" else "place is not the returned value" if not x["own_value"] else "replay saw only the expression" for x in lost if x["first_party"] == fp)) for fp in (True, False)}
st = stage["strict"]
both = {x["package"] for x in st if x["first_party"]} & {x["package"] for x in st if not x["first_party"]}
out["strict packages in both groups"] = sorted(both)
# all silent content, not only results
out["silent content"] = {o: dict(collections.Counter("not persistent" if not x["persists"] and x["final"] == "refuted" else x["final"] for x in F if x["first_party"] == (o == "own"))) for o in ("own", "inherited")}

# keys
mixed = 0
for p in a.packages("main"):
    o = collections.defaultdict(set)
    for r in p["ablations"]:
        for q in r["asked"]:
            o[q["entry"], r["optional"]].add(q["asker"] == p["package"])
    mixed += sum(len(v) == 2 for v in o.values())
named = lambda u: not u["function"].endswith("::?")  # noqa: E731
out["units"] = {"tested": len(T), "without a name": sum(not named(u) for u in T), "asked by both origins": mixed, "broad packages, all": [pk([x for x in stage["no earlier message"] if x["first_party"] == fp]) for fp in (True, False)],
                "broad packages, named functions only": [pk([x for x in stage["no earlier message"] if x["first_party"] == fp and named(x)]) for fp in (True, False)], "strict units without a name": sum(not named(x) for x in st)}

# exposure and caps
pages = {p["package"]: len({r["topic"] for r in p["ablations"]}) for p in a.packages("main")}
ex = {p["package"]: sum(p["examples"].values()) for p in a.packages("main")}
per = collections.Counter()
first = {}
for p in a.packages("main"):
    seen = collections.Counter()
    for r in p["ablations"]:
        for q in {(q["entry"], q["asker"], q["guard"]) for q in r["asked"] if q["o"] == r["optional"]}:
            seen[(*q, r["optional"])] += 1
        for e in {q["entry"] for q in r["asked"]}:
            c = a.call(r, e)
            if c["outcome"] not in ("lost", "factual error", "not reached"):
                first.setdefault((p["package"], e, r["optional"]), (r["topic"], r["i"]))
    per.update(seen.values())
out["caps"] = {"packages with 20 help pages run": sum(v >= 20 for v in ex.values()), "packages run": sum(v > 0 for v in ex.values()), "combinations tested": sum(per.values()), "combinations with five tested expressions": sum(n for k, n in per.items() if k >= 5)}
# only the first tested expression of a unit
A = {}
for p in a.packages("main"):
    for r in p["ablations"]:
        for e in {q["entry"] for q in r["asked"]}:
            k = (p["package"], e, r["optional"])
            if first.get(k) == (r["topic"], r["i"]):
                A[k] = a.call(r, e)
fs = {key(u): u for u in T}
S1 = [fs[k] for k, c in A.items() if c["outcome"] == "content" and c["message"] == "silent" and c["purpose"] == "result"]
conf = {key(x) for x in stage["no earlier message"]}
out["first expression only"] = {("own" if fp else "inherited"): {"silent result candidates": [len([u for u in S1 if u["first_party"] == fp]), pk([u for u in S1 if u["first_party"] == fp])], "of these in confirmed units": [len([u for u in S1 if u["first_party"] == fp and key(u) in conf]), pk([u for u in S1 if u["first_party"] == fp and key(u) in conf])]} for fp in (True, False)}

# concentration and declaration among strict inherited units
I = [x for x in st if not x["first_party"]]
pair = collections.defaultdict(list)
for x in I:
    pair[x["asker"], x["optional"]].append(x)
out["inherited pairs"] = [[*k, len(v), pk(v), sum(not x["declared"] for x in v)] for k, v in sorted(pair.items(), key=lambda z: (-pk(z[1]), z[0]))]
big = ("sp", "sf")
out["declaration"] = {"sp-sf": [len(pair[big]), sum(not x["declared"] for x in pair[big])], "other": [len(I) - len(pair[big]), sum(not x["declared"] for x in I if (x["asker"], x["optional"]) != big)],
                      "coordinates": [sum(x["content"] == "coordinates" for x in I), sum(x["content"] == "coordinates" and not x["declared"] for x in I)], "not coordinates": [sum(x["content"] != "coordinates" for x in I), sum(x["content"] != "coordinates" and not x["declared"] for x in I)]}
crs = [x for x in st if x["content"] == "coordinates"]
kind = lambda x: "lost" if x["class"] == "missing" else "written differently"  # noqa: E731
out["coordinates"] = {"units": dict(collections.Counter(kind(x) for x in crs)), "packages": {k: pk([x for x in crs if kind(x) == k]) for k in ("lost", "written differently")}, "packages with either": pk(crs)}
out["direct edge"] = dict(collections.Counter("declared by the package under test" if x["declared"] else "not declared" for x in I))

# samples of the second program
V = load("validation_absent.json")["units"]
rec = {key(u): u for u in U}
for g in ("same", "announced content"):
    s = [v for v in V if v["group"] == g]
    out[f"replay of '{g}'"] = {"drawn from": sum(u["result"] == g for u in U), "drawn": len(s), "verdicts": dict(collections.Counter(re.sub(r"undecided: .*", "undecided", v["verdict"]) for v in s)), "undecided": dict(collections.Counter(v["verdict"] for v in s if v["verdict"].startswith("undecided"))), "now": dict(collections.Counter(rec[key(v)]["result"] if key(v) in rec else "no unit" for v in s))}
out["negatives with a difference"] = [{k: v[k] for k in ("package", "function", "optional", "verdict")} for v in V if v["group"] == "same" and v["verdict"].startswith("content")]

# repetition: what happened to the silent units
one, two = ({key(u): u for u in a.units(arm)} for arm in ("main", "repeat"))
names = {p["package"] for p in a.packages("repeat")}
K = {k for k in one.keys() | two.keys() if k[0] in names}
sil = lambda D, k: k in D and D[k]["result"] == "silent content"  # noqa: E731
out["repetition"] = {"silent in both": sum(sil(one, k) and sil(two, k) for k in K), "silent in the first only": [(*k, one[k]["purpose"], two[k]["result"] if k in two else "no unit") for k in sorted(K) if sil(one, k) and not sil(two, k)], "silent in the second only": [k for k in sorted(K) if sil(two, k) and not sil(one, k)]}

# versions of the outcome on common units
old = {n: {key(x): x for x in load(f"{n}/final.json")} for n in ("preA5", "preA6", "preD168") if (R / n).exists()}  # a repetition has no former versions
new = {key(x): x for x in F}
ok = lambda x: x is not None and x["purpose"] == "result" and x["final"] == "confirmed"  # noqa: E731
out["versions"] = {}
for n, D in old.items():
    keys = D.keys() | new.keys()
    out["versions"][n] = {"confirmed then": sum(ok(D.get(k)) for k in keys), "confirmed now": sum(ok(new.get(k)) for k in keys), "both": sum(ok(D.get(k)) and ok(new.get(k)) for k in keys), "lost": [list(k) for k in sorted(keys) if ok(D.get(k)) and not ok(new.get(k))], "gained": [list(k) for k in sorted(keys) if ok(new.get(k)) and not ok(D.get(k))]}

# scripts
NAMES = re.compile(r"^[A-Za-z][A-Za-z0-9.]*[A-Za-z0-9]$")
out["scripts"] = {}
for c in ("cran", "articles"):
    V, D = scripts(c), {(d["unit"], d["script"]): d for d in map(json.loads, open(STABLE / f"default_{c}.jsonl"))}
    flag = lambda v: ("lookup" if v["open"] else "no lookup") + (", listed" if v["rounds"][0]["listed"] else "")  # noqa: E731  listed in the default run, not in a later round (D175)
    res = lambda v: "failed" if v["default"] != "ok" else "not comparable" if v["default_differs"] is None else "changed" if v["default_differs"] else "same"  # noqa: E731
    o = {"scripts": len(V), "partition": {}, "lookups": {}}
    for f in ("no lookup", "lookup", "no lookup, listed", "lookup, listed"):
        s = [v for v in V if flag(v) == f]
        o["partition"][f] = {"scripts": len(s), **{r: sum(res(v) == r for v in s) for r in ("same", "changed", "failed", "not comparable")}, "added": sum(bool(v["added"]) for v in s), "verdicts of the command": dict(collections.Counter(D[v["unit"], v["script"]]["verdict"] for v in s))}
    L = [v for v in V if v["open"]]
    o["lookups"] = {"inside only": sum(set(v["open"]) == set(v["open_in_snapshot"]) for v in L), "outside only": sum(not v["open_in_snapshot"] for v in L), "both": sum(bool(v["open_in_snapshot"]) and set(v["open"]) != set(v["open_in_snapshot"]) for v in L)}
    o["listed in the first round"] = sum(v["rounds"][0]["listed"] for v in V)
    o["an outside name came first"] = sum(bool(v["added"]) and not v["listed"] and v["open"][0] not in v["open_in_snapshot"] for v in V)
    out["scripts"][c] = o
(R / "review.json").write_text(json.dumps(out, indent=1))
print(json.dumps(out, indent=1))

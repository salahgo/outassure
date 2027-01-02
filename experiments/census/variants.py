"""The main count under other rules (D173).  -> results/census/variants.json

Every row gives units and packages, own and inherited, and packages altogether.  The replay is that of the study in every row; only the rules change."""
import collections
import gzip
import json

import analyse as a
from match import changed

key = lambda u: (u["package"], u["function"], u["optional"])  # noqa: E731
U = {key(u): u for u in json.loads((a.RES / "match.json").read_text())["units"]}
F = {key(x): x for x in json.loads((a.RES / "final.json").read_text())}
sil = lambda V: {key(u) for u in V if u["result"] == "silent content" and u["purpose"] == "result"}  # noqa: E731
main = {k for k, u in U.items() if changed(u)}
strict = {k for k, u in U.items() if u["strict"]}
broad = {k for k, x in F.items() if x["purpose"] == "result" and x["final"] == "confirmed"}
notation = {k for k in broad if U[k]["system"] == "same system, other notation"}
P = list(a.packages("main"))
unstable = {(p["package"], q["entry"], r["optional"]) for p in P for r in p["ablations"] if not r.get("lost") and r["factual_error"] is None and r["hidden_error"] is None and any(z.get("control", "same") not in ("same", "opaque") for z in r["levels"].values()) for q in r["asked"]}
first = {}
for p in P:
    for r in p["ablations"]:
        for q in r["asked"]:
            first.setdefault((p["package"], q["entry"], r["optional"]), (r["topic"], r["i"]))
at_first = {(p["package"], e, r["optional"]) for p in P for r in p["ablations"] for e in {q["entry"] for q in r["asked"]} if first[p["package"], e, r["optional"]] == (r["topic"], r["i"]) for c in [a.call(r, e)] if c["outcome"] == "content" and c.get("message", "silent") == "silent" and c["purpose"] == "result"}
V = {"main": main, "with other notations of the same system": strict, "expression or variable, and times": broad - notation, "both": broad,
     "equal up to 1e-3": main & sil(a.units("main", tol=1e-3)), "equal up to 1e-9": main & sil(a.units("main", tol=1e-9)), "no varying control": main - unstable, "first tested expression": main & at_first, "rules of the protocol": main & sil(a.units("main", amended=False)),
     "named in the description": {k for k in main if F[k]["declared"]}}
n = lambda K: {"units": len(K), "packages": len({k[0] for k in K}), **{lab: [sum(U[k]["first_party"] == fp for k in K), len({k[0] for k in K if U[k]["first_party"] == fp})] for lab, fp in (("own", True), ("inherited", False))}}  # noqa: E731
o = (a.RES / "raw/order.txt").read_text().split()[:-400]
second = set(o[10179:])
ran = {p["package"] for p in P if sum(p["examples"].get(k, 0) for k in ("ok", "error", "time limit")) > 0}
out = {"variants": {k: n(v) for k, v in V.items()}, "halves": {"read before the rules were amended": [len({k[0] for k in main} - second), len(ran - second)], "read after": [len({k[0] for k in main} & second), len(ran & second)]},
       "content": {c: {lab: [sum(F[k]["content"] == c and F[k]["first_party"] == fp for k in main), len({k[0] for k in main if F[k]["content"] == c and F[k]["first_party"] == fp})] for lab, fp in (("own", True), ("inherited", False))} for c in sorted({F[k]["content"] for k in main})}}
doc = {(d["package"], d["function"], d["optional"]): d["page"] for d in json.loads((a.RES / "documented.json").read_text())}
out["documented"] = {lab: dict(collections.Counter(doc[k] for k in main if F[k]["first_party"] == fp)) for lab, fp in (("own", True), ("inherited", False))}
pairs = collections.defaultdict(set)
for k in main:
    if not F[k]["first_party"]:
        pairs[F[k]["asker"], k[2]].add(k[0])
out["pairs"] = {"asker and optional": len(pairs), "most packages": max(map(len, pairs.values())), "askers": len({x for x, _ in pairs})}
out["guard names"] = dict(collections.Counter(F[k]["how"] for k in main))
S = json.loads((a.RES / "secondary.json").read_text())
SUG = {}
for x in gzip.open(a.RES / "raw/static.tsv.gz", "rt", errors="replace"):
    v = x.rstrip("\n").split("\t")
    if v[0] == "P":
        SUG[v[1]] = int(v[3])
out["suggestions"] = [{"from": s["from"], "to": s["to"], "packages": s["packages"], "own": len({k[0] for k in main if F[k]["first_party"] and k[0] in SUG and s["from"] <= SUG[k[0]] <= (s["to"] if s["to"] is not None else 10**6)})} for s in S["suggestions"]]
(a.RES / "variants.json").write_text(json.dumps(out, indent=0, sort_keys=True))
print(json.dumps(out, indent=0))

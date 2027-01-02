"""Secondary analyses that the protocol D165 names: sensitivity of the rules, packages by number of suggestions and of reverse dependencies.  -> results/census/secondary.json

Each variant gives the packages with a silent result by its rules and, of these, those with a unit that is confirmed in final.json.  The confirmation is that of the main rules; for "returned value only" the second
program must have seen the returned value change.  "no unstable control" leaves out a unit if a control was unstable in any of its expressions, as the protocol says (D169)."""
import gzip
import json

import analyse as a

F = {(x["package"], x["function"], x["optional"]) for x in json.loads((a.RES / "final.json").read_text()) if x["final"] == "confirmed"}
ran = {p["package"] for p in a.packages("main") if sum(p["examples"].get(k, 0) for k in ("ok", "error", "time limit")) > 0}
key = lambda u: (u["package"], u["function"], u["optional"])  # noqa: E731
silent = lambda U: [u for u in U if u["result"] == "silent content" and u["purpose"] == "result"]  # noqa: E731
base = a.units("main")
unstable = {(p["package"], q["entry"], r["optional"]) for p in a.packages("main") for r in p["ablations"] if not r.get("lost") and r["factual_error"] is None and r["hidden_error"] is None and any(z.get("control", "same") not in ("same", "opaque") for z in r["levels"].values()) for q in r["asked"]}
RET = {(x["package"], x["function"], x["optional"]) for x in json.loads((a.RES / "final.json").read_text()) if x["final"] == "confirmed" and x["returned"]}
V = {"as reported": base, "tolerance 1e-3": a.units("main", tol=1e-3), "tolerance 1e-9": a.units("main", tol=1e-9), "returned value only": a.units("main", only_returned=True), "no unstable control": [u for u in base if key(u) not in unstable]}
out = {"variants": {}}
for name, U in V.items():
    out["variants"][name] = {lab: [len({u["package"] for u in silent(U) if u["first_party"] == fp}), len({u["package"] for u in silent(U) if u["first_party"] == fp and key(u) in (RET if name == "returned value only" else F)})] for lab, fp in (("own", True), ("inherited", False))}
SUG = {}
for x in gzip.open(a.RES / "raw/static.tsv.gz", "rt", errors="replace"):
    v = x.rstrip("\n").split("\t")
    if v[0] == "P":
        SUG[v[1]] = int(v[3])
REVERSE = json.loads((a.RES / "raw/reverse.json").read_text())
C = {lab: {k[0] for k in map(key, [u for u in silent(base) if u["first_party"] == fp]) if k in F} for lab, fp in (("own", True), ("inherited", False))}
for name, count, cuts in (("suggestions", SUG, ((0, 0), (1, 2), (3, 5), (6, 10), (11, 10**6))), ("reverse dependencies", REVERSE, ((0, 0), (1, 4), (5, 49), (50, 10**6)))):
    out[name] = []
    for lo, hi in cuts:
        g = {p for p in ran if p in count and lo <= count[p] <= hi}
        out[name].append({"from": lo, "to": hi if hi < 10**6 else None, "packages": len(g), **{lab: a.interval(len(C[lab] & g), len(g)) + [len(C[lab] & g)] for lab in C}})
(a.RES / "secondary.json").write_text(json.dumps(out, indent=1, default=float))
print(json.dumps(out, default=float))

"""Agreement of the two programs at the same place (D173, M0).  -> results/census/match.json

usage: match.py [run|store]     `run` compares the objects in the work directory (match.R); `store` copies the results of match.R and crs.R to raw/
Screening: six-control run (confirm.jsonl.gz).  Replay: the objects of absent.R, compared with the comparator of the screening.  Same package, optional package, help page, expression and function.
identical        same path, class and description of the change (with both values as printed)
same component   same path and class, another description
other component  the returned value of the same function differs, at another path or in another way
expression only  only the value of the whole expression differs in both
no difference    the returned value and the expression are equal in the replay
not assessable   no common expression, the value was not captured, or complete runs differ"""
import collections
import gzip
import json
import re
import sys

import analyse as a
from final import strict

LEVEL = ["identical", "same component", "other component", "expression only", "no difference", "not assessable"]
if __name__ == "__main__" and "run" in sys.argv:
    import subprocess

    import census as C
    (C.W / "match").mkdir(exist_ok=True)
    for d in C.arms():
        subprocess.run(["docker", "run", "--rm", "--network", "none", "-u", C.cran.user(), "--memory", "24g", "-e", "R_LIBS=/tk/all", "-v", f"{C.W}/lib:/tk/all:ro", "-v", f"{C.HERE}:/c:ro", "-v", f"{C.W}/absent/{d}:/d:ro", "-v", f"{C.W}/match:/o", C.cran.IMG, "Rscript", "--vanilla", "/c/match.R", "/d", f"/o/{d}.jsonl"], check=True, capture_output=True)
    sys.exit()
if __name__ == "__main__" and "store" in sys.argv:
    import census as C
    with gzip.GzipFile(a.RES / "raw/match.jsonl.gz", "wb", mtime=0) as g:
        for n in C.arms():
            g.write((C.W / f"match/{n}.jsonl").read_bytes())
    with gzip.GzipFile(a.RES / "raw/crs.tsv.gz", "wb", mtime=0) as g:
        g.write((C.W / "match/crs.tsv").read_bytes())
CELL = {c["cell"]: c for c in map(json.loads, open(a.RES / "raw/cells.jsonl"))}
REP = collections.defaultdict(dict)
for m in map(json.loads, gzip.open(a.RES / "raw/match.jsonl.gz", "rt")):
    c = CELL[m["cell"]]
    REP[c["package"], c["optional"], c["topic"], m["i"]][m["level"]] = m
SCR = {(p["package"], r["optional"], r["topic"], r["i"]): r for p in a.packages("confirm") for r in p["ablations"] if not r.get("lost") and r["hidden_error"] is None and r["factual_error"] is None and r["controls"] == 6}
REST = set()  # the same key, if something else than the text of a reference system differs as well
CRS = collections.defaultdict(set)  # (package, function, optional package) -> what the notations of reference systems mean in the replay, by GDAL
for x in gzip.open(a.RES / "raw/crs.tsv.gz", "rt"):
    v = x.rstrip("\n").split("\t")
    k = CELL[v[0]]["package"], v[2], CELL[v[0]]["optional"]
    if v[3].startswith("rest: "):
        if v[3][6:] in (*a.CONTENT, "failed"):
            REST.add(k)
    else:
        CRS[k].add(v[3])
con = lambda z: bool(z) and z.get("class") in a.CONTENT  # noqa: E731
plain = lambda s: re.sub(r"0x[0-9a-f]+|/tmp/\S+|\d{4}-\d\d-\d\d[ T]\d\d:\d\d:\d\d(\.\d+)?", "#", s or "")  # noqa: E731  addresses, temporary files, times


def at(k, f):
    s, r = SCR.get(k), REP.get(k)
    if s is None or r is None:
        return None
    x, y = s["levels"].get(f), r.get(f)
    if con(x) and con(y):
        if x["path"] == y["path"] and x["class"] == y["class"]:
            return ("identical" if plain(x["detail"]) == plain(y["detail"]) else "same component"), x, y
        return "other component", x, y
    x, y = s["levels"].get("value"), r.get("value")
    if con(x) and con(y):
        return "expression only", x, y
    if f not in r and not con(s["levels"].get("value")):
        return None
    return "no difference", s["levels"].get(f), r.get(f)


def units():
    places = collections.defaultdict(set)
    for (p, o, t, i), r in SCR.items():
        for q in r["asked"]:
            places[p, q["entry"], o].add((p, o, t, i))
    for u in json.loads((a.RES / "final.json").read_text()):
        if u["purpose"] != "result":
            continue
        k = (u["package"], u["function"], u["optional"])
        best = min((v for v in (at(q, u["function"]) for q in sorted(places[k])) if v), key=lambda v: LEVEL.index(v[0]), default=("not assessable", None, None))
        sys_ = CRS.get(k, set()) - {"none"}
        meaning = None if not (u["content"] == "coordinates" or k in CRS and "proj=" in ((best[2] or {}).get("detail") or "")) else "more than the system" if k in REST else "lost" if "lost" in sys_ else "other system" if sys_ & {"other system", "not readable", "added"} or not sys_ else "same system, other notation"
        yield {"system": meaning, **{x: u[x] for x in ("package", "function", "optional", "asker", "first_party", "final", "persists", "content")}, "strict": strict(u), "match": best[0], "screening": best[1] and {x: best[1].get(x) for x in ("class", "path", "detail")}, "replay": best[2] and {x: best[2].get(x) for x in ("class", "path", "detail")}}


def changed(u):
    """The main count (D173): a strict finding whose change in the reduced library is more than another notation of the same coordinate reference system."""
    return u["strict"] and u["system"] != "same system, other notation"


if __name__ == "__main__":
    U = list(units())
    n = lambda S: {m: sum(u["match"] == m for u in S) for m in LEVEL}  # noqa: E731
    pk = lambda S: len({u["package"] for u in S})  # noqa: E731
    out = {}
    for lab, S in (("strict", [u for u in U if u["strict"]]), ("confirmed", [u for u in U if u["final"] in ("confirmed", "announced elsewhere")]), ("refuted", [u for u in U if u["final"] == "refuted" and u["persists"]]), ("undecided", [u for u in U if u["final"] == "undecided"])):
        out[lab] = {"units": len(S), **n(S)}
        for fp, x in ((True, "own"), (False, "inherited")):
            M = [u for u in S if u["first_party"] == fp and u["match"] in LEVEL[:2]]
            out[lab][x] = {"units": sum(u["first_party"] == fp for u in S), "matched units": len(M), "matched packages": pk(M)}
        out[lab]["matched packages"] = pk([u for u in S if u["match"] in LEVEL[:2]])
    M = [u for u in U if changed(u)]
    ran = {p["package"] for p in a.packages("main") if sum(p["examples"].get(k, 0) for k in ("ok", "error", "time limit")) > 0}
    out["main"] = {"units": len(M), "packages": pk(M), "own": [sum(u["first_party"] for u in M), pk([u for u in M if u["first_party"]])], "inherited": [sum(not u["first_party"] for u in M), pk([u for u in M if not u["first_party"]])], "of": len(ran), "percent": round(100 * pk(M) / len(ran), 3),
                   "match": n(M), "packages in both": pk([u for u in M if u["first_party"] and u["package"] in {v["package"] for v in M if not v["first_party"]}])}
    out["coordinates"] = {m: [sum(u["strict"] and u["system"] == m for u in U), pk([u for u in U if u["strict"] and u["system"] == m])] for m in ("lost", "other system", "same system, other notation")}
    prs = collections.defaultdict(set)
    for u in M:
        if not u["first_party"]:
            prs[u["asker"], u["optional"]].add(u["package"])
    out["inherited pairs"] = sorted(([*k, len(v)] for k, v in prs.items()), key=lambda x: (-x[2], x))
    (a.RES / "match.json").write_text(json.dumps({"summary": out, "units": U}, indent=0))
    print(json.dumps(out, indent=0))
    for u in U:
        if u["strict"] and u["match"] != "identical":
            print(u["match"], "|", u["package"], u["function"], u["optional"], "|", u["screening"], "|", u["replay"])

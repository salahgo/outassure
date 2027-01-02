"""Independent count of the main results of the census from the raw ablations; imports nothing of the analysis.  usage: check_census.py"""
import gzip
import json
import re
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
R = ROOT / "results/census"
N = {k: v.replace("{,}", "") for k, v in re.findall(r"\\newcommand\{\\(\w+)\}\{(.*)\}", (ROOT / "paper/census_numbers.tex").read_text())}
seen = 0


def check(name, value):
    global seen
    assert N[name] == str(value), (name, N[name], value)
    seen += 1


ran = examples = tested = n = loud = 0
unit = defaultdict(set)
asks = {}
for p in map(json.loads, gzip.open(R / "main.jsonl.gz", "rt")):
    n += 1
    e = p["examples"]
    examples += sum(e.values())
    ran += any(e.get(k) for k in ("ok", "error", "time limit"))
    tested += len(p["ablations"])
    for r in p["ablations"]:
        for q in r["asked"]:
            k = (p["package"], q["entry"], r["optional"])
            asks.setdefault(k, set()).add(q["asker"] == p["package"])
            if r.get("lost") or r["factual_error"] is not None:
                unit[k].add("void")
            elif r["hidden_error"] is not None:
                unit[k].add("error")
            else:
                own = r["levels"].get(q["entry"], {})
                if own.get("path") == "" and re.match(r"list of [1-9]\d* -> 0$", own.get("detail") or ""):
                    unit[k].add("not reached")
                    continue
                c = {z["class"] for name, z in r["levels"].items() if name != "output" and "class" in z}
                heard = bool(r["new_conditions"]) or any(str(x).strip() for x in (r["new_stderr"] if isinstance(r["new_stderr"], list) else [r["new_stderr"]]) if x is not None)
                content = c & {"extra", "type", "value", "missing"}
                unit[k].add(("content", heard) if content else ("same" if c <= {"same"} and r["levels"].get("output", {}).get("class", "same") not in ("extra", "type", "value", "missing") else "minor"))
check("cnPk", n); check("cnRan", ran); check("cnEx", examples); check("cnExpr", tested)
real = {k: v - {"void", "not reached"} for k, v in unit.items()}
real = {k: v for k, v in real.items() if v}
own = {k for k in real if True in asks[k]}
check("cnFpUnits", len(own)); check("cnInUnits", len(real) - len(own)); check("cnFpPk", len({k[0] for k in own})); check("cnInPk", len({k[0] for k in real if k not in own}))
silent = {k for k, v in real.items() if ("content", False) in v}
for name, S in (("cnFp", own), ("cnIn", real.keys() - own)):
    check(name + "Same", sum(real[k] <= {"same"} for k in S))
    err = sum("error" in real[k] and k not in silent for k in S)
    assert abs(err - int(N[name + "Err"])) <= 3, (name, err, N[name + "Err"])  # a printed sentence that names the package can turn a silent difference into an announced one
# verdicts of the second program, and the functions whose returned value it saw change
V, back = defaultdict(set), set()
cell = {c["cell"]: (c["package"], c["functions"][0], c["optional"]) for c in map(json.loads, open(R / "raw/cells.jsonl"))}
for x in open(R / "raw/judged.tsv", errors="replace", newline="\n"):
    c, i, level, v = x.split("\t")[:4]
    if level not in ("run", "cond", "output"):
        V[cell[c]].add(v)
        if v == "content" and level == cell[c][1]:
            back.add(cell[c])
for x in open(R / "raw/judged2.tsv", errors="replace", newline="\n"):
    c, i, k, _, of = x.rstrip("\n").split("\t")[:5]
    if int(k):
        V[cell[c]].add("component")
    if cell[c][1] in of.split("|"):
        back.add(cell[c])
F = json.load(open(R / "final.json"))
ok = [x for x in F if x["final"] == "confirmed"]
assert all((x["package"], x["function"], x["optional"]) in silent for x in ok)
for name, fp in (("cnFp", True), ("cnIn", False)):
    r = [x for x in ok if x["first_party"] == fp and x["purpose"] == "result"]
    check(name + "Res", len(r)); check(name + "ResPk", len({x["package"] for x in r}))
    s = [x for x in r if x["place"] == x["function"] and (x["package"], x["function"], x["optional"]) in back and not (x["kind"] == "number" and re.search("time|timing|elapsed|date", x["path"], re.I))]
    check(name + "StUnits", len(s)); check(name + "StPk", len({x["package"] for x in s}))
assert all(V[x["package"], x["function"], x["optional"]] & {"content", "component"} for x in ok)
# changed results (D173): the strict units without those whose only difference in the replay is the text of a reference system that GDAL takes for the same
sys_, rest = defaultdict(set), set()
part = {c["cell"]: (c["package"], c["optional"]) for c in map(json.loads, open(R / "raw/cells.jsonl"))}
for x in gzip.open(R / "raw/crs.tsv.gz", "rt"):
    c, i, f, m, path, a_, b_ = x.rstrip("\n").split("\t")[:7]
    k = (part[c][0], f, part[c][1])
    if m.startswith("rest: "):
        if m[6:] not in ("same", "opaque", "negligible", "cosmetic", "varies"):
            rest.add(k)
    elif m != "none":
        sys_[k].add(m)
texts = defaultdict(set)  # classes and places of the differences of the returned value in the replay
for x in map(json.loads, gzip.open(R / "raw/match.jsonl.gz", "rt")):
    if x["class"] in ("extra", "type", "value", "missing"):
        texts[part[x["cell"]][0], x["level"], part[x["cell"]][1]].add((x["path"], x["detail"]))
crs = lambda q: bool(re.search(r"@srs|projargs|[$]crs", q[0]) or "proj=" in q[1] or "CRS[" in q[1])  # noqa: E731
strict = {}
for x in ok:
    k = (x["package"], x["function"], x["optional"])
    if x["purpose"] == "result" and x["place"] == x["function"] and k in back and not (x["kind"] == "number" and re.search("time|timing|elapsed|date", x["path"], re.I)):
        strict[k] = x["first_party"]
notation = {k for k in strict if sys_[k] and sys_[k] <= {"same system", "equal text"} and k not in rest and any(map(crs, texts[k]))}
main = {k: v for k, v in strict.items() if k not in notation}
check("mnNot", len(notation)); check("mnNotPk", len({k[0] for k in notation})); check("mnUnits", len(main)); check("mnPk", len({k[0] for k in main})); check("mnOwnUnits", sum(main.values())); check("mnOwnPk", len({k[0] for k, v in main.items() if v})); check("mnInUnits", len(main) - sum(main.values())); check("mnInPk", len({k[0] for k, v in main.items() if not v}))
assert all(texts[k] for k in main), "every changed result differs in the returned value of the replay"
cell2 = {c: p for c, p in part.items()}
fixed = defaultdict(list)  # from the restored state, the package really absent: does the returned value change, if the state could be restored?
for x in map(json.loads, open(R / "raw/crossed.jsonl")):
    k = (cell2[x["cell"]][0], x["level"], cell2[x["cell"]][1])
    usable = x["ran"] and not any(x["errors"]) and x["restored"]["class"] in ("same", "opaque", "negligible", "cosmetic")
    fixed[k].append(usable and x["change"]["class"] in ("extra", "type", "value", "missing"))
assert set(fixed) == set(main)
check("cxSame", sum(any(v) for v in fixed.values()))
page = {(e["package"], f, e["optional"]): e for e in map(json.loads, open(R / "ordinary_examples.jsonl")) for f, _ in e["units"]}
P = [page[k] for k in main]
check("orPrint", sum(e["status"][3] == 0 and not e["new_messages"] and bool(e["printed"]) for e in P)); check("orNone", sum(e["status"][3] == 0 and not e["new_messages"] and e["printed"] == 0 for e in P))
B = [json.loads(x) for x in open(ROOT / "results/stable/batch_cran.jsonl")]
check("baN", len(B)); check("baSame", sum(b["first"] == b["batch"] for b in B)); check("baRuns", sum(b["runs_first"] for b in B)); check("baRunsAll", sum(b["runs_batch"] for b in B)); assert all(b["same_output"] for b in B)
# six completed controls behind every confirmed unit
six = defaultdict(set)
for p in map(json.loads, gzip.open(R / "confirm.jsonl.gz", "rt")):
    for r in p["ablations"]:
        for q in r["asked"]:
            if not r.get("lost") and r["hidden_error"] is None and any(z.get("class") in ("extra", "type", "value", "missing") for k, z in r["levels"].items() if k != "output"):
                six[p["package"], q["entry"], r["optional"]].add(r["controls"])
assert all(6 in six[x["package"], x["function"], x["optional"]] for x in ok)
# scripts that looked up no absent name
for corpus, k in (("cran", "C"), ("articles", "A")):
    T = [json.loads(x) for x in open(ROOT / f"results/stable/{corpus}.jsonl")]
    for t in T:  # the image of R brings docopt along
        if t["open"] == ["docopt"]:
            t["open"], t["added"] = [], []
        t["open"] = [n for n in t["open"] if not n.startswith(".")]  # no name of a package
    check(f"sb{k}N", len(T)); check(f"sb{k}Listed", sum(any(y["listed"] for y in t["rounds"]) for t in T))
    d = [(bool(t["open"]), t["rounds"][0]["listed"]) for t in T]  # the default run only
    row = {x: y for x, y in zip(((False, False), (True, False), (False, True), (True, True)), (ROOT / "paper/tab_scripts.tex").read_text().split("\n"))}
    for x, y in row.items():
        assert int(y.replace("{,}", "").split("&")[1 if k == "C" else 6]) == d.count(x), (corpus, x, y, d.count(x))
    check(f"sb{k}Stable", sum(not t["open"] and not any(y["listed"] for y in t["rounds"]) for t in T))
    check(f"sb{k}Outside", sum(bool(t["open"]) and not t["added"] and not any(y["listed"] for y in t["rounds"]) for t in T)); check(f"sb{k}Unknown", sum(any(not n.startswith(".") for n in t["rounds"][-1]["asked"] if n not in t["added"]) for t in T if t["added"] and not any(y["listed"] for y in t["rounds"]))); check(f"sb{k}Added", sum(bool(t["added"]) and not any(y["listed"] for y in t["rounds"]) for t in T))
print("census:", n, "packages,", len(real), "units; confirmed units rest on the second program and six controls:", len(ok), "; matched numbers:", seen)

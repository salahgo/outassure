"""Units and estimates of the census by the rules of protocol D165.

usage: analyse.py collect ARM       workdir census/out/ARM/*.jsonl -> results/census/ARM.jsonl.gz (one line per package; ablations, losses, counts of examples)
       analyse.py units ARM         -> results/census/units_ARM.json (one record per called function and optional package, with its classification)
       analyse.py summary ARM       -> results/census/summary_ARM.json
"""
import collections
import gzip
import json
import os
import re
import statistics
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RES = Path(os.environ.get("CENSUS_RESULTS") or HERE.parents[1] / "results/census")  # another directory for a replay
CONTENT = ("extra", "type", "value", "missing")
ORDER = ["same", "opaque", "negligible", "cosmetic", "extra", "type", "value", "missing"]
KNOWN = set("tmle datawizard mldr microbenchmark TaxicabCA raster move2 datamods wsyn ncvreg optimx sjlabelled LambertW estimatr SpaDES.tools rust mosaicCore".split())
PLOTS = {"ggplot", "gg", "ggplot_built", "Layer", "ggproto", "Scale", "grob", "gTree", "gList", "gtable", "trellis", "plotly", "htmlwidget", "recordedplot", "shiny.tag", "shiny.tag.list"}


def listy(x):
    return [] if x is None else x if isinstance(x, list) else [x]


def names(line, o):
    """Does the line name the package in a sentence of at least two more words?"""
    m = r"(?<![\w.])%s(?![\w.])" % re.escape(o)
    return bool(re.search(m, line)) and len(re.findall(r"[A-Za-z]{2,}", re.sub(r"\b(NA|NaN|Inf|TRUE|FALSE|NULL)\b", " ", re.sub(m, " ", line)))) >= 2


def message(r):
    o, cond, err, out = r["optional"], listy(r["new_conditions"]), listy(r["new_stderr"]), listy(r["new_output"])
    if any(names(x, o) for x in cond + err + out):
        return "names"
    return "vague" if cond or [x for x in err if x.strip()] else "silent"


def call(r, entry, tol=1e-6, only_returned=False, amended=True, need=1):
    """Outcome of one tested expression for the called function `entry`; `amended`: rules of D165 A1."""
    if r.get("lost") or r.get("controls", 1) < need:
        return {"outcome": "lost"}
    if r["factual_error"] is not None:
        return {"outcome": "factual error"}
    if r["hidden_error"] is not None:
        return {"outcome": "error", "says": names(str(r["hidden_error"]), r["optional"]) or any(names(x, r["optional"]) for x in listy(r["new_conditions"]))}
    lv = r["levels"]

    def cls(z):
        c = z["class"]
        if c in ("value", "negligible") and z.get("rel") is not None and z["rel"] != float("inf"):
            c = "same" if z["rel"] <= 1e-12 else "negligible" if z["rel"] <= tol else "value"
        return c
    val = {k: z for k, z in lv.items() if k != "output" and not (k == entry and False)}
    keep = {k: z for k, z in val.items() if k == entry} if only_returned else val
    best = max(keep.items(), key=lambda kv: (ORDER.index(cls(kv[1])), kv[0] == entry, kv[0] == "value"), default=None)
    c, z = (cls(best[1]), best[1]) if best else ("same", {"path": "", "detail": "", "rel": None})
    own = lv.get(entry)
    if amended and own and re.fullmatch(r"list of [1-9]\d* -> 0", own.get("detail") or "") and own["path"] == "":
        return {"outcome": "not reached"}
    out = cls(lv["output"]) if "output" in lv else "same"
    if c not in CONTENT:
        return {"outcome": "printed only" if out in CONTENT else c, "message": message(r), "place": "output" if out in CONTENT else best[0] if best else "", "path": lv["output"]["path"] if out in CONTENT else z["path"],
                "detail": lv["output"]["detail"] if out in CONTENT else z["detail"], "printed": out, "unstable": any(q.get("control", "same") not in ("same", "opaque") for q in lv.values())}
    about = z.get("about") or lv.get(entry, {}).get("about") or {}
    if amended and own and (own.get("about") or {}).get("flag") and cls(own) in CONTENT:
        about = own["about"]
    plot = "<plot>" in z["path"] or about.get("class") in PLOTS or any(re.search(r"(^| )(%s)( |$)" % "|".join(map(re.escape, PLOTS)), s) for s in [z["detail"]] if c in ("type", "missing", "extra") and ("instead of" in s or "->" in s))
    if about.get("flag") or (about.get("holds_name") and (re.search(r"logical value|strings", z["detail"]) or c in ("missing", "extra"))) or (amended and ("logical value" in z["detail"] and r["optional"].lower() in z["path"].lower() or re.search(r"[$@]version$", z["path"], re.I))):  # the last part: D165 A8
        p = "availability"
    elif plot or (amended and re.search(r"strings", z["detail"]) and re.search(r": #[0-9A-Fa-f]{6,8} -> #[0-9A-Fa-f]{6,8}$", z["detail"].split("\n")[0][:200])):
        p = "graphic"
    elif c == "value" and r.get("seed_differs") and "numbers differ" in z["detail"]:
        p = "random stream"
    else:
        p = "result"
    kind = {"missing": "lost", "extra": "kind", "type": "kind"}.get(c) or ("sign" if amended and z.get("rel") == 2 and "numbers differ" in z["detail"] else "number" if "number" in z["detail"] or "logical value" in z["detail"] else "words")
    return {"outcome": "content", "message": message(r), "class": c, "purpose": p, "kind": kind, "rel": None if z.get("rel") is None else min(z["rel"], 1e300), "place": best[0], "path": z["path"], "detail": z["detail"],
            "unstable": any(q.get("control", "same") not in ("same", "opaque") for q in lv.values())}


def collect(arm):
    sys.path.insert(0, str(HERE))
    import census as C
    src = C.W / "out" / arm
    o = C.order()
    o = o[-C.DEV:] if arm.startswith("dev") else o[:-C.DEV]
    RES.mkdir(parents=True, exist_ok=True)
    n = 0
    with gzip.open(RES / f"{arm}.jsonl.gz", "wt") as g:
        for p in o:
            f = src / f"{p}.jsonl"
            if not C.finished(f):
                continue
            n += 1
            rec = {"package": p, "status": "ok", "examples": collections.Counter(), "ablations": [], "lost": []}
            for l in open(f, errors="replace"):
                try:
                    r = json.loads(l)
                except json.JSONDecodeError:
                    rec["bad_lines"] = rec.get("bad_lines", 0) + 1
                    continue
                k = r.pop("kind")
                r.pop("package", None)
                if k == "package":
                    rec.update(status=r["status"], topics=r.get("topics"), load_error=r.get("error"))
                    rec["asked_at_load"] = sorted({a["o"] for a in r.get("at_load") or []})
                elif k == "example":
                    rec["examples"][r["status"] if r["status"] in ("ok", "error", "time limit", "broken") else "broken"] += 1
                    rec["script_asks"] = rec.get("script_asks", 0) + bool(r.get("script_asks"))
                elif k == "lost":
                    rec["lost"].append([r["topic"], r.get("i"), r["why"][:120]])
                elif k == "killed":
                    rec["killed"] = r["why"][:300]
                elif k == "planted":
                    rec.setdefault("planted", []).append(r)
                elif k == "ablation":
                    rec["ablations"].append(r)
            g.write(json.dumps(rec) + "\n")
    print(arm, n, "of", len(o), "packages")


def packages(arm):
    with gzip.open(RES / f"{arm}.jsonl.gz", "rt") as g:
        yield from map(json.loads, g)


def units(arm, tol=1e-6, only_returned=False, amended=True):
    """package under test, called function, optional package -> calls"""
    out = []
    for p in packages(arm):
        U = collections.defaultdict(list)
        for r in p["ablations"]:
            for e in sorted({q["entry"] for q in r["asked"]}):
                q_ = [q for q in r["asked"] if q["entry"] == e]
                a = next((q for q in q_ if q["asker"] == p["package"]), q_[0])  # own, if the package under test is among those that ask
                U[e, r["optional"]].append(({"topic": r["topic"], "i": r["i"], "asker": a["asker"], "guard": a["guard"], "how": a["how"], "code": r["code"][:160]}, call(r, e, tol, only_returned, amended, 6 if arm.startswith("confirm") else 1)))
        for (e, o), v in U.items():
            says = lambda c: c.get("message", "silent")  # noqa: E731
            sil = [(q, c) for q, c in v if c["outcome"] == "content" and says(c) == "silent"]
            rank = lambda t: ({"result": 3, "random stream": 2, "graphic": 1, "availability": 0}[t[1]["purpose"]], ORDER.index(t[1]["class"]), t[1]["rel"] or 0)  # noqa: E731
            tested = [(q, c) for q, c in v if c["outcome"] not in ("lost", "factual error", "not reached")]
            ann = [(q, c) for q, c in tested if c["outcome"] == "content" and says(c) != "silent"]
            if not tested:
                res, best = "not reached" if any(c["outcome"] == "not reached" for _, c in v) else "not tested", v[0]
            elif sil:
                best = max(sil, key=rank)
                res = "silent content"
            elif any(c["outcome"] == "error" for _, c in tested):
                best = next(t for t in tested if t[1]["outcome"] == "error")
                res = "error"
            elif ann:
                best = max(ann, key=rank)
                res = "announced content"
            else:
                best = max(tested, key=lambda t: ["same", "opaque", "negligible", "cosmetic", "printed only"].index(t[1]["outcome"]))
                res = best[1]["outcome"] + (" (message)" if best[1]["outcome"] in ("printed only", "cosmetic") and says(best[1]) != "silent" else "")
            out.append({"package": p["package"], "function": e, "optional": o, "asker": best[0]["asker"], "first_party": any(q["asker"] == p["package"] for q, _ in v), "result": res, "calls": len(v), "tested": len(tested),
                        "outcomes": dict(collections.Counter(c["outcome"] + "/" + says(c) if c["outcome"] == "content" else c["outcome"] for _, c in v)), **{k: best[0][k] for k in ("topic", "i", "guard", "how", "code")}, **{k: w for k, w in best[1].items() if k not in ("outcome",)}})
    return out


def interval(k, n):
    from scipy.stats import binomtest
    if not n:
        return [0, 0, 0]
    c = binomtest(k, n).proportion_ci()
    return [round(100 * x, 2) for x in (k / n, c.low, c.high)]


def summary(arm, U=None):
    P = list(packages(arm))
    U = U if U is not None else json.loads((RES / f"units_{arm}.json").read_text())
    ran = {p["package"] for p in P if p["examples"].get("ok", 0) + p["examples"].get("error", 0) + p["examples"].get("time limit", 0) > 0}
    s = {"packages": len(P), "status": collections.Counter(p["status"] if not p.get("killed") else "killed" for p in P), "with_example": len(ran), "examples": sum((collections.Counter(p["examples"]) for p in P), collections.Counter()),
         "expressions_tested": sum(len(p["ablations"]) for p in P), "lost": sum(len(p["lost"]) for p in P) + sum(bool(r.get("lost")) for p in P for r in p["ablations"]), "script_asks": sum(p.get("script_asks", 0) for p in P)}
    for name, F in (("first_party", [u for u in U if u["first_party"]]), ("inherited", [u for u in U if not u["first_party"]])):
        t = [u for u in F if u["result"] not in ("not tested", "not reached")]
        sil = [u for u in t if u["result"] == "silent content"]
        res = [u for u in sil if u["purpose"] == "result"]
        k = lambda v: len({u["package"] for u in v})  # noqa: E731
        s[name] = {"units": len(F), "tested": len(t), "functions": len({(u["package"], u["function"]) for u in t}), "packages_tested": k(t), "outcomes": collections.Counter(u["result"] for u in t), "silent_purpose": collections.Counter(u["purpose"] for u in sil),
                   "silent_result_kind": collections.Counter(u["kind"] for u in res), "silent_result_units": len(res), "silent_result_packages": k(res), "silent_result_share": interval(k(res), len(ran)),
                   "silent_result_functions": len({(u["package"], u["function"]) for u in res}), "silent_any_packages": k(sil), "silent_any_share": interval(k(sil), len(ran)), "silent_of_tested_units": interval(len(res), len(t)),
                   "large_number": sum(u["kind"] == "number" and (u["rel"] or 0) > 1e-2 for u in res), "median_rel": statistics.median([u["rel"] for u in res if u["kind"] == "number" and u["rel"]] or [0]),
                   "without_known": interval(len({u["package"] for u in res if u["package"] not in KNOWN and u["asker"] not in KNOWN}), len(ran - KNOWN)), "optional_top": collections.Counter(u["optional"] for u in res).most_common(15), "asker_top": collections.Counter(u["asker"] for u in res).most_common(15)}
    return s


if __name__ == "__main__":
    what, arm = sys.argv[1:3]
    if what == "collect":
        collect(arm)
    elif what == "units":
        u = units(arm)
        (RES / f"units_{arm}.json").write_text("[\n" + ",\n".join(json.dumps(x) for x in u) + "\n]\n")
        print(len(u), collections.Counter((x["result"], x["first_party"]) for x in u))
    else:
        s = summary(arm)
        (RES / f"summary_{arm}.json").write_text(json.dumps(s, indent=1))
        print(json.dumps(s, indent=1))

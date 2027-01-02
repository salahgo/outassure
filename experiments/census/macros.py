"""Numbers and tables of the article from the records.  -> paper/{census_numbers,tab_outcomes,tab_content,tab_sensitivity,tab_ordinary,tab_scripts,tab_planted}.tex      (numbers.tex, also used, comes from experiments/macros.py)"""
import collections
import json
import re
import statistics as st
import sys
from pathlib import Path

import numpy as np
from scipy.stats import binomtest

ROOT = Path(__file__).resolve().parents[2]
R, M = ROOT / "results", ROOT / "paper"
N = {}


def num(x):
    return f"{x:,}".replace(",", "{,}") if isinstance(x, (int, np.integer)) else x


def put(k, v):
    assert re.fullmatch(r"[A-Za-z]+", k) and k not in N, k
    N[k] = num(v)


def share(k, a, n, d=1):
    c = binomtest(a, n).proportion_ci()
    put(k, a)
    put(k + "Pct", f"{100 * a / n:.{d}f}")
    put(k + "Lo", f"{100 * c.low:.{d}f}")
    put(k + "Hi", f"{100 * c.high:.{d}f}")


sys.path.insert(0, str(Path(__file__).resolve().parent))
import analyse  # noqa: E402
from final import strict  # noqa: E402
from stable_summary import scripts  # noqa: E402

load = lambda f: json.loads((R / "census" / f).read_text())  # noqa: E731
S, F, U = load("summary_main.json"), load("final.json"), load("units_main.json")
put("plPackages", 3000); put("cnPk", S["packages"]); put("cnRan", S["with_example"]); put("cnEx", sum(S["examples"].values())); put("cnExpr", S["expressions_tested"]); put("cnFail", S["status"].get("not loadable", 0)); put("cnNoEx", S["packages"] - S["with_example"] - S["status"].get("not loadable", 0))  # the package that exceeded its time limit had examples that ran
put("cnLost", S["lost"]); put("cnTimeout", S["examples"].get("time limit", 0) + S["examples"].get("broken", 0)); put("cnExErr", S["examples"].get("error", 0)); put("cnKilled", S["status"].get("killed", 0)); put("cnDev", 400); put("cnAll", S["packages"] + 400)
ran = S["with_example"]
fine = {p["package"] for p in analyse.packages("main") if p["examples"].get("ok", 0) > 0}; put("cnRanOk", len(fine)); assert {u["package"] for u in load("match.json")["units"] if u["strict"]} <= fine
key = lambda u: (u["package"], u["function"], u["optional"])  # noqa: E731
fin = {key(x): x for x in F}
OUT = [("error", "Stops with an error"), ("announced", "Other content, announced"), ("silent", "Other content, silent"), ("printed", "Only the printed text differs"), ("mild", "Cosmetic, negligible or opaque"), ("same", "No difference")]


def outcome(u):
    r = u["result"]
    if r == "silent content":
        x = fin[key(u)]["final"]
        return {"confirmed": "silent", "announced elsewhere": "announced", "refuted": "refuted", "undecided": "undecided"}[x]
    return {"error": "error", "announced content": "announced", "same": "same"}.get(r) or ("printed" if r.startswith("printed") else "mild")


T = {}
for fp, n in ((True, "Fp"), (False, "In")):
    t = [u for u in U if u["first_party"] == fp and u["result"] not in ("not tested", "not reached")]
    c = collections.Counter(map(outcome, t))
    T[fp] = (len(t), c)
    put("cn" + n + "Units", len(t)); put("cn" + n + "Fun", len({(u["package"], u["function"]) for u in t})); put("cn" + n + "Pk", len({u["package"] for u in t}))
    for k, a in (("error", "Err"), ("announced", "Ann"), ("silent", "Sil"), ("same", "Same"), ("refuted", "Ref"), ("undecided", "Und")):
        put("cn" + n + a, c[k]); put("cn" + n + a + "Pct", f"{100 * c[k] / len(t):.0f}" if c[k] / len(t) >= .0995 or c[k] == 0 else f"{100 * c[k] / len(t):.1f}")
    f = [x for x in F if x["first_party"] == fp and x["final"] == "confirmed"]
    p = collections.Counter(x["purpose"] for x in f)
    for k, a in (("result", "Res"), ("availability", "Ava"), ("graphic", "Gra"), ("random stream", "Rnd")):
        put("cn" + n + a, p[k])
    res = [x for x in f if x["purpose"] == "result"]
    share("cn" + n + "ResPk", len({x["package"] for x in res}), ran, 2)
    s = [x for x in res if strict(x)]
    share("cn" + n + "StPk", len({x["package"] for x in s}), ran, 2); put("cn" + n + "StUnits", len(s)); put("cn" + n + "StFun", len({(x["package"], x["function"]) for x in s})); put("cn" + n + "Clock", sum(x["content"] == "clock" for x in res)); put("cn" + n + "NotOwn", sum(x["content"] != "clock" and not strict(x) for x in res))
    put("cn" + n + "Undecl", sum(not x["declared"] for x in s))
    put("cn" + n + "NumPk", len({x["package"] for x in s if x["content"] == "numbers"}))
    T[fp] += (s,)
    k0 = [x for x in F if x["first_party"] == fp and x["purpose"] == "result"]
    put("cn" + n + "RawUnits", len(k0)); put("cn" + n + "RawPk", len({x["package"] for x in k0}))
share("cnBothPk", len({x["package"] for fp in T for x in T[fp][2]}), ran, 2)
put("cnStOfPk", f"{100 * len({x['package'] for x in T[True][2]}) / len({u['package'] for u in U if u['first_party'] and u['result'] not in ('not tested', 'not reached')}):.1f}")
sp = [x for x in T[False][2] if (x["asker"], x["optional"]) == ("sp", "sf")]
put("cnSpUnits", len(sp)); put("cnSpPk", len({x["package"] for x in sp})); put("cnInNoSpPk", len({x["package"] for x in T[False][2] if x not in sp})); put("cnInAskers", len({(x["asker"], x["optional"]) for x in T[False][2]}))
KNOWN = set("tmle datawizard mldr microbenchmark TaxicabCA raster move2 datamods wsyn ncvreg optimx sjlabelled LambertW estimatr SpaDES.tools rust mosaicCore".split())
put("cnFpStNew", len({x["package"] for x in T[True][2]} - KNOWN))
doc = load("documented.json")
put("dcNamed", sum(d["first_party"] and d["page"] == "named" for d in doc)); put("dcNo", sum(d["first_party"] and d["page"] != "named" for d in doc))
put("cnHours", "4.4"); put("poSampled", 1600)
old = dict(re.findall(r"\\newcommand\{\\(\w+)\}\{(.*)\}", (ROOT / "paper/printed_output/numbers.tex").read_text()))
put("gkAllSkip", int(old["gkIf"]) + int(old["gkSkip"]))
pop = load("popular.json"); assert str(pop["0"]["both"][1]) == str(N["cnBothPk"]); put("poHun", pop["100"]["both"][1]); put("poFiv", pop["500"]["both"][1])
SE = load("secondary.json")["variants"]
fall = [100 * (1 - SE[k][g][1] / SE["as reported"][g][1]) for k in ("returned value only", "no unstable control") for g in ("own", "inherited")]; put("seLo", f"{min(fall):.0f}"); put("seHi", f"{max(fall):.0f}")
sg = load("secondary.json")["suggestions"]; put("sgNone", f"{sg[0]['inherited'][0]:.2f}"); put("sgLow", f"{sg[1]['own'][0]:.1f}"); put("sgHigh", f"{sg[-1]['own'][0]:.1f}")
ER = [u for u in U if u["result"] not in ("not tested", "not reached")]; put("cnAllUnits", len(ER)); put("cnAllErrPct", f"{100 * sum(u['result'] == 'error' for u in ER) / len(ER):.0f}"); put("cnAllPairs", len({(u["function"], u["optional"]) for u in ER}))
ow = collections.Counter(k.split("/")[0] for u in ER if u["first_party"] for k, n in u["outcomes"].items() for _ in range(n)); ow = {k: n for k, n in ow.items() if k not in ("lost", "factual error", "not reached")}
put("cnFpEntries", sum(ow.values())); put("cnFpEntErrPct", f"{100 * ow['error'] / sum(ow.values()):.0f}"); put("cnFpMulti", sum(u["tested"] > 1 for u in ER if u["first_party"]))
put("cnUnres", sum(u["function"].endswith("::?") for u in ER))
put("cnNotTested", sum(u["result"] == "not tested" for u in U)); put("cnNotReached", sum(u["result"] == "not reached" for u in U))
half = load("halves.json")
put("cnHalfOwnA", half["amended own"][0][0]); put("cnHalfOwnB", half["amended own"][1][0]); put("cnHalfInA", half["amended inherited"][0][0]); put("cnHalfInB", half["amended inherited"][1][0]); put("cnHalfNA", half["first"][1]); put("cnHalfNB", half["second"][1])
put("cnHalfA", f"{half['first'][0] / half['first'][1] * 100:.2f}"); put("cnHalfB", f"{half['second'][0] / half['second'][1] * 100:.2f}"); put("cnFpRawProt", half["protocol"][0]); put("cnInRawProt", half["protocol"][1])
# tables
L = []
for k, lab in OUT:
    L.append(f"{lab} & " + " & ".join(f"{num(T[fp][1][k])} & {100 * T[fp][1][k] / T[fp][0]:.1f}" for fp in (True, False)) + r" \\")
L.append(r"\addlinespace Silent in the screen, not confirmed & " + " & ".join(f"{T[fp][1]['refuted']} & {100 * T[fp][1]['refuted'] / T[fp][0]:.1f}" for fp in (True, False)) + r" \\")
L.append(r"Silent in the screen, undecided & " + " & ".join(f"{T[fp][1]['undecided']} & {100 * T[fp][1]['undecided'] / T[fp][0]:.1f}" for fp in (True, False)) + r" \\")
L.append(r"\midrule Tested & " + " & ".join(f"{num(T[fp][0])} & " for fp in (True, False)) + r" \\")
(M / "tab_outcomes.tex").write_text("\n".join(L) + "\n")
# validation
P = load("validation_planted.json")
put("plExpr", P["expressions"]); put("plPk", P["packages"]); put("plHit", P["content_detected"][0]); put("plPos", P["content_detected"][1]); put("plHitPct", f"{100 * P['content_detected'][0] / P['content_detected'][1]:.1f}"); put("plFalse", P["false_content"][0]); put("plNeg", P["false_content"][1])
put("plFalsePct", f"{100 * P['false_content'][0] / P['false_content'][1]:.2f}"); put("plClass", f"{100 * P['class_agreement'][0] / P['class_agreement'][1]:.1f}"); put("plSayMiss", P["announced_called_silent"][0]); put("plSay", P["announced_called_silent"][1]); put("plQuiet", P["silent_called_announced"][0]); put("plQuietN", P["silent_called_announced"][1])
A = {key(u): u["verdict"] for u in load("validation_absent.json")["units"]}
G = collections.Counter((u["group"], u["verdict"]) for u in load("validation_absent.json")["units"])
put("abSame", G["same", "same"] + G["same", "dress"]); put("abSameDiff", G["same", "content"] + G["same", "content (announced)"] + G["same", "error"] + G["same", "printed only"]); put("abSameN", sum(n for (g, v), n in G.items() if g == "same" and not v.startswith("undecided")))
rs = [x for x in F if x["purpose"] == "result"]
per = [x for x in rs if x["persists"]]
dec = [x for x in per if x["final"] != "undecided"]
put("abRes", len(rs)); put("abPersist", len(per)); put("abStill", sum(x["final"] == "confirmed" for x in dec)); put("abEls", sum(x["final"] == "announced elsewhere" for x in dec)); put("abNoise", len(rs) - len(per)); put("abDec", len(dec)); put("abYes", sum(x["final"] in ("confirmed", "announced elsewhere") for x in dec)); put("abNo", sum(x["final"] == "refuted" for x in dec)); put("abYesPct", f"{100 * sum(x['final'] != 'refuted' for x in dec) / len(dec):.0f}"); put("abUnd", len(per) - len(dec))
RF = load("refuted.json"); assert {key(x) for x in RF} == {key(x) for x in dec if x["final"] == "refuted"}
rf = collections.Counter(x["reason"] for x in RF)
word = lambda n: "zero one two three four five six seven eight nine".split()[n] if n < 10 else n  # noqa: E731
assert not rf["other"]
put("rfElse", rf["elsewhere"] + rf["clock"]); put("rfLoaded", word(rf["loaded before"])); put("rfAtLoad", word(rf["asked while loading"])); put("rfAttr", word(rf["attribute"])); put("rfTol", word(rf["tolerance"]))
OLD = json.loads((a.RES / "preA5/final.json").read_text()) if hasattr(a, "RES") else load("preA5/final.json")
put("abNoFirst", sum(x["purpose"] == "result" and x["persists"] and x["final"] == "refuted" for x in OLD)); put("asRerun", 793)
Q = load("validation_repeat.json")
put("rpPk", Q["packages"]); put("rpUnits", Q["units"]); put("rpSame", Q["same outcome"]); put("rpPct", f"{Q['share'][0]:.0f}")
Z = load("validation_static.json")
put("stcPk", Z["packages scanned"]); put("stcGuards", Z["guards in functions"]); put("stcSil", Z["silent guards"]); put("stcSilFun", Z["functions with a silent guard"]); put("stcSilPk", Z["packages with a silent guard"]); put("stcSilPct", f"{Z['share of packages'][0]:.1f}"); put("stcReach", Z["functions with a silent guard that the census reached"]); put("stcReachPct", f"{100 * Z['functions with a silent guard that the census reached'] / Z['functions with a silent guard']:.0f}")
b = Z["branch without the package"]
put("stcErrPct", f"{100 * b['error'] / Z['guards in functions']:.0f}"); put("stcMsgPct", f"{100 * b['message'] / Z['guards in functions']:.0f}")
# stable installations
B = json.loads((R / "stable/summary.json").read_text())
i_ = lambda x: int(x) if float(x).is_integer() else x  # noqa: E731
for corpus, n in (("cran", "C"), ("articles", "A")):
    if corpus not in B:
        continue
    b, p = B[corpus], "sb" + n
    T_ = b["scripts"]
    put(p + "N", T_); put(p + "Stable", b["stable by default"]); put(p + "Outside", b["only names outside the library"][0]); put(p + "Larger", b["larger than complete"]); put(p + "SEq", b["stable by default, equal"]); put(p + "SNc", b["stable by default, not comparable"]); put(p + "Closed", b["added, no name outside the library left"])
    put(p + "Ask", b["asked for an absent name"]); put(p + "HarmAsk", b["harmed, asked for an absent name"]); put(p + "AskPrec", f"{100 * b['harmed, asked for an absent name'] / b['asked for an absent name']:.0f}"); put(p + "UnionNothing", b["union adds nothing"]); put(p + "StablePct", f"{100 * b['stable by default'] / T_:.0f}"); put(p + "Listed", b["library listed"]); put(p + "Open", b["open question"])
    for k, a in (("stable by default, output differs", "SD"), ("complete, differing", "CD"), ("union, differing", "UD")):
        put(p + a, sum(b[k].values())); put(p + a + "Real", b[k].get("counterexample", 0))
    put(p + "Added", b["added"]); put(p + "Rounds", i_(b["rounds"][0])); put(p + "RoundsMax", b["rounds"][1]); put(p + "Plus", i_(b["packages added"][0])); put(p + "PlusHi", b["packages added"][1]); put(p + "Full", i_(b["packages suggested"][0])); put(p + "FullHi", b["packages suggested"][1])
    put(p + "Undecl", b["with undeclared"]); put(p + "UndeclPct", f"{100 * b['with undeclared'] / b['added']:.0f}"); put(p + "Unknown", b["still asks for names outside the snapshot"])
    put(p + "Cmp", b["comparable with complete"]); put(p + "Eq", b["equal to complete"]); put(p + "Union", b["union"]); put(p + "UnionEq", b["union equal"]); put(p + "UnionNc", b["union not comparable"])
    put(p + "Harm", b["default harmed"]); put(p + "HarmOpen", b["harmed with an open question"]); put(p + "Prec", f"{100 * b['open and harmed'] / b['open question']:.0f}"); put(p + "Fix", b["harmed, then as complete"][0]); put(p + "FixN", b["harmed, then as complete"][1])
    put(p + "Fails", b["default fails"]); put(p + "Altered", b["ends normally with other output"] - b["stable and altered"])
    put(p + "Max", b["asked and installed"][1]); put(p + "Asked", i_(b["asked and installed"][0]))
FZ = json.loads((R / "stable/fuzz.json").read_text())
for lab, n in (("present", "fz"), ("before D170", "fzOld")):
    for k, q in (("cases", "Cases"), ("changed", "Changed"), ("changed and certified", "False")):
        put(n + q, sum(FZ[lab][x][k] for x in ("python", "R")))
put("fzPy", FZ["present"]["python"]["cases"]); put("fzR", FZ["present"]["R"]["cases"]); put("fzCert", sum(FZ["present"][x]["certified"] - FZ["present"][x]["changed and certified"] for x in ("python", "R"))); put("fzUnch", sum(FZ["present"][x]["cases"] - FZ["present"][x]["changed"] for x in ("python", "R")))
assert N["fzFalse"] == 0 or N["fzFalse"] == "0"
DF, ST = [], {}
for c in ("cran", "articles"):
    DF += map(json.loads, open(R / f"stable/default_{c}.jsonl"))
    ST |= {(v["unit"], v["script"]): v for v in scripts(c)}
quiet = [d for d in DF if not ST[d["unit"], d["script"]]["open"] and not ST[d["unit"], d["script"]]["listed"]]
assert len(DF) == len(ST)
put("dfStable", len(quiet)); put("dfBoth", sum(d["verdict"] == "stable" for d in quiet)); put("dfUnd", sum(d["verdict"] == "undecided" for d in quiet)); put("dfOther", sum(d["verdict"] not in ("stable", "undecided") for d in quiet))
put("dfWrong", sum(d["verdict"] == "stable" for d in DF if ST[d["unit"], d["script"]]["open"])); put("dfList", sum(d["verdict"] == "stable" for d in DF if ST[d["unit"], d["script"]]["listed"]))
put("sbTotal", sum(B[c]["scripts"] for c in B))
put("sbCQuietHarm", word(B["cran"]["default harmed"] - B["cran"]["harmed, asked for an absent name"])); assert B["articles"]["default harmed"] == B["articles"]["harmed, asked for an absent name"]

# D173: the same change in the reduced library, ordinary checks, scripts by what they look up, all missing packages at once
import gzip  # noqa: E402

MU = load("match.json"); VR, RW = load("variants.json"), load("review.json"); mn = MU["summary"]["main"]; VA = VR["variants"]
put("mnUnits", mn["units"]); put("mnPk", mn["packages"]); put("mnPct", f"{mn['percent']:.2f}"); put("mnOwnUnits", mn["own"][0]); put("mnOwnPk", mn["own"][1]); put("mnInUnits", mn["inherited"][0]); put("mnInPk", mn["inherited"][1]); put("mnOwnShare", f"{100 * mn['own'][1] / len({u['package'] for u in U if u['first_party'] and u['result'] not in ('not tested', 'not reached')}):.1f}"); put("mnInShare", f"{100 * mn['inherited'][1] / len({u['package'] for u in U if not u['first_party'] and u['result'] not in ('not tested', 'not reached')}):.1f}"); put("mnBoth", word(mn["packages in both"])); put("mnIdent", mn["match"]["identical"]); put("mnOther", word(mn["units"] - mn["match"]["identical"]))
co = MU["summary"]["coordinates"]; put("mnNot", co["same system, other notation"][0]); put("mnNotPk", co["same system, other notation"][1]); put("mnLost", word(co["lost"][0])); put("mnLostPk", word(co["lost"][1])); assert co["other system"] == [1, 1] and {(u["asker"], u["optional"]) for u in MU["units"] if u["strict"] and u["system"] == "same system, other notation"} == {("sp", "sf")}
put("mnUndecl", mn["inherited"][0] - VA["named in the description"]["inherited"][0]); put("mnPairs", VR["pairs"]["asker and optional"]); put("mnAskers", VR["pairs"]["askers"]); put("mnPairMost", word(VR["pairs"]["most packages"])); put("mnNamed", VR["documented"]["own"]["named"])
put("mnNumPk", VR["content"]["numbers"]["own"][1] + 0); put("mnHalfA", VR["halves"]["read before the rules were amended"][0]); put("mnHalfB", VR["halves"]["read after"][0])
g = RW["stages"]; order = ["candidates", "persist", "decidable", "replay differs", "no earlier message", "strict"]
for k, n in zip(order, ("Cand", "Persist", "Dec", "Diff", "Quiet", "Strict")):
    put("fl" + n, g[k]["all"][0]); put("fl" + n + "Own", g[k]["own"][0]); put("fl" + n + "In", g[k]["inherited"][0])
for (x, y), n in zip(zip(order, order[1:]), ("Noise", "Und", "No", "Els", "Outside")):
    put("fl" + n, g[x]["all"][0] - g[y]["all"][0])
assert g["strict"]["all"][0] - co["same system, other notation"][0] == mn["units"]
put("flStrictPk", g["strict"]["all"][1]); put("flCandPk", g["candidates"]["all"][1]); put("abNegPop", RW["replay of 'same'"]["drawn from"]); put("abNegUnd", RW["replay of 'same'"]["verdicts"]["undecided"])
an = RW["replay of 'announced content'"]; put("abAnn", an["drawn"]); put("abAnnPop", an["drawn from"]); put("abAnnUnd", an["verdicts"]["undecided"]); put("abAnnDiff", an["verdicts"]["content (announced)"] + an["verdicts"]["content"]); put("abAnnQuiet", an["verdicts"]["content"])
put("cnBoth", RW["units"]["asked by both origins"]); put("cnCapPages", RW["caps"]["packages with 20 help pages run"]); put("cnCapExpr", RW["caps"]["combinations with five tested expressions"]); put("cnCombos", RW["caps"]["combinations tested"])
CX = load("crossed.json")["summary"]["all"]; assert set(CX) <= {"same", "not assessable"} and sum(CX.values()) == mn["units"]; put("cxSame", CX["same"]); put("cxNa", word(CX["not assessable"])); cw = load("crossed.json")["summary"]["why not assessable"]; put("cxFail", word(cw["the call fails"])); put("cxOther", word(cw["the complete library gives another value from the restored state"]))
ck = lambda u: (u["package"], u["function"], u["optional"])  # noqa: E731
ident = {ck(u): u["match"] == "identical" for u in MU["units"] if u["strict"] and u["system"] != "same system, other notation"}; assert len(ident) == mn["units"]
assert all(ident[ck(u)] for u in load("crossed.json")["units"] if u["outcome"] != "same") and {k[0] for k, v in ident.items() if not v} == {"colorist", "PearsonDS"}
put("mnIdentPk", len({k[0] for k, v in ident.items() if v})); put("abAnnDec", an["drawn"] - an["verdicts"]["undecided"])
OR = load("ordinary.json"); oe, ot = OR["examples"], OR["tests"]
put("orExit", word(oe["main"]["exit status"])); put("orMsg", word(oe["main"]["other new message"])); put("orPrint", oe["main"]["printed lines"]); put("orNone", oe["main"]["nothing"]); put("orNonePk", OR["nothing in examples"]["packages"]); put("orGone", word(len(OR["a line on standard error disappears"]))); assert {x[0] for x in OR["a line on standard error disappears"]} == {"buildmer", "MarZIC"}; put("orAny", OR["nothing anywhere"]["units"]); put("orAnyPk", OR["nothing anywhere"]["packages"]); assert oe["main"]["message naming the package"] == oe["main"]["not comparable"] == 0
put("onUnits", oe["no difference"]["units"]); put("onSome", sum(oe["no difference"][k] for k in ("exit status", "message naming the package", "other new message", "printed lines")))
put("otPairs", ot["pairs"]); put("otPk", ot["packages"]); put("otNone", ot["cran"]["no tests"]); put("otFail", ot["cran"].get("failure", 0)); put("otBroken", word(ot["cran"].get("fails in both", 0))); put("otSkip", word(ot["cran"].get("skips more tests", 0))); put("otQuiet", ot["cran"].get("nothing", 0)); put("otFailDev", ot["developer"].get("failure", 0)); assert "missing" not in ot["cran"]
NE = json.loads((R / "stable/neutral.json").read_text()); BA = json.loads((R / "stable/batch.json").read_text())
assert NE["same status and lines"] == NE["scripts"]; put("ntN", NE["scripts"])
put("baN", BA["cran"]["scripts"]); put("baSame", BA["cran"]["equal"]); put("baMore", word(BA["cran"]["more"])); put("baMost", word(BA["cran"]["extra, most"])); put("baRuns", BA["cran"]["runs total"][0]); put("baRunsAll", BA["cran"]["runs total"][1]); put("baAN", BA["articles"]["scripts"]); put("baASame", BA["articles"]["equal"]); put("baARuns", BA["articles"]["runs total"][0]); put("baARunsAll", BA["articles"]["runs total"][1])
assert all(BA[c]["same output"] == BA[c]["scripts"] and BA[c]["fewer"] == 0 for c in BA)
SC = RW["scripts"]
for c, n in (("cran", "C"), ("articles", "A")):
    put("lk" + n + "In", SC[c]["lookups"]["inside only"]); put("lk" + n + "Mixed", SC[c]["lookups"]["both"]); put("lk" + n + "First", SC[c]["an outside name came first"])
L = []
for k, lab in (("no lookup", "Looks up no absent name"), ("lookup", "Looks up an absent name"), ("no lookup, listed", "Lists the library"), ("lookup, listed", "Does both")):
    L.append(f"{lab} & " + " & ".join(" & ".join(num(SC[c]["partition"][k][q]) for q in ("scripts", "same", "changed", "failed", "not comparable")) for c in ("cran", "articles")) + r" \\")
tot = lambda c, q: sum(SC[c]["partition"][k][q] for k in SC[c]["partition"])  # noqa: E731
L.append(r"\midrule All & " + " & ".join(" & ".join(num(tot(c, q)) for q in ("scripts", "same", "changed", "failed", "not comparable")) for c in ("cran", "articles")) + r" \\")
(M / "tab_scripts.tex").write_text("\n".join(L) + "\n")
L = []
for k, lab in (("main", "As reported"), ("equal up to 1e-3", "Numbers equal up to $10^{-3}$"), ("no varying control", "Without units that vary by themselves"), ("first tested expression", "First tested expression of a unit only"), ("rules of the protocol", "Also a candidate by the original rules"), ("with other notations of the same system", "Other notations of a coordinate system count"), ("expression or variable, and times", "Value of the expression, variables and times count"), ("both", "Both count")):
    v = VA[k]
    L.append(f"{lab} & {v['own'][1]} & {v['inherited'][1]} & {v['packages']}" + r" \\")
(M / "tab_sensitivity.tex").write_text("\n".join(L) + "\n")
CON = [("numbers", "Numbers: other values, lost or \\code{NA}"), ("small numbers", "Numbers: differences up to $10^{-3}$"), ("model", "Fitted model or test"), ("text", "Text"), ("coordinates", "Coordinate system lost or not equal"), ("other object", "Other object")]
assert {k for k, _ in CON} == set(VR["content"])
L = [f"{lab} & " + " & ".join(f"{VR['content'][k][o][0]} & {VR['content'][k][o][1]}" for o in ("own", "inherited")) + r" \\" for k, lab in CON]
L.append(rf"\midrule All & {mn['own'][0]} & {mn['own'][1]} & {mn['inherited'][0]} & {mn['inherited'][1]} \\")
(M / "tab_content.tex").write_text("\n".join(L) + "\n")
L = []
for k, lab in (("exit status", "Exit status"), ("message naming the package", "New message that names the package"), ("other new message", "Another new line on standard error"), ("printed lines", "Printed lines differ"), ("nothing", "None of these")):
    L.append(f"{lab} & {oe['main, own'][k]} & {oe['main, inherited'][k]} & {oe['main'][k]}" + r" \\")
L.append(rf"\midrule All & {oe['main, own']['units']} & {oe['main, inherited']['units']} & {oe['main']['units']} \\")
L[-1] = L[-1].replace("All", "All", 1)
TN = OR["tests where the help page shows nothing"]
L.append(r"\addlinespace\multicolumn{4}{@{}l}{Own tests, if the help page shows none of these}\\")
for k, lab, n in (("failure", "A test fails", "Fail"), ("nothing", "Tests pass as before", "Quiet"), ("skips more tests", "More tests are skipped", "Skip"), ("no tests", "No tests", "No"), ("fails in both", "Tests fail in both libraries", "Broken")):
    x, y = TN["own"].get(k, 0), TN["inherited"].get(k, 0)
    L.append(f"\\quad {lab} & {x} & {y} & {x + y}" + r" \\"); put("orNone" + n, word(x + y))
assert sum(TN["own"].values()) + sum(TN["inherited"].values()) == oe["main"]["nothing"] and OR["nothing anywhere"]["units"] == oe["main"]["nothing"] - TN["own"].get("failure", 0) - TN["inherited"].get("failure", 0)
(M / "tab_ordinary.tex").write_text("\n".join(L) + "\n")
L, d_ = [], 0
for lab, f in (("Stable default run, complete installation", lambda b: (b["stable by default"], b["stable by default, equal"], b["stable by default, not comparable"])), ("Result of the algorithm, complete installation", lambda b: (b["comparable with complete"], b["equal to complete"], 0)), ("Result of the algorithm, all suggestions added", lambda b: (b["union"], b["union equal"], b["union not comparable"]))):
    row = []
    for c in ("cran", "articles"):
        n, same, nc = f(B[c]); d_ += n - same - nc
        row += [num(n), num(same), n - same - nc, nc]
    L.append(f"{lab} & " + " & ".join(map(str, row)) + r" \\")
assert d_ == 7, d_
(M / "tab_predictions.tex").write_text("\n".join(L) + "\n")
KL = ["same", "negligible", "cosmetic", "opaque", "extra", "value", "missing"]
mx = {(x, y): n for x, y, n in P["matrix"]}; assert {k for q in mx for k in q} <= set(KL)
L = [f"{x} & " + " & ".join(num(mx[x, y]) if (x, y) in mx else "--" for y in KL) + r" \\" for x in KL if any((x, y) in mx for y in KL)]
(M / "tab_planted.tex").write_text("\n".join(L) + "\n")
(M / "census_numbers.tex").write_text("% generated by experiments/census/macros.py; do not edit\n" + "".join(f"\\newcommand{{\\{k}}}{{{v}}}\n" for k, v in sorted(N.items())))
print(len(N), "macros")

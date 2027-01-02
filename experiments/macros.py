"""Write paper/printed_output/numbers.tex, tables and figures from results/summary.json."""
import json
import subprocess
from collections import Counter
from pathlib import Path

import os
os.environ.setdefault("SOURCE_DATE_EPOCH", "1798070400")
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

R = Path(__file__).resolve().parents[1]
M = R / "paper/printed_output"
s = json.loads((R / "results/summary.json").read_text())
N = {}
num = lambda n: f"{n:,}".replace(",", "{,}")  # noqa: E731
pct = lambda x, d=0: f"{100 * x:.{d}f}"  # noqa: E731


def put(k, v):
    assert k.isalpha() and k not in N, k
    N[k] = str(v)


g = s["generated"]
put("genN", g["n"]); put("genOracle", g["oracle_agrees"]); put("genExact", g["exact"])
put("genShadowWrong", g["shadow_wrong"]); put("genShadowFlagged", g["shadow_flagged"])
put("genShadowServed", g["n"] - g["shadow_flagged"]); put("genFlaggedEqual", g["shadow_flagged_equal"])
put("genBareWrong", g["bare_wrong"]); put("genBareSilent", g["bare_silent"])
put("genBareSilentPct", pct(g["bare_silent"] / g["n"]))
G = [json.loads(l) for l in open(R / "results/generated/test.jsonl")]
alias = [r for r in G if r["shadow_flags"] and all(p.startswith("/tmp/") for p in r["shadow_flags"])]
put("genAlias", len(alias))
put("genAliasSilent", sum(r["shadow_status"] == "ok" and r["shadow"] != r["expected"] for r in alias))
two = s["two_run_rule"]
for m in ("shadow", "bare", "dist"):
    put(f"two{m.capitalize()}", sum(v for k, v in two.items() if k.endswith(m)))
put("twoMon", sum(v for k, v in two.items() if k.endswith(("shadow", "guarded"))))  # both packings contain placeholders (D164)
hz = json.loads((R / "results/hazards.json").read_text())
import sys  # noqa: E402
sys.path.insert(0, str(Path(__file__).parent))
from kit import CASES, DEV  # noqa: E402
used = [c for c in CASES if c in s["sizes"]]
put("hzCases", sum(bool(hz[c]["found"]) for c in used))
put("tkCases", len(used)); put("tkHeld", len([c for c in used if c not in DEV])); put("tkCorpus", 21)
put("tkExcluded", 21 - len(CASES))
put("tkVersions", sum(s["versions"][c] for c in used))
loc = sum(1 for p in (R / "src/outassure").glob("*.py") for l in open(p) if l.strip())
put("tkLoc", loc); put("tkPlanTests", 400)
runs = sum(1 for p in (R / "results/runs").glob("*.jsonl") for _ in open(p))
put("tkRuns", num(runs))
names = {"continue": "Cont", "leave-one-out": "Loo", "one-to-one": "One", "reproduce": "Rep"}
for st, n in names.items():
    T = s["continue"] if st == "continue" else s["extend"][st]
    for m, v in T.items():
        for k in ("n", "served", "flagged", "failed", "silent", "masked", "cases"):
            put(f"r{n}{m.capitalize()}{k.capitalize()}", num(v[k]))
        put(f"r{n}{m.capitalize()}MaskedCases", v["masked_cases"])
        b = v["served_mean"]
        if b:
            for k in ("mean", "lo", "hi"):
                put(f"r{n}{m.capitalize()}Rate{k.capitalize()}", pct(b[k]))
for m, v in s["all"].items():
    for k in ("n", "distinct", "served", "flagged", "failed", "silent", "masked", "masked_cases", "cases"):
        put(f"rAll{m.capitalize()}{''.join(x.capitalize() for x in k.split('_'))}", num(v[k]))
put("guardExtra", s["all"]["guarded"]["flagged"] - s["all"]["dist"]["failed"])
for m, v in s["all_held"].items():
    for k in ("n", "silent", "masked", "masked_cases", "cases"):
        put(f"rHeld{m.capitalize()}{''.join(x.capitalize() for x in k.split('_'))}", num(v[k]))
put("contMin", pct(min(p["served"] for p in s["continue"]["shadow"]["per_case"].values())))
e = s["exactness"]
put("exAgree", num(e["agree"])); put("exDisagree", e["disagree"]); put("exTotal", num(e["agree"] + e["disagree"]))
p = s["predicted_continue"]
put("predN", num(p["n"]))
for k in ("mean", "lo", "hi"):
    put(f"pred{k.capitalize()}", pct(p["mean"][k]))
tr = [r for v in s["transfer"].values() for r in v]
put("trTasks", len(tr)); put("trOk", sum(r["status"] == "ok" for r in tr))
put("trOutputs", num(sum(r["n_outputs"] for r in tr))); put("trUnstable", sum(r["unstable"] for r in tr))
put("trDiffer", sum(r["n_differ"] for r in tr if r["status"] == "ok"))
put("trDifferTasks", sum(r["n_differ"] > 0 for r in tr if r["status"] == "ok"))
put("trDifferCases", len({r["case"] for r in tr if r["n_differ"] > 0 and r["status"] == "ok"}))
put("trFlagged", sum(r["n_flags"] > 0 for r in tr))
put("arDiffer", sum(r["archive_differ"] for r in tr)); put("arDifferTasks", sum(r["archive_differ"] > 0 for r in tr))
put("arDifferCases", len({r["case"] for r in tr if r["archive_differ"] > 0}))
I = s["inherit"]
tot = lambda k: sum(v.get(k, 0) for v in I.values())  # noqa: E731
put("inTasks", num(tot("tasks"))); put("inInherited", num(tot("inherited"))); put("inChanged", num(tot("changed")))
put("inNew", num(tot("new"))); put("inWrong", sum(len(v["wrong"]) for v in I.values()))
put("inUnstable", num(tot("inherited_unstable_only"))); put("inChangedEqual", num(tot("changed_equal")))
put("inCases", len(I))
from analyse import boot  # noqa: E402
b = boot({c: v.get("inherited", 0) / v["tasks"] for c, v in I.items()})
for k in ("mean", "lo", "hi"):
    put(f"inRate{k.capitalize()}", pct(b[k]))
b = boot({c: v["saved_s"] / v["total_s"] for c, v in I.items()})
for k in ("mean", "lo", "hi"):
    put(f"inSave{k.capitalize()}", pct(b[k]))
Z = s["sizes"]
import statistics as S  # noqa: E402
ratio = {c: v["bytes_shipped"] / v["bytes_full"] for c, v in Z.items()}
put("szMedian", pct(S.median(ratio.values()))); put("szMin", pct(min(ratio.values()))); put("szMax", pct(max(ratio.values())))
put("szPinnedMedian", pct(S.median(v["bytes_pinned"] / v["bytes_full"] for v in Z.values())))
fr = {c: v["files_shipped"] / v["files_full"] for c, v in Z.items()}
put("szFilesMedian", pct(S.median(fr.values())))
put("szManifestMax", f"{max(v['manifest_bytes'] for v in Z.values()) / 1e6:.1f}")
pl = {c: v["plan_ratio_mean"] for c, v in Z.items() if v["plan_ratio_mean"] is not None}
put("plMedian", pct(S.median(pl.values()))); put("plMin", pct(min(pl.values())))
put("plMulti", len([c for c in pl if Z[c]["tasks"] > 1])); put("plHelped", sum(v < 0.95 for v in pl.values()))
C = [r for v in s["complete"].values() for r in v]
put("coN", len(C)); put("coServed", sum(r["flags"] == 0 and r["status"] == "ok" and not r["n_differ"] for r in C))
put("coRounds", f"{S.median(r['rounds'] for r in C):.0f}"); put("coRoundsMax", max(r["rounds"] for r in C))
put("coAsked", f"{S.median(r['asked'] for r in C):.0f}")
cd = s["archive_order"]
put("absMin", s["absent"][0]); put("absMax", num(s["absent"][1]))
put("arReal", sum(x > 1e-9 for x in cd)); put("arMax", f"{max(cd):.2f}")
ov = R / "results/overhead.json"
if ov.exists():
    o = json.loads(ov.read_text())
    for k, v in o["macros"].items():
        put(k, v)
rz = [json.loads(l) for q in (R / "results/reprozip").glob("*.jsonl") for l in open(q)]
f, u = [r for r in rz if r["kind"] == "files"], [r for r in rz if r["kind"] == "run"]
put("rzCases", len({r["case"] for r in rz})); put("rzPacks", len(f)); put("rzRuns", len(u))
put("rzSame", sum((r["reprozip"], r["reprozip_differ"]) == (r["bare"], r["bare_differ"]) for r in u))
same = lambda r: (r["reprozip"], r["reprozip_differ"]) == (r["bare"], r["bare_differ"])  # noqa: E731
good = {r["case"] for r in u} - {r["case"] for r in u if not same(r)}
put("rzCasesSame", {6: "six"}.get(len(good), len(good))); put("rzRunsSame", sum(r["case"] in good for r in u))
own = [r for r in u if r["case"] not in good and r["package"] == r["task"]]
put("rzReplay", len(own)); put("rzReplayFail", sum(r["reprozip"] != "ok" for r in own))
put("rzExtra", max((r["n_only_reprozip"] for r in f), default=0))
# second corpus (D141)
J = json.loads((R / "results/jss/summary.json").read_text())
put("jsFrame", J["frame"]); put("jsScreened", J["screened"]); put("jsCases", J["analysed"]); put("jsVersions", J["versions"]); put("jsScripts", J["scripts"])
put("jsRuns", num(J["runs"])); put("jsNative", J["with_native"])
for k, n in (("1", "One"), ("2", "Two"), ("3", "Three"), ("4", "Four"), ("5", "Five")):
    put(f"jsEx{n}", J["excluded"].get(k, 0))
for st, n in (("reproduce", "Rep"), ("continue", "Cont"), ("extend", "Ext"), ("all", "All")):
    for m, v in J["table"][st].items():
        q = f"js{n}{m.capitalize()}"
        for k in ("n", "served", "flagged", "failed", "silent", "unjudged", "masked", "cases"):
            put(q + k.capitalize(), num(v[k]))
        put(q + "MaskedCases", v["masked_cases"])
        if v["served_mean"]:
            for k in ("mean", "lo", "hi"):
                put(q + "Rate" + k.capitalize(), pct(v["served_mean"][k]))
put("jsAgree", num(J["exact"]["agree"])); put("jsTotal", num(J["exact"]["agree"] + len(J["exact"]["disagree"])))
put("bothTotal", num(e["agree"] + e["disagree"] + J["exact"]["agree"] + len(J["exact"]["disagree"])))
put("bothCases", len(used) + J["analysed"]); put("bothRuns", num(runs + J["runs"]))
# files that may not be shipped (TK10)
Q = [json.loads(l) for f in (R / "results/restricted").glob("*.jsonl") for l in open(f)]
one = [r for r in Q if r["policy"] == "first"]
put("rsCases", len({r["case"] for r in one})); put("rsNoLic", len({r["case"] for r in one if r["no_licence"]})); put("rsTasks", len(one))
put("rsNeeded", sum(r["needed"] for r in one)); put("rsRequested", sum(r["requested"] for r in one)); put("rsNeedless", sum(r["needless"] for r in one))
put("rsDroppedMin", min(r["dropped"] for r in one)); put("rsDroppedMax", max(r["dropped"] for r in one))
put("rsOk", sum(r["status"] == "ok" and not r["n_differ"] and not r["missing"] for r in one))
al = [r for r in Q if r["policy"] == "all"]
put("rsAllNeedless", sum(r["needless"] for r in al)); put("rsRounds", sum(r["rounds"] for r in one)); put("rsAllRounds", sum(r["rounds"] for r in al))
ab = next(r for r in one if r["case"] == "airbench")
put("rsVendorGB", f"{ab['dropped_bytes'] / 1e9:.1f}"); put("rsVendorNeeded", ab["needed"]); put("rsVendorDropped", ab["dropped"])
# function-level inheritance (TK11)
FI = json.loads((R / "results/fine_inherit.json").read_text())
b = boot({c: v["saved_s"] / v["total_s"] for c, v in FI.items()})
for k in ("mean", "lo", "hi"):
    put("fiSave" + k.capitalize(), pct(b[k]))
b = boot({c: v.get("fine", 0) / v["tasks"] for c, v in FI.items()})
for k in ("mean", "lo", "hi"):
    put("fiRate" + k.capitalize(), pct(b[k]))
put("fiInherited", num(sum(v.get("fine", 0) for v in FI.values()))); put("fiWrong", sum(len(v["wrong"]) for v in FI.values()))
put("fiMax", pct(max(v["saved_s"] / v["total_s"] for v in FI.values())))
# CRAN study (D142)
from scipy.stats import beta  # noqa: E402
K = json.loads((R / "results/cran/summary.json").read_text())
Nt = json.loads((R / "results/cran/notices.json").read_text())
cp = lambda k, n: (beta.ppf(.025, k, n - k + 1), beta.ppf(.975, k + 1, n - k))  # noqa: E731
put("crFrame", num(json.loads((R / "results/cran/sample.json").read_text())["frame"])); put("crSample", K["sample"]); put("crPackages", K["packages"]); put("crExamples", num(K["examples"]))
put("crBeyond", K["reads_beyond"]); put("crBeyondPkgs", K["packages_beyond"]); put("crControls", K["controls"]); put("crControlsDiffer", K["controls_differ"])
put("crInc", K["silent_packages"]); put("crIncEx", K["silent_examples"]); put("crIncPct", pct(K["silent_packages"] / K["packages"], 1))
put("crIncLo", pct(K["silent_packages_ci"][0], 1)); put("crIncHi", pct(K["silent_packages_ci"][1], 1))
q = [o for o in Nt if not o["notice"]]
qp = {o["package"] for o in q}
put("crSil", len(qp)); put("crSilEx", len(q)); put("crSilPct", pct(len(qp) / K["packages"], 1))
lo, hi = cp(len(qp), K["packages"])
put("crSilLo", pct(lo, 1)); put("crSilHi", pct(hi, 1))
put("crFail", K["failed_packages"]); put("crFailEx", K["failed_examples"]); put("crExact", K["guarded_exact"]); put("crExactN", K["guarded_n"]); put("crIncFlagged", K["silent_flagged"])
put("crPreN", K["prefix_judged"]); put("crPreWrong", K["prefix_wrong"])
for k, n in enumerate(("Mean", "Lo", "Hi")):
    put("crPre" + n, pct(K["prefix_share"][k]))
V = json.loads((R / "results/jss/salvage.json").read_text())
put("saN", len(V)); put("saWrong", sum(bool(v["wrong"]) for v in V))
for m in ("shadow", "guarded"):
    put("sa" + m.capitalize(), pct(sum(v["lines"] / max(1, v["total"]) for v in V if v["mode"] == m) / sum(v["mode"] == m for v in V)))
PO = json.loads((R / "results/cran/pooled.json").read_text())
t = PO["total"]
put("poSample", num(t["sample"])); put("poPackages", num(t["packages"])); put("poExamples", num(t["examples"])); put("poInc", t["silent_packages"]); put("poIncEx", t["silent_examples"])
put("poIncPct", pct(t["silent_packages"] / t["packages"], 1)); put("poIncLo", pct(PO["incomplete_ci"][0], 1)); put("poIncHi", pct(PO["incomplete_ci"][1], 1))
put("poSil", t["no_notice"]); put("poSilPct", pct(t["no_notice"] / t["packages"], 1)); put("poSilLo", pct(PO["no_notice_ci"][0], 1)); put("poSilHi", pct(PO["no_notice_ci"][1], 1))
put("poFail", t["failed_packages"]); put("poFailEx", t["failed_examples"]); put("poBeyond", t["packages_beyond"]); put("poN", num(t["guarded_n"])); put("poExact", num(t["guarded_exact"]))
put("poControls", t["controls"]); put("poFlagged", num(t["flagged"])); put("poPreWrong", t["prefix_wrong"])
for i, n in enumerate(("One", "Two", "Three", "Four")):
    q = PO["samples"][i]
    put(f"poInc{n}", pct(q["silent_packages"] / q["packages"], 1)); put(f"poSil{n}", pct(q["no_notice"] / q["packages"], 1))
for k, n in (("dev", "Dev"), ("one", "One"), ("two", "Two"), ("three", "Three")):
    q = PO["islands"][k]
    put(f"is{n}Scripts", q["scripts"]); put(f"is{n}Pkgs", q["packages"]); put(f"is{n}Wrong", q["wrong"]); put(f"is{n}WrongPkgs", q["wrong_packages"])
    assert q["extended_wrong"] == q["wrong"]
    put(f"is{n}Ext", q["extended"]); put(f"is{n}ExtPkgs", q["extended_packages"]); put(f"is{n}ExtPct", pct(q["wrong"] / q["extended"], 1)); put(f"is{n}ExtPkgsPct", pct(q["wrong_packages"] / q["extended_packages"], 1))
    put(f"is{n}Pre", pct(q["prefix"])); put(f"is{n}Isl", pct(q["islands"])); put(f"is{n}Same", pct(q["same"])); put(f"is{n}Gain", pct(q["gain"][0])); put(f"is{n}GainLo", pct(q["gain"][1])); put(f"is{n}GainHi", pct(q["gain"][2]))
put("preAllPooled", num(len(V) + t["flagged"]))
put("allPooled", num(e["agree"] + e["disagree"] + J["exact"]["agree"] + len(J["exact"]["disagree"]) + t["guarded_n"]))
put("allTotal", num(e["agree"] + e["disagree"] + J["exact"]["agree"] + len(J["exact"]["disagree"]) + K["guarded_n"]))
put("preAll", num(len(V) + K["prefix_judged"]))
# final paper (D144)
AU = json.loads((R / "results/islands/audit.json").read_text()); AB = json.loads((R / "results/islands/ablation.json").read_text()); cf_ = R / "results/islands/cost.json"; CO = json.loads(cf_.read_text()) if cf_.exists() else {"rows": [], "monitored": [0, 0, 0], "stepwise": [0, 0, 0]}
gl = [json.loads(l)["guarded"] for d_ in ("", "skip400", "skip800", "skip1200") for l in open(R / "results/cran" / d_ / "rows.jsonl") if json.loads(l).get("guarded", {}).get("n_flags")]
inf = sum(bool(x["certified_lines"]) for x in gl) + sum(v["lines"] > 0 for v in V)
assert len(gl) == t["flagged"]
put("prInf", inf); put("prEmpty", len(V) + len(gl) - inf)
sh = [json.loads((R / "results/cran" / d_ / "summary.json").read_text())["prefix_share"][0] for d_ in ("", "skip400", "skip800", "skip1200")]
put("prShareMin", pct(min(sh))); put("prShareMax", pct(max(sh)))
put("poBeyondPct", pct(t["packages_beyond"] / t["packages"], 1)); put("poFailPct", pct(t["failed_packages"] / t["packages"], 1)); put("poIncOneIn", f"{t['packages'] / t['silent_packages']:.0f}")
put("takN", num(e["agree"] + e["disagree"] + J["exact"]["agree"] + len(J["exact"]["disagree"])))
q3 = PO["islands"]["three"]
put("isThreeReach", pct(q3["islands"] / q3["same"])); put("isThreePreReach", pct(q3["prefix"] / q3["same"]))
t3 = [r for r in map(json.loads, open(R / "results/islands/test3.jsonl")) if r["judged"] and r["lines"]]
put("isThreeCertScripts", sum(r["ok_lines"] > 0 for r in t3)); put("isThreeIslLine", pct(sum(r["ok_lines"] for r in t3) / sum(r["lines"] for r in t3))); put("isThreePreLine", pct(sum(r["prefix_lines"] for r in t3) / sum(r["lines"] for r in t3)))
put("auCertOut", AU["certified_output"]); assert AU["wrong"] == 1 and AU["unjudged"] == 0
av = {x["name"]: x for x in AB["variants"]}
put("abScripts", AB["scripts"]); put("abPackages", AB["packages"])
for k_, n_ in (("variables", "Var"), ("+ callers of such methods (final)", "Fin"), ("+ any printing after an absent method (strict)", "Str"), ("prefix", "Pre")):
    put(f"ab{n_}Cov", pct(av[k_]["coverage"])); put(f"ab{n_}Wrong", av[k_]["wrong_scripts"])
put("abUnch", pct(av["unchanged"]["coverage"]))
put("mcMs", f"{AU['ms_median']:.0f}"); put("mcN", len(CO["rows"]))
for k_, n_ in (("monitored", "Mon"), ("stepwise", "Step")):
    for x_, s_ in zip(CO[k_], ("", "Lo", "Hi")):
        put(f"mc{n_}{s_}", f"{x_:.2f}")
GU = json.loads((R / "results/cran/guards.json").read_text())
put("guScripts", GU["scripts"]); put("guGuarded", GU["guarded"])
# revision D149: audit records
from scipy.stats import beta as _beta  # noqa: E402


def cpi(k, n):
    return (0. if k == 0 else _beta.ppf(.025, k, n - k + 1), 1. if k == n else _beta.ppf(.975, k + 1, n - k))


AD = R / "results/audit149"
import glob as _g  # noqa: E402
s_rz = int(N["rzCases"])
rowsc = [dict(json.loads(l), s=s_) for d_, s_ in (("", "A"), ("skip400", "B"), ("skip800", "C"), ("skip1200", "D")) for l in open(R / "results/cran" / d_ / "rows.jsonl")]
usedc = [r for r in rowsc if r["used"]]
okp = {r["package"] for r in usedc}
bad_ = {}
for r in rowsc:
    if r["package"] not in okp:
        bad_.setdefault(r["package"], set()).add(r["complete"])
put("exInst", sum(v == {"not installed"} for v in bad_.values())); put("exNone", sum(v == {"no examples"} for v in bad_.values())); put("exFail", sum(not v & {"not installed", "no examples"} for v in bad_.values()))
assert len(bad_) == t["sample"] - t["packages"] if "sample" in t else True
put("poRequesting", num(sum(r["beyond"] > 0 for r in usedc)))
alt_ = lambda r: r.get("default", {}).get("status") == "ok" and bool(r["default"].get("n_differ"))  # noqa: E731
err_ = lambda r: r.get("default", {}).get("status") not in (None, "ok")  # noqa: E731
AP, EP = {r["package"] for r in usedc if alt_(r)}, {r["package"] for r in usedc if err_(r)}
assert len(AP) == t["silent_packages"] and len(EP) == t["failed_packages"]
put("altErrPk", len(AP & EP)); put("altScripts", sum(map(alt_, usedc)))
sm = PO["samples"]
rate = lambda k: [q["%s" % k] / q["packages"] for q in (sm.values() if isinstance(sm, dict) else sm)]  # noqa: E731
put("poIncMin", pct(min(rate("silent_packages")), 1)); put("poIncMax", pct(max(rate("silent_packages")), 1)); put("poSilMin", pct(min(rate("no_notice")), 1)); put("poSilMax", pct(max(rate("no_notice")), 1))
smp = {p: r["s"] for r in usedc for p in [r["package"]]}
non_ = {o["package"] for d_ in ("", "skip400", "skip800", "skip1200") for o in json.loads((R / "results/cran" / d_ / "notices.json").read_text()) if not o["notice"]}
bs, bn = sum(smp[p] != "A" for p in non_), sum(s_ != "A" for s_ in smp.values())
put("bcdSil", bs); put("bcdN", num(bn)); put("bcdPct", pct(bs / bn, 1)); put("bcdLo", pct(cpi(bs, bn)[0], 1)); put("bcdHi", pct(cpi(bs, bn)[1], 1))
un = [json.loads(l) for l in open(AD / "unscreened.jsonl")]
assert len(un) == sum("default" not in r for r in usedc)
put("unN", num(len(un))); assert all(r["status"] == "ok" for r in un) and sum(bool(r["n_differ"]) for r in un) == 3, "the text says so"; put("unAlt", sum(bool(r["n_differ"]) for r in un)); put("unNone", sum(r["status"] == "ok" and r["n_differ"] is None for r in un))
put("aliasRuns", 93)
put("prJss", len(V)); put("allRefused", num(t["flagged"] + s["all"]["shadow"]["flagged"] + s["all"]["guarded"]["flagged"] + len(V)))
PX, PJ = json.loads((AD / "prefix.json").read_text()), json.loads((AD / "prefix_jss.json").read_text())
assert PJ["same_as_recorded"] and PX["all"]["nonempty_with_echo"] + PJ["nonempty_with_echo"] == inf
put("prOutCran", PX["all"]["nonempty_without_echo"]); put("prOutR", PJ["nonempty_without_echo"]); put("prOut", PX["all"]["nonempty_without_echo"] + PJ["nonempty_without_echo"])
m_ = PX["matched"]
put("dtN", PX["steps"]["with_code_that_example_skips"]); put("refErrN", PX["steps"]["reference_step_errors"]); assert PX["steps"]["scripts_with_output"] == AB["scripts"]
put("maN", m_["scripts"]); put("maEcho", pct(m_["event_prefix_with_echo"]["mean"])); put("maNo", pct(m_["event_prefix_without_echo"]["mean"])); put("maStep", pct(m_["completed_steps_without_echo"]["mean"]))
Y = json.loads((AD / "yield.json").read_text())
for s_, n_ in (("B", "yon"), ("C", "ytw"), ("D", "yth")):
    y = Y[s_]; q = PO["islands"][{"B": "one", "C": "two", "D": "three"}[s_]]
    assert y["records_reproduced"] == y["scripts"] == q["scripts"] and abs(y["issued"][0] - q["islands"]) < 1e-9 and abs(y["observation"][0] - q["prefix"]) < 1e-9, (s_, y["records_reproduced"])
    put(n_ + "N", y["scripts"]); put(n_ + "Pk", y["packages"]); put(n_ + "W", q["wrong"]); put(n_ + "WPk", q["wrong_packages"]); put(n_ + "Any", y["scripts_any"]); put(n_ + "Ext", y["scripts_extended"]); put(n_ + "ExtPk", q["extended_packages"])
    put(n_ + "Obs", pct(y["observation"][0])); put(n_ + "ObsD", pct(y["observation"][0], 1)); put(n_ + "IssD", pct(y["issued"][0], 1)); put(n_ + "Iss", pct(y["issued"][0])); put(n_ + "Cor", pct(y["correct"][0], 1)); put(n_ + "Err", pct(y["erroneous"][0], 1)); put(n_ + "ErrLines", num(y["erroneous_lines"]))
    for k_, m2 in (("gain_issued", "Gain"), ("gain_correct", "GainCor")):
        for x_, z_ in zip(y[k_], ("", "Lo", "Hi")):
            put(n_ + m2 + z_, pct(x_, 1))
    put(n_ + "PoolIss", pct(y["pooled"]["issued"] / y["pooled"]["lines"])); put(n_ + "PoolObs", pct(y["pooled"]["observation"] / y["pooled"]["lines"]))
    lo_, hi_ = cpi(q["wrong_packages"], q["extended_packages"]); put(n_ + "CpLo", pct(lo_, 1)); put(n_ + "CpHi", pct(hi_, 1))
VR = json.loads((AD / "variants.json").read_text())
assert VR["nested"] and VR["scripts"] == AB["scripts"]
vv = {v["name"]: v for v in VR["variants"]}
for k_, n_ in (("observation", "Obs"), ("strict", "Str"), ("final", "Fin"), ("variables", "Var"), ("base only", "Bas")):
    put(f"va{n_}Iss", pct(vv[k_]["issued"][0], 1 if n_ in ("Obs", "Bas", "Str") else 0)); put(f"va{n_}Cor", pct(vv[k_]["correct"][0])); put(f"va{n_}W", vv[k_]["wrong_scripts"])
put("vaMetIss", pct(vv["+ methods"]["issued"][0])); put("vaMetW", vv["+ methods"]["wrong_scripts"])
put("vaStrGain", pct(vv["strict"]["issued"][0] - vv["observation"]["issued"][0], 1))
P2 = json.loads((AD / "pass2.json").read_text())
for k_, n_ in (("omission", "Om"), ("text", "Tx"), ("numbers", "Nu"), ("elapsed time", "Ti")):
    put("kd" + n_, P2["kinds"]["scripts"][k_]); put("kdSil" + n_, P2["kinds"]["without_notice"].get(k_, 0))
assert sum(P2["kinds"]["scripts"].values()) == sum(map(alt_, usedc)) and P2["kinds"]["scripts"]["elapsed time"] == 1
uf_ = P2["unfiltered"]
put("ufPk", uf_["packages_default_differs"]); put("ufRef", uf_["packages_second_reference_differs"]); put("ufFil", len({r["package"] for r in usedc if alt_(r) and r["beyond"]}))
for s_ in "ABCD":
    c_ = P2["unfiltered_certificates"][s_]; put("uc" + s_, c_["certified_step_differs_from_first_reference"]); put("ur" + s_, c_["same_steps_differ_between_two_references"])
put("ovD", num(P2["overlap"]["dependencies"]["D"])); put("ovShared", num(P2["overlap"]["D_shared_with_ABC"])); put("ovPkg", P2["overlap"]["D_sampled_packages_used_as_dependency_before"]); assert P2["overlap"]["sampled_packages_disjoint"]
bv = PJ["by_variant"]
put("vrTrPre", bv["shadow"][1]); put("vrTrOut", bv["shadow"][2]); put("vrWhPre", bv["guarded"][1]); put("vrWhOut", bv["guarded"][2]); put("vrCrPre", PX["all"]["nonempty_with_echo"])
jx = {(r["case"], r["exp"]) for x in _g.glob(str(R / "results/jss/rows/*.jsonl")) if "v087" not in x for l in open(x) for r in [json.loads(l)] if r["mode"] in ("shadow", "guarded") and r.get("status")}
sc_ = {k for k in jx if k[1].startswith("script:")}
assert len({c for c, _ in jx}) == 20 and len(jx) - len(sc_) == 5 * 20
put("pyRefAll", num(s["all"]["shadow"]["flagged"] + s["all"]["guarded"]["flagged"])); put("rExp", len(jx)); put("rScr", len(sc_)); put("pyExp", sum(z["tasks"] for z in s["sizes"].values())); put("rzCasesW", {7: "seven"}[s_rz])
BN = json.loads((AD / "boundary.json").read_text()); assert all(r["as_expected"] for r in BN["cases"])
put("bnCases", BN["n"])
WI = json.loads((AD / "witness.json").read_text())
put("unstScripts", sum(y["scripts_with_unstable"] for y in Y.values())); put("ythStepsOut", Y["D"]["certified_steps_with_output"]); put("ythStepsPre", Y["D"]["prefix_steps_with_output"]); put("ythStepsCond", Y["D"]["certified_steps_with_output"] - Y["D"]["prefix_steps_with_output"])
put("causeAll", len(WI)); put("causeRead", sum(r["missed"] == "read" for r in json.loads((AD / "causes.json").read_text())))
st_ = lambda fs, f: [r for x in fs for l in open(x) for r in [json.loads(l)] if r["mode"] == "shadow" and f(r)]  # noqa: E731
py_ = st_([x for d_ in ("continue", "extend") for x in _g.glob(str(R / f"results/{d_}/*.jsonl"))], lambda r: r.get("flags"))
rr_ = st_([x for x in _g.glob(str(R / "results/jss/rows/*.jsonl")) if "v087" not in x], lambda r: r.get("n_flags"))
put("pyRefErr", sum(r["status"] == "error" for r in py_)); put("pyRefOk", sum(r["status"] == "ok" for r in py_)); put("rRefErr", sum(r["status"] == "error" for r in rr_)); put("rRefOk", sum(r["status"] == "ok" for r in rr_)); put("rRefAlt", sum(r["status"] == "ok" and bool(r["n_differ"]) for r in rr_))
# D152: runner check, accounting, conservative coverage, rules on sample D, dropped accesses
A2 = json.loads((R / "results/audit152/summary.json").read_text()); DR = json.loads((R / "results/audit152/dropped.json").read_text())
ru, rd = A2["all"]["runner"], A2["D"]["runner"]
assert ru["same_steps"] == AB["scripts"] and ru["raw_records_other_verdict"] == 0 and ru["length_varies_raw"] == 0 and ru["differ"]["refusals"] == 0, "the text says so"
put("rcElig", ru["eligible"]); put("rcAgree", ru["agree"]); put("rcOther", ru["eligible"] - ru["agree"]); put("rcDay", ru["same_day"]["agree"]); put("rcDayOther", ru["same_day"]["eligible"] - ru["same_day"]["agree"])
put("rcEligD", rd["eligible"]); put("rcAgreeD", rd["agree"]); put("rcIssD", pct(rd["agreeing"]["issued"][0], 1)); put("rcObsD", pct(rd["agreeing"]["completed"][0], 1)); put("rcMoreFalse", ru["false_against_bare"] - len(WI)); put("rcMoreFalseD", rd["false_against_bare"] - 1)
pl_ = ru["plain"]; put("plEq", pl_["equal"]); put("plBreak", pl_["line breaks"]); put("plRest", ru["plain_eligible"] - pl_["equal"] - pl_["line breaks"]); assert pl_["lines"] == 4 and pl_["stops at an error"] == 1 and pl_["number"] == 3
for s_, n_ in (("B", "B"), ("C", "C"), ("D", "D")):
    c_, k_ = A2[s_]["accounting"]["recorded"], A2[s_]["conservative"]
    assert c_["issued"] and c_["steps_length_varies"] == 0 and all(A2[s_]["accounting"][h]["false_scripts"] == c_["false_scripts"] for h in ("three", "eight"))
    put("ac" + n_ + "Open", c_["open_lines"]); put("cs" + n_, pct(k_["recorded"]["certified"][0], 1)); put("cs" + n_ + "Pre", pct(k_["recorded"]["completed"][0], 1))
    for x_, z_ in zip(k_["recorded"]["gain"], ("", "Lo", "Hi")):
        put("cs" + n_ + "Gain" + z_, pct(x_, 1))
    put("cs" + n_ + "Eight", pct(k_["eight"]["certified"][0], 1))
put("acDIss", num(A2["D"]["accounting"]["recorded"]["issued"])); put("acDPart", A2["D"]["accounting"]["recorded"]["steps_partial"]); put("csDGainEight", pct(A2["D"]["conservative"]["eight"]["gain"][0], 1))
rw = A2["D"]["raw"]; assert rw["both"] == rw["references"] == rw["certificate"] - 1
ur = A2["D"]["rules"]; put("ruStrD", pct(ur["strict"]["mean"][0], 1)); put("ruStrDPk", ur["strict"]["gain_packages"]); put("ruEvD", pct(ur["event prefix"]["mean"][0], 1)); assert ur["union"]["mean"] == ur["frozen"]["mean"] and ur["base"]["gain_scripts"] == 0
put("ruUniAll", pct(A2["all"]["rules"]["union"]["mean"][0], 1)); put("ruFroAll", pct(A2["all"]["rules"]["frozen"]["mean"][0], 1))
DL = json.loads((R / "results/audit152/delayed.json").read_text()); assert DL["ordinary"] == DL["uninspected"] != DL["inspected"], "the text says so"
assert DR["all"]["steps_lost"] == 1 and DR["all"]["scripts_with_dropped_access"] == 1 and abs(DR["D"]["coverage_old"] - Y["D"]["issued"][0]) < 1e-9
put("ythReach", pct(Y["D"]["gain_correct"][0] / (Y["D"]["unchanged"][0] - Y["D"]["observation"][0]))); put("ythUnch", pct(Y["D"]["unchanged"][0], 1)); put("ythAnyPkPct", pct(PO["islands"]["three"]["extended_packages"] / Y["D"]["packages"])); put("ythExtPct", pct(Y["D"]["scripts_extended"] / Y["D"]["scripts"]))
pr_ = [json.loads(l) for l in open(AD / "prefix_rows.jsonl")]
no_ = sum(bool(r["step_lines"]) and not r["ref_noecho"] for r in pr_); put("maOnlyEcho", no_); put("maBoth", no_ + PX["steps"]["with_code_that_example_skips"] - (AB["scripts"] - m_["scripts"])); put("maOut", AB["scripts"] - m_["scripts"])
put("poIncNoTime", t["silent_packages"] - 1); put("poIncNoTimePct", pct((t["silent_packages"] - 1) / t["packages"], 1)); put("poSilNoTime", t["no_notice"] - 1); put("bcdSilNoTime", bs - 1); assert "bmstdr" in non_
# Failure table and example outputs, from the case records.
causes_ = Counter((r["sample"], r["missed"]) for r in json.loads((AD / "causes.json").read_text()))
put("causeDev", AU["wrong"])
put("causeMethods", causes_["C", "read"])
put("causeAttach", causes_["C", "change"])
put("causeClass", causes_["D", "read"])
assert Counter((r["sample"], r["missed"]) for r in json.loads((AD / "causes.json").read_text())) == {("B", "read"): 8, ("C", "read"): 3, ("C", "change"): 1, ("D", "read"): 1}, "Table 7"
put("causeTemp", sum("temporary directory" in r["witness"] for r in json.loads((AD / "causes.json").read_text())))
pp_ = [r["plain"] for r in CO["rows"]]; put("mcPlain", f"{CO['plain_s']:.2f}"); put("mcPlainLo", f"{min(pp_):.1f}"); put("mcPlainHi", f"{max(pp_):.1f}")
# D153: origin of the gain, covered scripts, flowR as read bound, scripts written against the rules.  All from per-script records.
A3 = R / "results/audit153"
ST = [json.loads(l) for l in open(A3 / "steps.jsonl")]
FR = {(r["package"], r["topic"]): r["certified"] for r in map(json.loads, open(A3 / "flowr.jsonl"))}
assert len(ST) == len(FR) == AB["scripts"]
# Retain the archived first-reference text comparison separately. For the
# cross-corpus benchmark count steps with no difference flag, including
# steps with unstable reference output. This does not establish equality.
for sample_ in "BCD":
    subset_ = [r for r in ST if r["sample"] == sample_]
    freq_ = Counter(r["package"] for r in subset_)
    rate_ = sum(sum(n for i, n in enumerate(r["reference"], 1) if i not in r["differs"]) /
                sum(r["reference"]) / freq_[r["package"]] for r in subset_) / len(freq_)
    put("unflagged" + sample_, pct(rate_, 1))
    put("exactText" + sample_, pct(Y[sample_]["unchanged"][0], 1))
    if sample_ == "D":
        put("matchedReach", pct(Y["D"]["gain_correct"][0] / (rate_ - Y["D"]["observation"][0])))
dflt = {(r["package"], r["topic"]): "fails" if err_(r) else "altered" if alt_(r) else "same" for r in usedc if "default" in r}
first_no = lambda c: c.index("0") if "0" in c else len(c)  # noqa: E731
lines_ = lambda r, c: sum(n for n, x in zip(r["reference"], c) if x == "1")  # noqa: E731
base_ = lambda r: sum(r["reference"][:first_no(r["certified"])])  # noqa: E731
false_ = lambda r, c: any(c[i - 1] == "1" for i in r["differs"])  # noqa: E731


import recovery  # noqa: E402
RV = recovery.summary()
assert json.loads(json.dumps(RV)) == json.loads((R / "results/audit154/summary.json").read_text())
grp = {(r["package"], r["topic"]): r["group"] for r in recovery.load()[0]}


def origin(s):
    """Points of the mean over packages, by outcome of the default run and by place of the refusals."""
    q = [r for r in ST if r["sample"] == s]
    n, out = Counter(r["package"] for r in q), {}
    for r in q:
        w, c = 100 / sum(r["reference"]) / n[r["package"]] / len(n), r["certified"]
        for k in ("all", dflt[r["package"], r["topic"]], grp[r["package"], r["topic"]], "attach" if r["refused"] == [1] else "later"):
            d = out.setdefault(k, Counter())
            g = lines_(r, c) - base_(r)
            d.update(n=1, gain=g * w, ext=g > 0, false=false_(r, c))
    return out


OG = {s_: origin(s_) for s_ in "BCD"}
for s_, k_, n_ in (("B", "one", "yon"), ("C", "two", "ytw"), ("D", "three", "yth")):
    o, q = OG[s_], PO["islands"][k_]
    assert abs(o["all"]["gain"] - 100 * q["gain"][0]) < 1e-9 and o["all"]["false"] == q["wrong"] and o["all"]["ext"] == q["extended"] and sum(o[k]["n"] for k in ("altered", "fails", "same")) == q["scripts"], s_
assert sum(OG[s_]["fails"]["false"] for s_ in "BCD") == 12, "the text says so"
o = OG["D"]
for k_, n_ in (("altered", "Alt"), ("fails", "Err"), ("same", "Same"), ("attach", "Att")):
    put("og" + n_, f"{o[k_]['gain']:.1f}"); put("og" + n_ + "N", o[k_]["n"]); put("og" + n_ + "Ext", o[k_]["ext"])
assert o["altered"]["ext"] == o["altered"]["false"] == 1, "the text says so"
L = [r"\setlength{\tabcolsep}{3.2pt}\begin{tabular}{@{}l*{6}{r}*{3}{>{\raggedleft\arraybackslash}p{5mm}}@{}}", r"\toprule", r" & \multicolumn{3}{c}{Scripts} & \multicolumn{3}{c}{Contribution to} & \multicolumn{3}{c}{Scripts with a} \\", r" & & & & \multicolumn{3}{c}{gain (points)} & \multicolumn{3}{c}{false certificate} \\", r"Test & 1 & 2 & 3 & 1 & 2 & 3 & 1 & 2 & 3 \\", r"\midrule"]
for k_, lab in (("altered", "Normal exit, altered"), ("fails", "Error"), ("same", "Unaltered"), ("mixed", "Partly changed"), ("all changed", "All changed"), ("equal", "Equal"), ("all", "All"), ("attach", "Only at attachment")):
    c_ = [OG[s_][k_] for s_ in "BCD"]
    L += {"altered": [r"\multicolumn{10}{@{}l}{\emph{Default run}} \\"], "mixed": [r"\addlinespace", r"\multicolumn{10}{@{}l}{\emph{Monitored output compared with the reference}} \\"], "all": [r"\addlinespace"], "attach": [r"\addlinespace"]}.get(k_, [])
    L.append(" & ".join([lab, *(str(d["n"]) for d in c_), *(f"{d['gain']:.1f}" for d in c_), *(str(d["false"]) for d in c_)]) + r" \\")
(M / "tab_origin.tex").write_text("\n".join(L) + "\n\\bottomrule\n\\end{tabular}\n")
# what a user can see: scripts that end normally by default, every line that the monitored run prints is certified
nor = [r for r in ST if r["sample"] in "BCD" and dflt[r["package"], r["topic"]] != "fails"]
cov = [r for r in nor if any(r["monitored"]) and all(c == "1" for m, c in zip(r["monitored"], r["certified"]) if m)]
al_ = lambda q: [r for r in q if dflt[r["package"], r["topic"]] == "altered"]  # noqa: E731
wr_ = [r for r in al_(cov) if false_(r, r["certified"])]
for r in al_(cov):
    if r not in wr_:
        assert r["differs"] and all(r["certified"][i - 1] == "0" and not r["monitored"][i - 1] and r["reference"][i - 1] for i in r["differs"]), "only missing lines, in steps on which the analysis abstains"
assert len(wr_) == 1
put("cvN", len(nor)); put("cvAlt", len(al_(nor))); put("cvAltPct", pct(len(al_(nor)) / len(nor))); put("cvCov", len(cov)); put("cvCovAlt", len(al_(cov))); put("cvOmit", len(al_(cov)) - 1)
put("cvCovPct", pct(len(al_(cov)) / len(cov), 1)); cv = RV["covered"]
assert [cv["all"][k] for k in ("scripts", "altered", "covered", "covered_altered")] == [len(nor), len(al_(nor)), len(cov), len(al_(cov))]
put("cvLo", f"{cv['ci'][0]:.1f}"); put("cvHi", f"{cv['ci'][1]:.1f}"); put("cvCovThree", cv["D"]["covered"]); put("cvCovAltThree", cv["D"]["covered_altered"]); put("cvSil", cv["all"]["silent"]); put("cvSilAlt", cv["all"]["silent_altered"])


def rule(s, f):
    """Coverage, pooled share and errors of a rule; f gives the certified steps of a script."""
    q = [r for r in ST if r["sample"] == s]
    per = {}
    for r in q:
        per.setdefault(r["package"], []).append((lines_(r, f(r)) / sum(r["reference"]), lines_(r, r["certified"]) / sum(r["reference"])))
    v = np.array([np.mean(x, 0) for x in per.values()])
    d = (v[:, 1] - v[:, 0])[np.random.default_rng(153).integers(0, len(v), (10000, len(v)))].mean(1)
    g = [r for r in q if lines_(r, f(r)) > base_(r)]
    return {"mean": v[:, 0].mean(), "pooled": sum(lines_(r, f(r)) for r in q) / sum(sum(r["reference"]) for r in q), "ext": len(g), "extp": len({r["package"] for r in g}), "false": sum(false_(r, f(r)) for r in q),
            "diff": (v[:, 1] - v[:, 0]).mean(), "lo": np.quantile(d, .025), "hi": np.quantile(d, .975)}


FL = {s_: rule(s_, lambda r: FR[r["package"], r["topic"]]) for s_ in "BCD"}
assert all(FL[s_]["lo"] < 0 < FL[s_]["hi"] and FL[s_]["diff"] > 0 and FL[s_]["false"] > OG[s_]["all"]["false"] for s_ in "BCD"), "the text says so"
for s_ in "BCD":
    put("fl" + s_, pct(FL[s_]["mean"], 1)); put("fl" + s_ + "W", FL[s_]["false"])
    put("fl" + s_ + "Diff", pct(FL[s_]["diff"], 1)); put("fl" + s_ + "Lo", pct(FL[s_]["lo"], 1).replace("-", "$-$")); put("fl" + s_ + "Hi", pct(FL[s_]["hi"], 1))
assert RV["flowr_overlap"]["D"]["frozen"] == RV["flowr_overlap"]["D"]["flowr"] == FL["D"]["extp"], "the text says each"
put("flBoth", RV["flowr_overlap"]["D"]["both"])
Z2 = A2["D"]["rules"]
NE = RV["recovery"]["D"]["not equal"]
assert Z2["base"]["gain_scripts"] == 0  # this rule certifies nothing beyond the baseline on sample D, hence recovers nothing
AG = json.loads((A3 / "adversarial.json").read_text()); ID = json.loads((A3 / "idioms.json").read_text())
assert all(c["as_recorded"] for k in ("against", "controls", "prefix") for c in AG[k]) and AG["session"]["certified"] and not AG["session"]["equal"]
put("agN", len(AG["against"])); put("agFalse", sum("x" in c["status"] for c in AG["against"])); put("cdSteps", num(sum(r["conditional"] for r in ST))); assert not any(r["lists_loaded"] for r in ST), "the text says so"
FA = json.loads((A3 / "flowr_against.json").read_text()); assert [c["ours"] for c in FA] == [c["status"] for c in AG["against"]]; put("flSteps", num(sum(len(r["certified"]) for r in ST))); put("agFlowr", sum("x" in c["flowr"] for c in FA)); assert all("x" in c["ours"] for c in FA if "x" in c["flowr"]), "the text says so"
put("idN", ID["parsed"]); put("idScreened", ID["screened"]); put("idSess", len(ID["articles"]["sessionInfo"])); put("idForm", len(ID["articles"]["stored formula"]))
# D154: partial recovery, lines a user receives, incomplete references
o3, m3, x3 = RV["recovery"]["D"]["not equal"], RV["recovery"]["D"]["mixed"], RV["recovery"]["D"]["mixed, normal exit"]
put("prDiff", o3["scripts"]); put("prMix", m3["scripts"]); put("prOpp", o3["with_opportunity"]); put("prRec", o3["frozen"]["recovered_scripts"]); put("prRecPk", o3["frozen"]["recovered_packages"]); put("prStr", o3["strict"]["recovered_scripts"]); put("prFlo", o3["flowr"]["recovered_scripts"])
put("prPts", f"{o3['frozen']['recovered_points']:.1f}"); put("prOppPts", f"{o3['opportunity_points']:.1f}"); put("prNorm", x3["with_opportunity"]); assert x3["frozen"]["recovered_scripts"] == 0 and m3["frozen"]["false_scripts"] == 0, "the text says so"
for k_, n_ in (("scripts", "prAllDiff"), ("with_opportunity", "prAllOpp")):
    put(n_, sum(RV["recovery"][s_]["not equal"][k_] for s_ in "BCD"))
for k_, n_ in (("frozen", "prAllRec"), ("strict", "prAllStr"), ("flowr", "prAllFlo")):
    put(n_, sum(RV["recovery"][s_]["not equal"][k_]["recovered_scripts"] for s_ in "BCD"))
xa_ = [RV["recovery"][s_]["mixed, normal exit"] for s_ in "BCD"]; put("prAllNorm", sum(x["with_opportunity"] for x in xa_)); put("prAllNormRec", sum(x["frozen"]["recovered_scripts"] for x in xa_))
al_ = {(r["sample"], r["package"]) for r in recovery.load()[0] if r["sample"] != "A" and r["group"] == "mixed" and r["default"] == "altered" and any(r["certified"][i] == "1" for i in r["open"])}
assert al_ == {("C", "nofrills"), ("C", "ergmito")}, "the text says so"
rc_ = RV["received"]
put("rlLines", num(rc_["D"]["frozen"]["lines"])); put("rlCert", num(rc_["D"]["frozen"]["certified"])); put("rlFalse", num(rc_["D"]["frozen"]["false"])); put("rlShare", pct(rc_["D"]["frozen"]["false_share"])); put("rlMean", f"{rc_['D']['frozen']['mean_certified']:.0f}"); put("rlMeanFalse", f"{rc_['D']['frozen']['mean_false']:.1f}")
put("rlFalseOne", rc_["B"]["frozen"]["false"]); put("rlCertOne", num(rc_["B"]["frozen"]["certified"])); put("rlCertTwo", num(rc_["C"]["frozen"]["certified"])); assert rc_["C"]["frozen"]["false"] == 0, "the text says so"
fs_ = json.loads((R / "results/audit154/false_steps.json").read_text())
assert [(q["sample"], q["package"], q["topic"], q["step"], q["monitored"], q["reference"]) for q in fs_] == [(r["sample"], r["package"], r["topic"], i, r["monitored"][i - 1], r["reference"][i - 1]) for r in ST if r["sample"] != "A" for i in r["differs"] if r["certified"][i - 1] == "1"]
e_ = [q for q in fs_ if q["monitored_error"]]; v_ = [q for q in fs_ if not q["monitored_error"] and q["sample"] != "D"]
assert all(q["sample"] in "BC" and q["monitored"] == 0 and not q["reference_error"] for q in e_) and all(q["sample"] == "B" and not q["reference_error"] for q in v_) and len(fs_) == len(e_) + len(v_) + 1, "the text says so"
put("rlQuiet", len(e_)); put("rlQuietOf", len(e_) + len(v_)); put("rlQuietRef", sum(q["reference"] > 0 for q in e_)); put("rlPlain", len(v_)); put("rlPlainScr", len({(q["package"], q["topic"]) for q in v_}))
ir, id_ = RV["incomplete"], RV["without_incomplete"]
assert ir["packages"] == len({r["package"] for r in usedc if r.get("missing_suggests")})
put("irReq", ir["requesting"]); put("irAlt", ir["altered"]); put("irSil", ir["no_message"]); put("irOne", id_["B"]["dropped_packages"]); put("irTwo", id_["C"]["dropped_packages"]); put("irThree", id_["D"]["dropped_packages"])
put("irAltPct", pct(ir["complete_altered"] / ir["complete_packages"], 1)); put("irSilPct", pct(ir["complete_no_message"] / ir["complete_packages"], 1))
ic = id_["D"]["complete"]; put("irCov", f"{ic['coverage']:.1f}"); put("irGain", f"{ic['gain']:.1f}"); put("irLo", f"{ic['gain_ci'][0]:.1f}"); put("irHi", f"{ic['gain_ci'][1]:.1f}")
assert all(id_[s_]["complete"]["false_scripts"] == id_[s_]["all"]["false_scripts"] for s_ in "BCD"), "the text says so"
put("cdOut", sum(r["certified"][i] == "1" and bool(r["reference"][i] or r["monitored"][i]) for r in ST for i in range(min(r["refused"]) - 1, len(r["certified"]))))
EN = {e["id"] for e in map(json.loads, open(R / "results/jss/enrol.jsonl")) if e["enrolled"]}
put("idSessProj", len(EN & set(ID["articles"]["sessionInfo"]))); put("idFormProj", len(EN & set(ID["articles"]["stored formula"])))
ms_ = {r["package"] for r in usedc if r.get("missing_suggests")}; put("misPk", len(ms_))
# what the altered scripts without a message do (D155 A3)
g1_ = json.loads((R / "results/cran/guards155.json").read_text()); g2_ = json.loads((R / "results/cran/guards155_manual.json").read_text())["scripts"]
kd_ = {x["script"]: "time" if x["script"].startswith("bmstdr::") else {"examplesIf": "if", "skips": "skip"}.get(g2_[x["script"]]["kind"], "fun") if x["script"] in g2_ else "else" if x["with_else"] else "if" if x["examplesIf"] else "skip" for x in g1_["rows"]}
gp_ = lambda k: {s.split("::")[0] for s, v in kd_.items() if v == k}  # noqa: E731
assert len(kd_) == int(N["guScripts"]) and len({s.split("::")[0] for s in kd_}) == int(N["poSil"]) and gp_("else") == {"wsyn"} and sum(v == "time" for v in kd_.values()) == 1, "the text says so"
for k_, n_ in (("if", "If"), ("skip", "Skip"), ("else", "Else"), ("fun", "Fun"), ("time", "Time")):
    put("gk" + n_, sum(v == k_ for v in kd_.values())); put("gk" + n_ + "Pk", len(gp_(k_)))
put("gkFunPct", pct(len(gp_("fun")) / int(str(N["poPackages"]).replace("{,}", "")), 1)); put("gkLost", len({s.split("::")[0] for s, v in g2_.items() if v["kind"] == "function" and not v["layout_only"]}))
# refusals as an alarm; scripts that need no missing content (D155)
put("crAll", num(json.loads((R / "results/cran/sample.json").read_text())["packages"])); put("mcMonPct", f"{100 * (float(N['mcMon']) - 1):.0f}")
rq_ = [r for r in usedc if r["beyond"]]; cl_ = [r for r in usedc if not r["beyond"]]; ds_ = lambda r: "fail" if r["default"]["status"] != "ok" else "alt" if r["default"].get("n_differ") else "same"  # noqa: E731
al_ = Counter(ds_(r) for r in rq_)
assert all(r["guarded"]["n_flags"] for r in rq_) and all(r["default"].get("n_differ") is not None for r in rq_ if r["default"]["status"] == "ok"), "the text says so"
ct_ = [r for r in cl_ if r.get("control")]
assert all(r["guarded"]["n_flags"] == 0 and r["guarded"]["status"] == r["default"]["status"] == "ok" and not r["guarded"].get("n_differ") for r in ct_) and sum(ds_(r) == "alt" for r in ct_) == 1, "the text says so"
put("amClean", num(len(cl_))); put("amCleanPct", pct(len(cl_) / len(usedc))); put("amCleanDiff", int(N["unAlt"]) + sum(ds_(r) == "alt" for r in ct_))
put("amHarm", al_["fail"] + al_["alt"]); put("amFail", al_["fail"]); put("amAlt", al_["alt"]); put("amSame", al_["same"]); put("amSamePct", pct(al_["same"] / len(rq_))); put("amNorm", num(al_["alt"] + al_["same"])); put("amAltPct", pct(al_["alt"] / (al_["alt"] + al_["same"])))
# replication scripts of published articles (D155)
sys.path.insert(0, str(Path(__file__).parent / "articles"))
import summary155  # noqa: E402
AR = json.loads(json.dumps(summary155.summary())); KI = json.loads((R / "results/articles/kinds.json").read_text())
assert AR == json.loads((R / "results/articles/summary.json").read_text())
fw, al = AR["flow"], AR["all"]
put("arFrame", fw["frame"]); put("arWith", fw["with_script"]); put("arSelected", fw["scripts"]); put("arNotChosen", fw["not_chosen"]); put("arEl", al["articles"]); put("arElScr", al["scripts"])
put("arLostNamed", fw["lost"]["named package not available"]); put("arLostErr", fw["lost"]["error"]); put("arLostTime", fw["lost"]["time limit"]); assert sum(fw["lost"].values()) + al["articles"] == fw["with_script"]
for k_, n_ in (("requesting", "Req"), ("fails", "Fail"), ("altered", "Alt"), ("no message", "Sil"), ("not comparable", "Nc")):
    x = al[k_]; put("ar" + n_, x["articles"]); put("ar" + n_ + "Scr", x["scripts"]); put("ar" + n_ + "Pct", f"{x['ci'][0]:.{0 if k_ == 'requesting' else 1}f}"); put("ar" + n_ + "Lo", f"{x['ci'][1]:.1f}"); put("ar" + n_ + "Hi", f"{x['ci'][2]:.1f}")
am_ = al["alarm"]
assert al["both"] == 0 and am_["refusal in all requesting"] and list(am_["others"]) == ["same"] and al["prefix"]["wrong"] == 0 and al["fails"]["scripts"] == al["fails"]["articles"] and al["altered"]["scripts"] == al["altered"]["articles"], "the text says so"
put("arClean", am_["others"]["same"]); put("arCleanPct", pct(am_["others"]["same"] / al["scripts"])); put("arHarm", am_["requesting"]["fails"] + am_["requesting"]["altered"]); put("arSame", am_["requesting"]["same"]); put("arReqScrPct", pct(al["requesting"]["scripts"] / al["scripts"]))
put("arPre", al["prefix"]["runs"]); put("arPreNon", al["prefix"]["nonempty"])
kf_, KI = [x for x in KI if x["status"] != "ok"], [x for x in KI if x["status"] == "ok"]
assert len(kf_) == al["fails"]["scripts"] and all(x["error names"] for x in kf_), "the text says so"
ki_ = lambda k: {x["article"] for x in KI if x["comparable"] and k in x["removing leaves no difference"]}  # noqa: E731
assert sorted(len(ki_(k)) for k in ("cld", "session", "spaces")) == [1, 3, 4] and len(ki_("cld") | ki_("session") | ki_("spaces")) == al["altered"]["articles"] and [x["article"] for x in KI if not x["comparable"] and x["columns cld"][0] > x["columns cld"][1]] == ["v091i04"], "the text says so"
put("arCld", len(ki_("cld"))); put("arCldPct", pct(len(ki_("cld")) / al["articles"], 1)); put("arSess", len(ki_("session"))); put("arSpace", len(ki_("spaces")))
W_ = "zero one two three four five six seven eight nine ten".split()
put("arCldW", W_[len(ki_("cld"))]); put("arSessW", W_[len(ki_("session"))]); lo_, hi_ = summary155.exact(len(ki_("cld")), al["articles"])[1:]; put("arCldLo", f"{lo_:.1f}"); put("arCldHi", f"{hi_:.1f}")
CL = json.loads((R / "results/articles/cld.json").read_text())
assert {x["article"] for x in CL["found"]} == ki_("cld") and all(t_["rows"] > 1 and t_["neval"] for x in CL["found"] for t_ in x["tables"]) and all(len({t_["cld"] for t_ in x["tables"]}) == 1 for x in CL["found"]), "the text says so"
put("cldPdf", CL["searched"]); put("cldTab", W_[len(CL["found"])]); put("cldWith", W_[sum(x["tables"][0]["cld"] for x in CL["found"])]); put("cldNone", W_[sum(not x["tables"][0]["cld"] for x in CL["found"])])
put("prInfAll", int(N["prInf"]) + al["prefix"]["nonempty"]); put("prOutAll", int(N["prOut"]) + al["prefix"]["nonempty"])
ro_ = [json.loads(x) for x in open(R / "results/articles/rows.jsonl")]
put("arNoR", fw["status"]["no R file"]); put("arNoMat", fw["status"]["no replication material"]); put("arShort", len({r["article"] for r in ro_ if r["used"] and r["missing_suggests"]})); assert fw["status"]["ok"] == fw["with_script"], "the text says so"
# fourth test
at, FC = AR["test"], json.loads((R / "results/articles/false.json").read_text())
cv_, og_, rc4 = at["coverage"], at["origin"], at["recovery"]
f1 = lambda x: f"{x:.1f}"  # noqa: E731
assert at["with_request"] == at["judged"] == al["requesting"]["scripts"] and at["early"] == 0 and cv_["scripts"] == cv_["packages"] == at["scripts"] and at["false_steps"] == cv_["false_scripts"] == len(FC["false"]) == at["false_with_gain"][0], "the text says so"
assert all(x["session"] and x["step"] == x["steps"] and x["names"] == ["sessionInfo"] for x in FC["false"]), "all false certificates concern a final sessionInfo()"
put("arTst", at["scripts"]); put("arBase", f1(cv_["baseline"])); put("arCov", f1(cv_["coverage"])); put("arGain", f1(cv_["gain"])); put("arGainLo", f1(cv_["gain_ci"][0])); put("arGainHi", f1(cv_["gain_ci"][1])); put("arGainScr", cv_["gain_scripts"])
put("arFalse", W_[cv_["false_scripts"]]); put("arFalseN", cv_["false_scripts"]); put("arStr", f1(at["strict"]["coverage"])); put("arFlo", f1(at["flowr"]["coverage"])); put("arFloW", W_[at["flowr"]["false_scripts"]]); assert at["strict"]["false_scripts"] == 0, "the text says so"
fd_ = at["flowr_minus_frozen"]; put("arFloDiff", f1(fd_[0])); put("arFloLo", f1(fd_[1])); put("arFloHi", f1(fd_[2])); assert fd_[1] > 0, "the text says so"
put("arOgHarm", f1(og_["altered"]["gain"] + og_["fails"]["gain"])); put("arOgSame", f1(og_["same"]["gain"])); assert og_["altered"]["gain"] + og_["fails"]["gain"] > og_["same"]["gain"] and abs(sum(x["gain"] for x in og_.values()) - cv_["gain"]) < 1e-9, "the text says so"
fr_ = [json.loads(x) for x in open(R / "results/articles/flowr.jsonl")]; assert all(x["slices"] == len(x["certified"]) for x in fr_), "the text says so"; put("arFlSteps", num(sum(x["slices"] for x in fr_)))
put("arRecOpp", rc4["with_opportunity"]); put("arRec", W_[rc4["frozen"]["recovered_scripts"]]); put("arRecPts", f1(rc4["frozen"]["recovered_points"])); put("arRecOppPts", f1(rc4["opportunity_points"]))
ck_ = [x for x in FC["checked"] if x["lines"]]; assert len(ck_) == len({x["article"] for x in ck_}) == at["scripts"] and sum(x["certified"] for x in ck_) == round(sum(sum(n for n, c in zip(r["reference"], r["certified"]) if c == "1") for r in map(json.loads, open(R / "results/articles/steps.jsonl"))))
kv_ = 100 * np.array([[x["checked_before"] / x["lines"], x["checked"] / x["lines"]] for x in ck_]).mean(0)
put("arCk", f1(kv_[1])); put("arCkPre", f1(kv_[0])); put("arCkGain", f1(kv_[1] - kv_[0])); put("arCert", num(sum(x["certified"] for x in ck_))); put("arOpen", sum(x["unstable"] for x in ck_))
si_ = [c for c in FC["calls"] if c["after_refusal"]]
put("arSi", W_[len(si_)]); put("arSiUp", W_[len(si_)].capitalize()); put("arSiDiff", W_[sum(c["differs"] for c in si_)]); put("arSiFro", W_[sum(c["frozen"] and c["differs"] for c in si_)]); put("arSiFlo", W_[sum(c["flowr"] and c["differs"] for c in si_)])
assert sum(c["frozen"] and c["differs"] for c in si_) == cv_["false_scripts"] and sum(c["flowr"] and c["differs"] for c in si_) == at["flowr"]["false_scripts"], "all false certificates of both rules concern sessionInfo()"
# D156: counts of altered packages, exclusions, sensitivity of the fourth test
us_ = [json.loads(x) for x in open(R / "results/audit149/unscreened.jsonl")]; ud_ = {r["package"] for r in us_ if r["n_differ"]}
aa_ = {r["package"] for r in usedc if (r.get("default") or {}).get("status") == "ok" and r["default"].get("n_differ")}
assert len(aa_) == int(N["poInc"]) and ud_ == {"peakRAM", "PPforest", "idem"} and not ud_ & aa_ and all(r["status"] == "ok" for r in us_), "the text says so"
put("anyAlt", len(aa_ | ud_)); put("anyAltPct", pct(len(aa_ | ud_) / len({r["package"] for r in usedc}), 1)); put("ctlN", len(ct_))
ob_ = fw["observed"]; put("arObsTime", ob_["time limit in some script"]); put("arOnlyTime", W_[ob_["only time limits although a named package is not available"]]); put("arNamedEl", ob_["eligible with a named package not available"])
se_ = AR["sensitivity"]
for k_, n_ in (("without D141", "New"), ("without incomplete", "Full"), ("without sessionInfo", "NoSi")):
    x = se_[k_]; put("se" + n_ + "Art", x["articles"]); put("se" + n_ + "Scr", x["scripts"]); put("se" + n_ + "Base", f1(x["baseline"])); put("se" + n_ + "Cov", f1(x["coverage"])); put("se" + n_ + "Gain", f1(x["gain"])); put("se" + n_ + "Lo", f1(x["gain_ci"][0])); put("se" + n_ + "Hi", f1(x["gain_ci"][1])); put("se" + n_ + "False", W_[x["false_scripts"]])
assert se_["without D141"]["false_scripts"] == 4 and se_["without incomplete"]["false_scripts"] == 1 and se_["without sessionInfo"]["false_scripts"] == 0, "the text says so"
put("seFullFail", se_["without incomplete"]["fails"]); put("seFullAlt", se_["without incomplete"]["altered"])
dt_ = sorted(r["date"] for r in map(json.loads, open(R / "results/jss/frame.jsonl"))); assert dt_[0].startswith("2019/01") and dt_[-1].startswith("2025/04"), "the text says so"
# D157: causes, isolation, cost, second primary estimate, agreement of two rules
sys.path.insert(0, str(Path(__file__).parent / "cran"))
import budget157  # noqa: E402
A7 = R / "results/audit157"; B7 = json.loads(json.dumps(budget157.summary())); assert B7 == json.loads((A7 / "records.json").read_text())
for k_, n_ in (("altered", "Alt"), ("no message", "Sil")):
    x = B7["mean_share"][k_]; put("ms" + n_, f1(x[0])); put("ms" + n_ + "Lo", f1(x[1])); put("ms" + n_ + "Hi", f1(x[2]))
put("bgFive", f1(B7["budget"]["5"]["altered"][0])); assert abs(B7["budget"]["1"]["altered"][0] - B7["mean_share"]["altered"][0]) < 1e-9 and f1(B7["budget"]["20"]["altered"][0]) == N["poIncPct"], "the text says so"
dm_ = B7["default_monitored"]; put("dmErr", W_[dm_["altered, fails"] + dm_["same, fails"]]); assert set(dm_) == {"altered, altered", "altered, fails", "fails, fails", "same, fails", "same, same"}, "the text says so"
cb_ = B7["combined"]; put("cbBothD", f1(cb_["D"]["both"]["coverage"])); put("cbBothBFalse", cb_["B"]["both"]["false_scripts"]); assert cb_["D"]["both"]["false_scripts"] == 0 and cb_["articles"]["both"]["false_scripts"] == cv_["false_scripts"], "the text says so"
rs_, ra_ = ([json.loads(x) for x in open(A7 / f)] for f in ("restore.jsonl", "restore_articles.jsonl"))
one_ = lambda x: "same" in x["restore"].values() or any((x.get("same day") or {}).values())  # noqa: E731
assert len(rs_) == al_["alt"] and all(x["repeats"] == ["altered", "altered"] and (one_(x) or x["all candidates"] == "same") for x in rs_), "the text says so"
paired_ = [x for x in rs_ if any(x["restore"][c] == "same" and x["remove"][c] == "altered" for c in x["candidates"])]
put("rePair", len(paired_))
put("rePairPk", len({x["unit"] for x in paired_}))
put("reN", len(rs_)); put("reOne", sum(map(one_, rs_))); put("reSev", sum(not one_(x) for x in rs_))
ra_ = {x["unit"]: x for x in ra_}; back_ = lambda x: "same" in x["restore"].values() or x.get("all candidates") == "same"  # noqa: E731
assert len(ra_) == 10 and all(back_(x) == (x["default"] == "altered") for x in ra_.values()) and all(ra_[a_]["restore"]["multcomp"] == "same" and ra_[a_]["remove"]["multcomp"] == "altered" for a_ in ki_("cld")), "the text says so"
put("reArt", W_[al["altered"]["articles"] - 1])  # v099i12, a table of running times, was equal in the isolated default run
n1_ = [sum(v == "same" for v in x["restore"].values()) for x in rs_]; put("reAlter", sum(k > 1 for k in n1_)); assert sum(bool(x.get("same day")) for x in rs_) == 1 and sum(k > 0 for k in n1_) == int(N["reOne"]) - 1, "the text says so"
cl_157 = json.loads((A7 / "columns.json").read_text()); assert len(cl_157) == 4 and all(v["reference"] == v["default and multcomp"] > 0 == v["default"] == v["reference without multcomp"] for v in (x["headers with cld"] for x in cl_157)), "the text says so"
hm_ = B7["harmed"]
for s_, n_ in (("D", "D"), ("articles", "R")):
    put("ha" + n_, W_[hm_[s_]["altered"][2] + hm_[s_]["fails"][2]]); put("ha" + n_ + "N", hm_[s_]["altered"][0] + hm_[s_]["fails"][0])
assert hm_["D"]["altered"][2] == 0 and hm_["D"]["altered"][0] == int(N["ogAltN"]), "the text says so"
ne_ = B7["no error in any example"]; put("neAlt", ne_["altered"][0]); assert ne_["altered"][1] == int(N["poInc"]), "the text says so"
is_, ia_ = ([json.loads(x) for x in open(A7 / f)] for f in ("isolated.jsonl", "isolated_articles.jsonl"))
assert len(is_) == len(rq_) and all(x["recorded"] == x["isolated"] and x["refused"] == [True, True] and x["trace_complete"] is True and x["default_flags"] == 0 for x in is_), "the text says so"
assert len(ia_) == len({x["unit"] + x["script"] for x in ia_}) == 40 and [x["unit"] for x in ia_ if x["recorded"] != x["isolated"]] == ["v099i12"] and all(x["refused"] == [True, True] and x["trace_complete"] is True for x in ia_), "the text says so"
put("isoN", num(len(is_)))
sd_ = json.loads((A7 / "seeds.json").read_text()); v_ = [(float(x["reference"][-1]), float(x["default"][-1])) for x in sd_]; assert len(v_) == 10 and all(a_ != b_ for a_, b_ in v_) and v_[0] == (.0491, .0063)
assert sd_[0]["seed"] == 1
put("wsRef", sd_[0]["reference"][-1])
put("wsDefault", sd_[0]["default"][-1])
ws_, = [r for r in ST if (r["package"], r["topic"]) == ("wsyn", "clust_methods")]
assert not ws_["early"] and len(ws_["reference"]) == len(ws_["certified"])
ws_out_ = [i for i, n in enumerate(ws_["reference"], 1) if n]
assert all(ws_["certified"][i-1] == "0" for i in ws_out_) and ws_["differs"] == ws_out_[1:]
# Printed steps and grouped statuses in the labelled overview.
assert ws_out_ == [14, 15, 16] and ws_["refused"] == [7]
assert ws_["certified"] == "1111110010110000"
put("wsPrint", len(ws_out_))
put("wsStatuses", ",".join("R" if i in ws_["refused"] else "P" if i < min(ws_["refused"])
                           else "C" if bit == "1" else "A" for i, bit in enumerate(ws_["certified"], 1)))
put("wsUp", W_[sum(b_ > a_ for a_, b_ in v_)]); put("wsDown", W_[sum(b_ < a_ for a_, b_ in v_)])
c7 = json.loads((A7 / "cost.json").read_text()); put("cpUsed", c7["used"]); put("cpAsked", c7["scripts"]); put("coPlain", f"{c7['plain_default_s']:.2f}")
for k_, n_ in (("guarded traced / default plain", "coAll"), ("guarded steps / default plain", "coStep"), ("guarded plain / default plain", "coHold"), ("guarded traced / guarded plain", "coTrace")):
    u_, w_ = k_.split(" / "); x = np.percentile([r[u_] / r[w_] for r in c7["rows"] if not r["nonzero_exit"]], [50, 5, 95])  # linear interpolation (D164)
    assert abs(x[0] - c7["ratios"][k_][0]) < .006
    put(n_, f"{x[0]:.2f}"); put(n_ + "Lo", f"{x[1]:.2f}"); put(n_ + "Hi", f"{x[2]:.2f}")
put("coAllPct", f"{100 * (c7['ratios']['guarded traced / default plain'][0] - 1):.0f}")
# rules on sample D and on the replication scripts
L = [r"\setlength{\tabcolsep}{2.6pt}\begin{tabular}{@{}l*{6}{r}@{}}", r"\toprule", r" & \multicolumn{3}{c}{CRAN, sample D} & \multicolumn{3}{c}{Replication scripts} \\", r"Rule & Cover- & Reco- & False & Cover- & Reco- & False \\", r" & age (\%) & very & & age (\%) & very & \\", r"\midrule"]
for k_, lab in (("completed steps", "Completed steps"), ("strict", "Strict print rule"), ("flowr", "flowR-based rule"), ("frozen", "Frozen analysis")):
    x = {"mean": [FL["D"]["mean"]], "false_scripts": FL["D"]["false"]} if k_ == "flowr" else Z2[k_]
    y = {"completed steps": {"coverage": cv_["baseline"], "false_scripts": 0}, "frozen": cv_}.get(k_) or at[k_]
    rec_ = lambda d: "--" if k_ == "completed steps" else str(d[k_]["recovered_scripts"])  # noqa: E731
    L.append(f"{lab} & {pct(x['mean'][0], 1)} & {rec_(NE)} & {x['false_scripts']} & {f1(y['coverage'])} & {rec_(rc4)} & {y['false_scripts']} \\\\")
(M / "tab_rules.tex").write_text("\n".join(L) + "\n\\bottomrule\n\\end{tabular}\n")
wo = AR["without D141"]
put("arOld", al["articles"] - wo["articles"]); put("arNewEl", wo["articles"]); put("arNewFail", wo["fails"]["articles"]); put("arNewAlt", wo["altered"]["articles"])
(M / "numbers.tex").write_text("% generated by experiments/macros.py; do not edit\n" +
                               "".join(f"\\newcommand{{\\{k}}}{{{v}}}\n" for k, v in sorted(N.items())))

# per-artifact table
L = []
for c in used:
    z, i = Z[c], I.get(c)
    def cell(T, m, k="served"):
        q = T[m]["per_case"].get(c)
        return pct(q[k]) if q else "--"
    h = s["inherit"].get(c)
    L.append(" & ".join([c + ("$^{*}$" if c in DEV else ""), str(z["tasks"]), str(s["versions"][c]),
             f"{z['bytes_full'] / 1e6:,.0f}".replace(",", "{,}"), pct(ratio[c]), cell(s["continue"], "shadow"),
             cell(s["extend"]["leave-one-out"], "shadow"), cell(s["extend"]["one-to-one"], "shadow"),
             pct(h["inherited"] / h["tasks"]) if h and "inherited" in h else ("0" if h else "--")]) + r" \\")
(M / "tab_cases.tex").write_text("\n".join(L) + "\n\\bottomrule\n")

print(len(N), "macros")

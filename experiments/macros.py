"""Write paper/numbers.tex, tables and figures from results/summary.json."""
import json
import subprocess
from pathlib import Path

import os
os.environ.setdefault("SOURCE_DATE_EPOCH", "1798675200")
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

R = Path(__file__).resolve().parents[1]
M = R / "paper"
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
    put(n_ + "Obs", pct(y["observation"][0])); put(n_ + "Iss", pct(y["issued"][0])); put(n_ + "Cor", pct(y["correct"][0], 1)); put(n_ + "Err", pct(y["erroneous"][0], 1)); put(n_ + "ErrLines", num(y["erroneous_lines"]))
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
BN = json.loads((AD / "boundary.json").read_text()); assert all(r["as_expected"] for r in BN["cases"])
put("bnCases", BN["n"])
WI = json.loads((AD / "witness.json").read_text())
put("unstScripts", sum(y["scripts_with_unstable"] for y in Y.values())); put("ythStepsOut", Y["D"]["certified_steps_with_output"]); put("ythStepsPre", Y["D"]["prefix_steps_with_output"]); put("ythStepsCond", Y["D"]["certified_steps_with_output"] - Y["D"]["prefix_steps_with_output"])
put("causeAll", len(WI)); put("causeRead", sum(r["missed"] == "read" for r in json.loads((AD / "causes.json").read_text())))
import glob as _g  # noqa: E402
st_ = lambda fs, f: [r for x in fs for l in open(x) for r in [json.loads(l)] if r["mode"] == "shadow" and f(r)]  # noqa: E731
py_ = st_([x for d_ in ("continue", "extend") for x in _g.glob(str(R / f"results/{d_}/*.jsonl"))], lambda r: r.get("flags"))
rr_ = st_([x for x in _g.glob(str(R / "results/jss/rows/*.jsonl")) if "v087" not in x], lambda r: r.get("n_flags"))
put("pyRefErr", sum(r["status"] == "error" for r in py_)); put("pyRefOk", sum(r["status"] == "ok" for r in py_)); put("rRefErr", sum(r["status"] == "error" for r in rr_)); put("rRefOk", sum(r["status"] == "ok" for r in rr_)); put("rRefAlt", sum(r["status"] == "ok" and bool(r["n_differ"]) for r in rr_))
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

# figure: outcomes by package kind and scenario
COL = {"served": "#2a78d6", "flagged": "#e3a008", "failed": "#9a9a94", "masked": "#d9534f"}
fig, ax = plt.subplots(1, 3, figsize=(7.2, 2.2), sharey=True)
for a, (st, title) in zip(ax, (("continue", "Continuation (real later versions)"), ("leave-one-out", "All experiments but one"),
                               ("one-to-one", "One experiment only"))):
    T = s["continue"] if st == "continue" else s["extend"][st]
    for y, (m, lab) in enumerate((("guarded", "guarded"), ("dist", "pinned"), ("bare", "bare"), ("shadow", "shadow"))):
        P = T[m]["per_case"]
        x = 0
        k = len(P)
        mk = sum(p["masked"] for p in P.values()) / k
        parts = [("served", sum(p["served"] + p["silent"] for p in P.values()) / k - mk), ("masked", mk),
                 ("flagged", sum(p["flagged"] for p in P.values()) / k), ("failed", sum(p["failed"] for p in P.values()) / k)]
        for q, w in parts:
            if w > 0:
                a.barh(y, 100 * w, left=x, color=COL[q], height=.62, edgecolor="white", linewidth=1.2,
                       label=q)
                if w > .07:
                    a.text(x + 50 * w, y, f"{100 * w:.0f}", ha="center", va="center", fontsize=7,
                           color="white" if q != "flagged" else "black")
                x += 100 * w
    a.set_title(title, fontsize=8)
    a.set_xlim(0, 100)
    a.set_yticks(range(4), ("guarded", "pinned", "bare", "shadow"), fontsize=8)
    a.tick_params(axis="x", labelsize=7)
    a.set_xlabel("% of runs, mean over artifacts", fontsize=7)
    for sp in ("top", "right"):
        a.spines[sp].set_visible(False)
h = [plt.Rectangle((0, 0), 1, 1, color=COL[k]) for k in ("served", "masked", "flagged", "failed")]
fig.legend(h, ["served", "masked: ends without warning, complete run reads a missing file", "flagged", "failed with an error"],
           ncol=4, fontsize=7, frameon=False, loc="lower center", bbox_to_anchor=(.5, -.09))
fig.tight_layout(pad=.4)
(M / "figures").mkdir(exist_ok=True)
fig.savefig(M / "figures/fig_outcomes.pdf", bbox_inches="tight")
fig.savefig(M / "figures/fig_outcomes.png", dpi=200, bbox_inches="tight")
print(len(N), "macros")

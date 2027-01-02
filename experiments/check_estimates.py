"""Independent check of the main reported estimates against the individual records. Read-only, no study modules."""
import json
import re
from collections import Counter, defaultdict
from math import comb
from pathlib import Path
from statistics import mean, median

from scipy.stats import binomtest

ROOT = Path(__file__).resolve().parents[1]
R = ROOT / "results"
M = ROOT / "paper/printed_output"
numbers = dict(re.findall(r"\\newcommand\{\\(\w+)\}\{(.*)\}", (M / "numbers.tex").read_text()))
checked = set()


def check(**estimates):
    for name, value in estimates.items():
        expected = numbers[name].replace("{,}", "")
        assert str(value) == expected, (name, value, expected)
        checked.add(name)


def quantile(v, q):
    """Linear interpolation between order statistics."""
    i, f = divmod(q * (len(v) - 1), 1)
    return v[int(i)] + (f * (v[int(i) + 1] - v[int(i)]) if f else 0)


def rows(name):
    with (R / (name + ".jsonl")).open() as f:
        return list(map(json.loads, f))


def kind(d):
    if d["status"] != "ok":
        return "error"
    return "open" if d["n_differ"] is None else "altered" if d["n_differ"] else "same"


def interval(prefix, hits, total):
    lo, hi = binomtest(hits, total).proportion_ci()
    check(**{prefix + s: f"{100*x:.1f}" for s, x in zip(("Pct", "Lo", "Hi"), (hits / total, lo, hi))})


def key(r):
    return (r["package"], r["topic"]) if "package" in r else (r["article"], r["script"])


dirs = ["cran/", "cran/skip400/", "cran/skip800/", "cran/skip1200/"]
cran = [r for d in dirs for r in rows(d + "rows") if r["used"]]
articles = [r for r in rows("articles/rows") if r["used"]]
planned = [r for r in cran if r.get("default")]
outcomes = {key(r): kind(r["default"]) for r in planned + articles}
assert len(outcomes) == len(planned) + len(articles)
units = Counter(r["package"] for r in cran)
altered = Counter(r["package"] for r in planned if outcomes[key(r)] == "altered")
errors = {r["package"] for r in planned if outcomes[key(r)] == "error"}
quiet = Counter(r["package"] for d in dirs for r in json.loads((R / d / "notices.json").read_text()) if not r["notice"])
assert quiet <= altered
requested = [r for r in cran if r["beyond"]]
# The reference trace predicts full coverage. Only the planned controls
# among the non-requesting scripts actually ran under the monitor.
assert all(isinstance(r["beyond"], int) and r["beyond"] >= 0 for r in cran)
clean = [r for r in cran if r["beyond"] == 0]
controls = [r for r in clean if r.get("control")]
assert Counter(map(key, planned)) == Counter(map(key, requested + controls))
assert all(r["guarded"]["n_flags"] == 0 and kind(r["guarded"]) == "same" for r in controls)
check(amClean=len(clean), amCleanPct=f"{100*len(clean)/len(cran):.0f}", ctlN=len(controls))


def harmed(group):
    return [r for r in group if kind(r["default"]) in {"error", "altered"}]


affected = harmed(requested)
replication = harmed([r for r in articles if r["beyond"]])
assert all(r["guarded"]["n_flags"] > 0 for r in affected + replication)
check(amHarm=len(affected), amAlt=sum(kind(r["default"]) == "altered" for r in affected),
      amFail=sum(kind(r["default"]) == "error" for r in affected), arHarm=len(replication))
# The sole exception to a broader alarm claim must remain visible.
exception, = harmed(controls)
assert key(exception) == ("bmstdr", "Bspatial")
assert kind(exception["default"]) == "altered" and exception["default"]["n_differ"] == 1
assert "Total time taken" in exception["default"]["differ"][0]
assert [key(r) for r in harmed(planned) if not r["guarded"]["n_flags"]] == [key(exception)]
print("Trace prediction, requesting alarms and timing control checked")
extra = rows("audit149/unscreened")
assert Counter(map(key, planned + extra)) == Counter(map(key, cran))
check(poPackages=len(units), poExamples=len(cran), poN=len(planned), poRequesting=len(requested),
      poControls=len(planned)-len(requested), poInc=len(altered), poIncEx=sum(altered.values()),
      poFail=len(errors), poSil=len(quiet), altErrPk=len(errors & altered.keys()), neAlt=len(altered.keys()-errors),
      unN=len(extra), anyAlt=len(altered.keys() | {r["package"] for r in extra if kind(r) == "altered"}))
for name, counter in [("poInc", altered), ("poSil", quiet)]:
    interval(name, len(counter), len(units))
    rate = mean(counter[p]/n for p, n in units.items())
    check(**{name.replace("poInc", "msAlt").replace("poSil", "msSil"): f"{100*rate:.1f}"})
expected = mean(1 - comb(n-altered[p], min(5, n))/comb(n, min(5, n)) for p, n in units.items())
check(bgFive=f"{100*expected:.1f}")
print("CRAN eligible, planned, altered, quiet, follow-up", len(cran), len(planned), altered.total(), quiet.total(), Counter(map(kind, extra)))
n = len({r["article"] for r in articles})
check(arEl=n, arElScr=len(articles), arReqScr=sum(bool(r["beyond"]) for r in articles))
for name, label in (("arAlt", "altered"), ("arFail", "error")):
    hits = len({r["article"] for r in articles if outcomes[key(r)] == label})
    check(**{name: hits})
    interval(name, hits, n)
print("Articles", n, Counter(outcomes[key(r)] for r in articles))
tests = (M / "tab_tests.tex").read_text().replace("{,}", "")
for s in "BCDR":
    directory = "articles/" if s == "R" else "audit153/"
    flow = {key(r): r["certified"] for r in rows(directory + "flowr")}
    values = defaultdict(list)
    bad, gains, safe, harmed, flow_bad = [], [], [], [], []
    for r in rows(directory + "steps"):
        if r["sample"] != s or not r.get("judged", True) or not sum(r["reference"]):
            continue
        refused = r["refused_steps"] if s == "R" else r["refused"]
        if not refused:
            continue
        unit, script = key(r)
        first = 1 if r["early"] else min(refused)
        lengths = dict(enumerate(r["reference"], 1))
        total = sum(lengths.values())
        before = {i for i in lengths if i < first}
        same = lengths.keys() - set(r["differs"])
        issued, static = [{i for i, bit in enumerate(bits, 1) if bit == "1"} for bits in (r["certified"], flow[key(r)])]
        assert before <= issued and first not in issued
        v = [sum(lengths[i] for i in indices)/total for indices in (before, issued, issued & same, same, static)]
        values[unit].append(v)
        if issued - same:
            bad.append(unit)
        if static - same:
            flow_bad.append(unit)
        if v[1] > v[0]:
            gains.append(unit)
        if outcomes[key(r)] in ("error", "altered"):
            harmed.append(unit)
            if v[1] > v[0] and issued <= same:
                safe.append(unit)
    means = [100 * mean(mean(v[j] for v in group) for group in values.values()) for j in range(5)]
    b, a, correct, unflagged, static = means
    size = sum(map(len, values.values()))
    row = next(line for line in tests.splitlines() if " & "+("Articles" if s == "R" else s)+" & " in line)
    cells = [x.split()[0] for x in row.split(" & ")][2:]
    actual = [f"{v:.1f}" for v in (b, a, a-b, correct, unflagged)] + [
        f"{len(bad)}/{size}", f"{len(set(bad))}/{len(values)}", f"{len(bad)}/{len(gains)}",
        f"{len(set(bad))}/{len(set(gains))}"]
    assert cells == actual, (s, cells, actual)
    if s != "R":
        check(**{"fl"+s: f"{static:.1f}", "fl"+s+"W": len(flow_bad)})
        exact = defaultdict(list)
        for r in rows("audit149/yield_rows"):
            if r["sample"] == s:
                exact[r["package"]].append(r["unchanged"]/r["lines"])
        check(**{"exactText"+s: f"{100*mean(map(mean, exact.values())):.1f}"})
    print(s, actual, "flowR", round(static, 1), len(flow_bad), "harm with gain and no detected error", len(safe), "/", len(harmed))
restored = rows("audit157/restore")
assert Counter((x["unit"], x["script"]) for x in restored) == Counter(key(r) for r in requested if outcomes[key(r)] == "altered")
paired = [r for r in restored if any(r["restore"][p] == "same" and r["remove"][p] == "altered" for p in r["candidates"])]
print("Bidirectional intervention", len(paired), len({r["unit"] for r in paired}), "of", len(restored))
check(rePair=len(paired), rePairPk=len({r["unit"] for r in paired}), reN=len(restored))
timings = json.loads((R / "audit157/cost.json").read_text())["rows"]
valid = [r for r in timings if not r["nonzero_exit"]]
check(cpUsed=len(valid), cpAsked=len(timings), coPlain=f"{median(r['default plain'] for r in valid):.2f}")
for mode, name in (("guarded traced", "coAll"), ("guarded steps", "coStep")):
    ratios = sorted(r[mode] / r["default plain"] for r in valid)
    check(**{name + k: f"{x:.2f}" for k, x in zip(("", "Lo", "Hi"),
             (median(ratios), quantile(ratios, .05), quantile(ratios, .95)))})
print("Matched macro values", len(checked))

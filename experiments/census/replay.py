"""Repeat the census from the download to the final verdicts, with the commands of the study in their order.

usage: replay.py [PACKAGE...]     a few packages (default: papaja, MUS, ghypernet, rtpcr, mldr, PearsonDS, kissmig) in the work directory census-replay/; compares units and final verdicts (with purpose, content, place and evidence for the returned value) with the records.
                                  Needs Docker, the R image and network for the downloads (about 1.5 GB); 20 minutes.  Exit status 0 iff every recorded unit has the recorded outcome and verdict.
       replay.py --all            the complete census in the work directory census-full/ (90 GB for the library, 20 GB for the rest; about 12 hours on 24 threads).  Resumable: finished steps are not repeated.
       replay.py --list [--all]   only print the commands
The results go to WORK/results, never to the records of this package.
"""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

H = Path(__file__).resolve().parent
sys.path.insert(0, str(H.parent / "cran"))
import study as cran  # noqa: E402

full, show = "--all" in sys.argv, "--list" in sys.argv
names = [x for x in sys.argv[1:] if not x.startswith("-")] or ["papaja", "MUS", "ghypernet", "rtpcr", "mldr", "PearsonDS", "kissmig"]
JOBS = str(os.cpu_count() - 4 if full and (os.cpu_count() or 0) > 8 else 4)
silent = 'import json, analyse as a; print(",".join(sorted({u["package"] for m in (True, False) for u in a.units("main", amended=m) if u["result"] == "silent content"})))'
# a step: arguments of Python, file for the output or None
STEPS = [*([("fetch.py",)] if full else []), ("prepare.py",), ("census.py", "--arm", "main", "--jobs", JOBS), ("analyse.py", "collect", "main"), ("analyse.py", "units", "main"), ("analyse.py", "summary", "main"),
         ("census.py", "--arm", "confirm", "--jobs", JOBS, "--only", "@silent"), ("analyse.py", "collect", "confirm"), ("cells.py", "main", ">cells_main.jsonl"), ("absent.py", "@cells_main.jsonl", "--arm", "main", "--jobs", JOBS), ("elsewhere.py",),
         *([("census.py", "--arm", "planted", "--n", "3000", "--jobs", JOBS), ("census.py", "--arm", "repeat", "--n", "1000", "--jobs", JOBS), ("analyse.py", "collect", "planted"), ("analyse.py", "collect", "repeat"), ("scan.py",)] if full else []),
         ("store.py",), *(("validate.py", x) for x in (("planted", "confirm", "absent", "repeat", "static") if full else ("confirm", "absent"))), ("final.py",), ("match.py", "run"), ("crs.py",), ("match.py", "store"), ("crossed.py", "run"),
         *([("halves.py",), ("documented.py",), ("refuted.py",), ("popular.py", "rank"), ("secondary.py",)] if full else [])]
if show:
    print("\n".join("python " + " ".join(s).replace("@silent", "PACKAGES_WITH_A_SILENT_DIFFERENCE").replace("@", "WORK/").replace(">", "> WORK/") for s in STEPS))
    sys.exit()
W = cran.workdir("census-full" if full else "census-replay")
(W / "results").mkdir(parents=True, exist_ok=True)
env = {**os.environ, "CENSUS_WORK": str(W), "CENSUS_RESULTS": str(W / "results"), "PYTHONPATH": os.pathsep.join([str(H), os.environ.get("PYTHONPATH", "")])}
if not full:
    env["CENSUS_ONLY"] = ",".join(names)
    os.environ["CENSUS_WORK"] = str(W)
    import fetch
    from concurrent.futures import ThreadPoolExecutor
    REC = {(u["package"], u["function"], u["optional"]): u for u in json.loads((H.parents[1] / "results/census/units_main.json").read_text()) if u["package"] in names}
    FIN = {(u["package"], u["function"], u["optional"]): u for u in json.loads((H.parents[1] / "results/census/final.json").read_text()) if u["package"] in names}
    ix, need = cran.index(), set()
    for n in names:  # the package, what it suggests, every optional package that the records mention, and all requirements
        need |= cran.closure(ix, [n]) | cran.closure(ix, ix[n]["sug"]) | cran.closure(ix, {k[2] for k in REC if k[0] == n})
    need = sorted((need - cran.BASE) & set(ix))
    fetch.LIB.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(12) as ex:
        st = dict(zip(need, ex.map(lambda p: fetch.get(p, ix[p]["version"]), need)))
    lost = [p for p, s in st.items() if s.startswith("failed")]
    if lost:
        sys.exit(f"Download failed: {', '.join(lost)}.  Run the command again, finished downloads are kept.")
    print(len(need), "packages in the library", flush=True)
    for d in ("out", "absent", "views", "meta", "results"):  # a replay starts from nothing but the library
        shutil.rmtree(W / d, ignore_errors=True)
    (W / "results").mkdir()
done = W / "steps.txt"
if not full:
    done.unlink(missing_ok=True)
for s in STEPS:
    k = " ".join(s)
    if full and done.exists() and k in done.read_text().splitlines():
        continue
    out = next((x[1:] for x in s if x.startswith(">")), None)
    a = []
    for x in s:
        if x == "@silent":
            x = subprocess.run([sys.executable, "-c", silent], env=env, cwd=H, capture_output=True, text=True, check=True).stdout.strip()
        if x.startswith("@"):
            x = str(W / x[1:])
        if not x.startswith(">"):
            a.append(x)
    print("python", k, flush=True)
    p = subprocess.run([sys.executable, str(H / a[0]), *a[1:]], env=env, cwd=H, stdout=open(W / out, "w") if out else subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if p.returncode:
        sys.exit(f"FAILED: {k}\n{(p.stdout or '')[-500:]}\n{p.stderr[-1500:]}")
    with open(done, "a") as f:
        f.write(k + "\n")
if full:
    sys.exit(print(f"Done.  Results in {W / 'results'}; compare with results/census."))
load = lambda f: {(u["package"], u["function"], u["optional"]): u for u in json.loads((W / "results" / f).read_text())}  # noqa: E731
new, fin = load("units_main.json"), load("final.json")
bad = [(*k, REC[k]["result"], "->", new.get(k, {}).get("result")) for k in sorted(REC) if new.get(k, {}).get("result") != REC[k]["result"]]
view = lambda u: tuple(u.get(x) for x in ("final", "returned", "purpose", "content", "first_party", "own_value", "place", "path")) if u else None  # noqa: E731  everything that the counts depend on
badf = [(*k, view(FIN[k]), "->", view(fin.get(k))) for k in sorted(FIN) if view(fin.get(k)) != view(FIN[k])]
for k in sorted(FIN):
    print("  ", *k, "|", fin.get(k, {}).get("final"), "| returned value:", fin.get(k, {}).get("returned"), "|", (fin.get(k, {}).get("detail") or "")[:70].replace("\n", " "))
print(len(REC), "units recorded,", len(REC) - len(bad), "with the same outcome;", len(FIN), "final verdicts recorded,", len(FIN) - len(badf), "the same")
one = lambda d, f: {(u["package"], u["function"], u["optional"]): u for u in json.loads((d / f).read_text())["units"] if u["package"] in names}  # noqa: E731
OLD = H.parents[1] / "results/census"
changed = lambda u: u["strict"] and u["system"] != "same system, other notation"  # noqa: E731  as in match.py
m0, m1, c0, c1 = (one(d, f) for f in ("match.json", "crossed.json") for d in (OLD, W / "results"))
badm = [(*k, "changed result:", changed(m0[k]), m0[k]["match"], m0[k]["system"], "->", k in m1 and (changed(m1[k]), m1[k]["match"], m1[k]["system"])) for k in sorted(m0) if k not in m1 or any(f(m0[k]) != f(m1[k]) for f in (changed, lambda u: u["match"], lambda u: u["system"]))]
badc = [(*k, "restored state:", c0[k]["outcome"], "->", c1.get(k, {}).get("outcome")) for k in sorted(c0) if c1.get(k, {}).get("outcome") != c0[k]["outcome"]]
print(sum(map(changed, m0.values())), "changed results recorded; place, meaning and count the same for", len(m0) - len(badm), "of", len(m0), "units; from the restored state", len(c0) - len(badc), "of", len(c0))
badf += badm + badc
for x in sorted(set(new) - set(REC)):
    print("   additional unit, not in the records (an example that ran out of time in the study can end here):", *x, new[x]["result"])
for x in bad + badf:
    print("   DIFFERENT", *x)
sys.exit(bool(bad or badf))

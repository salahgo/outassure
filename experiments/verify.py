"""Recompute every number, table and empirical figure of the paper from the recorded runs, and compare with the files the paper is built from.

usage: verify.py [--data-only]     exit status 0 iff everything agrees.  Needs no container and none of the third-party code.

Every file is compared: numbers and tables as text, summaries as JSON, figures (PDF, EPS, PNG) byte by byte.  Other versions of matplotlib, fonttools or pillow than
the pinned ones can write other bytes for the same figure; --data-only leaves the figures out.  The files that are checked are never changed.
"""
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

R = Path(__file__).resolve().parents[1]
E = R / "experiments"
OUT = [R / "paper/printed_output" / f for f in ("numbers.tex", "tab_corpora.tex", "tab_tests.tex", "tab_origin.tex", "tab_rules.tex", "tab_samples.tex", "tab_ablation.tex", "tab_boundary.tex", "tab_cases.tex")]
SUM = [R / "results" / f for f in ("cran/summary.json", "cran/skip400/summary.json", "cran/skip800/summary.json", "cran/skip1200/summary.json", "cran/pooled.json", "articles/summary.json")]


def run(*a):
    p = subprocess.run([sys.executable, *map(str, a)], cwd=R, capture_output=True, text=True)
    if p.returncode:
        sys.exit(f"FAILED {a}\n{p.stderr[-1500:]}")


def norm(p):
    return json.dumps(json.loads(p.read_text()), sort_keys=True) if p.suffix == ".json" else p.read_text()


with tempfile.TemporaryDirectory() as td:
    old = {p: norm(p) for p in OUT + SUM}
    figs = sorted(p for p in (R / "paper/printed_output/figures").iterdir() if p.suffix in (".pdf", ".eps", ".png"))
    keep = {p: shutil.copy(p, Path(td) / f"{i}{p.suffix}") for i, p in enumerate([*OUT, *SUM, R / "results/summary.json", *figs])}
    try:
        for p in figs:
            p.unlink()  # a figure that is no longer drawn counts as a difference
        for s in ("", "skip400", "skip800", "skip1200"):
            run(E / "cran/analyse.py", *([s] if s else []))
        run(E / "cran/pool.py")
        run(E / "articles/summary155.py")
        run(E / "analyse.py", "--skip-inherit")
        run(E / "macros.py")
        run(E / "figures.py")
        bad = [str(p.relative_to(R)) for p, v in old.items() if norm(p) != v]
        fig = [p.name for p in figs if not p.exists() or p.read_bytes() != Path(keep[p]).read_bytes()]
        n = dict(re.findall(r"\\newcommand\{\\(\w+)\}\{(.*)\}", (R / "paper/printed_output/numbers.tex").read_text().replace("{,}", ",")))
    finally:
        for p, k in keep.items():
            shutil.copy(k, p)
data_only = "--data-only" in sys.argv
print(f"{len(n)} numbers, {len(OUT) - 1} tables, {len(SUM)} summaries recomputed; {'DIFFERENT: ' + ', '.join(bad) if bad else 'all identical'}")
print("figures:", "not compared" if data_only else f"{len(figs)} files identical" if not fig else "DIFFERENT: " + ", ".join(fig) + "  (check the versions in requirements.txt)")
print("headline:", f"altered output {n['poIncPct']}% ({n['poInc']} of {n['poPackages']} packages), without notice {n['poSilPct']}%; final test {n['isThreeIsl']}% against {n['isThreePre']}%, "
      f"incorrect {n['isThreeWrong']}/{n['isThreeScripts']}; informative observational runs {n['prInf']}, incorrect {n['poPreWrong']}; "
      f"replication scripts: altered output in {n['arAlt']} of {n['arEl']} articles, coverage {n['arCov']}% against {n['arBase']}%, incorrect {n['arFalseN']}/{n['arTst']}")
sys.exit(bool(bad or fig and not data_only))

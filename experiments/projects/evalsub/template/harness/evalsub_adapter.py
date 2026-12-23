"""Harness for the CODECHECK 2025-002 case (Karakanta et al., LREC 2022, EvalSubtitle).

Runs the authors' code unmodified:
  * system(cfg): evalsub_main.run_evaluation on one system output vs the reference (end-to-end metrics) — the
    numbers of Table 1 (columns BLEU_br, TER_br, Sigma on the output) and the length conformity quoted in Sec. 4.3;
  * exp1(cfg): lrec/degrade_and_eval.py (Experiment 1);  exp2(cfg): lrec/bleu-br_upper_bound.py (Experiment 2,
    Figure 7).  Both draw from Python's global `random` without seeding it; the harness seeds it with the replicate
    seed (declared harness-level control), making replicates reproducible and the task stochastic across seeds.
"""
from __future__ import annotations

import contextlib
import io
import os
import random
import runpy
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("MPLBACKEND", "Agg")


def _root(ctx) -> Path:
    return Path(ctx.root("src"))


def _csv(path) -> list[dict]:
    import csv
    with open(path) as f:
        return list(csv.DictReader(f))


def system(cfg, ctx):
    """`python evalsub_main.py -res R -e2e -sys data/<system>` (README usage), one system per task."""
    src = _root(ctx)
    with tempfile.TemporaryDirectory() as td, contextlib.redirect_stdout(io.StringIO()):
        res = Path(td) / "res.csv"
        argv, cwd = sys.argv, os.getcwd()
        sys.argv = ["evalsub_main.py", "-res", str(res), "-e2e", "-sys", str(Path("data") / cfg["system"])]
        os.chdir(src)
        sys.path.insert(0, str(src))
        try:
            runpy.run_path(str(src / "evalsub_main.py"), run_name="__main__")
        finally:
            sys.argv = argv
            os.chdir(cwd)
        row = _csv(res)[0]
    return {k: float(v) for k, v in row.items() if k != "System"}


def _script(ctx, name, extra):
    src = _root(ctx)
    random.seed(ctx.seed)
    with tempfile.TemporaryDirectory() as td, contextlib.redirect_stdout(io.StringIO()):
        out = Path(td) / "results.csv"
        argv, cwd = sys.argv, os.getcwd()
        sys.argv = [name, "--output_dir", td, "--results_file", str(out)] + extra
        os.chdir(src / "lrec")
        sys.path.insert(0, str(src))
        try:
            runpy.run_path(str(src / "lrec" / name), run_name="__main__")
        finally:
            sys.argv = argv
            os.chdir(cwd)
        rows = _csv(out)
    return rows


def exp1(cfg, ctx):
    rows = _script(ctx, "degrade_and_eval.py", [])
    out = {}
    for r in rows:
        for k, v in r.items():
            if k not in ("System", "Mode"):
                try:
                    out[f"{r['System']}|{k}"] = float(v)
                except ValueError:
                    pass
    return out


def exp2(cfg, ctx):
    rows = _script(ctx, "bleu-br_upper_bound.py", [])
    out = {}
    by = {}
    for r in rows:
        p_txt = int(r["System"].split(".")[1])
        by.setdefault(p_txt, []).append(100 * float(r["Sigma"]))
        out[f"{r['System']}|Sigma"] = 100 * float(r["Sigma"])
        out[f"{r['System']}|BLEU_br"] = float(r["BLEU_br"])
    for p, vals in by.items():
        out[f"sigma_min_txt{p}"] = min(vals)
        out[f"sigma_max_txt{p}"] = max(vals)
    return out

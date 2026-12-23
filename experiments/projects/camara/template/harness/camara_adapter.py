"""Harness for ReScience C 9.2 #14 (Camara et al. 2023, reproduction of DialSummEval; repository
tricodex/Reproducing_DialSummEval). Runs the authors' scripts unmodified through runpy and parses what they print
(D114).

The scripts use Windows-style relative paths ('Annotations and Correlations\\data\\saved_df_ann1.csv'). Each task
runs in a temporary working directory whose entries are symlinks into the state, including links named with those
paths; the tracer records the resolved real files (D31).
"""
from __future__ import annotations

import contextlib
import io
import os
import re
import runpy
import sys
import tempfile
from pathlib import Path

ANN = "Annotations and Correlations"
DIMS = ["Coherence", "Consistency", "Fluency", "Relevance"]


@contextlib.contextmanager
def _workdir(links: dict[str, Path], dirs=(), path_entry: Path | None = None):
    td = tempfile.mkdtemp(prefix="camara_")
    for name, target in links.items():
        os.symlink(target, os.path.join(td, name))
    for d in dirs:
        os.makedirs(os.path.join(td, d), exist_ok=True)
    cwd = os.getcwd()
    os.chdir(td)
    if path_entry is not None:
        sys.path.insert(0, str(path_entry))
    os.environ["MPLBACKEND"] = "Agg"
    try:
        yield td
    finally:
        os.chdir(cwd)
        if path_entry is not None:
            sys.path.remove(str(path_entry))


def _run(script: Path) -> str:
    log = io.StringIO()
    with contextlib.redirect_stdout(log):
        runpy.run_path(str(script), run_name="__main__")
    return log.getvalue()


def analysis(cfg, ctx):
    """Tables 1-2: reproduce/analysis/analysis.py (system- and summary-level correlations, human ratings, ROUGE)."""
    up = Path(ctx.root("src"))
    links = {"reproduce": up / "reproduce", ANN: up / ANN}
    for i in (1, 2, 3):
        links[f"{ANN}\\data\\saved_df_ann{i}.csv"] = up / ANN / "data" / f"saved_df_ann{i}.csv"
    with _workdir(links, dirs=["figs/SAMSUM"]):
        text = _run(up / "reproduce" / "analysis" / "analysis.py")
    out = {}
    for lvl, tag in (("System", "sys"), ("Summary", "sum")):
        for d, m, v in re.findall(rf"^{lvl} Level (\w+)\t(\S+)\s+(-?[\d.]+|nan)", text, re.M):
            out[f"{tag}_{d}_{m}"] = float(v)
    for d, model, v in re.findall(r"^(Coherence|Consistency|Relevance|Fluency)\t(\S+)\s*\t(-?[\d.]+)$", text, re.M):
        out[f"rating_{d}_{model}"] = float(v)
    for model, r1, r2, rl in re.findall(r"^(\S+)\s*\tR-1 ([\d.]+)\tR-2 ([\d.]+)\tR-L ([\d.]+)$", text, re.M):
        out[f"R-1_{model}"], out[f"R-2_{model}"], out[f"R-L_{model}"] = float(r1), float(r2), float(rl)
    if not out:
        raise RuntimeError("analysis.py printed no parsable result:\n" + text[-2000:])
    return out


def iaa(cfg, ctx):
    """Table 3: Annotations and Correlations/iaa_calculation.py. The script calls no_noise_lists on the
    reproduction's annotations first (printed under the label 'Original Paper:') and on the original annotations
    second; the counts are mapped by that call order, not by the labels (D114)."""
    up = Path(ctx.root("src"))
    with _workdir({"data": up / ANN / "data"}, path_entry=up / ANN):
        text = _run(up / ANN / "iaa_calculation.py")
    counts = [int(c) for c in re.findall(r"Number of scores that were not filtered: (\d+)", text)]
    if len(counts) != 8:
        raise RuntimeError(f"expected 8 counts, got {counts}:\n" + text[-2000:])
    out = {}
    for k, d in enumerate(DIMS):
        out[f"cleaned_ours_{d}"], out[f"cleaned_original_{d}"] = counts[k], counts[4 + k]
    blocks = {"Original IAA scores:": "alpha_total_original", "Original IAA scores (cleaned):": "alpha_cleaned_original",
              "Our IAA scores:": "alpha_total_ours", "Our IAA scores (cleaned):": "alpha_cleaned_ours"}
    for head, key in blocks.items():
        i = text.index(head + "\n")
        seg = text[i + len(head) + 1:]
        for d in DIMS:
            out[f"{key}_{d}"] = float(re.search(rf"^{d}: (-?[\d.]+)", seg, re.M).group(1))
    return out


def _corr(script: str, key: str, ctx) -> dict:
    up = Path(ctx.root("src"))
    with _workdir({"data": up / ANN / "data"}, path_entry=up / ANN):
        text = _run(up / ANN / script)
    out = {f"{key}_{d}": float(v) for d, v in re.findall(r"^(\w+) correlation (-?[\d.]+)", text, re.M)}
    if len(out) != 4:
        raise RuntimeError(f"expected 4 correlations, got {out}:\n" + text[-2000:])
    return out


def corr_orig(cfg, ctx):
    """Table 4, row 1: originalVpresent_corr.py."""
    return _corr("originalVpresent_corr.py", "orig_vs_ours", ctx)


def corr_ablation(cfg, ctx):
    """Table 4, row 2: ablation_corr.py."""
    return _corr("ablation_corr.py", "ours_vs_ablation", ctx)

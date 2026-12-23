"""Harness for ReScience C (Casco-Rodriguez 2025, [Re] The Discriminative Kalman Filter for Bayesian Filtering with
Nonlinear and Nongaussian Models; repository Josuelmet/Discriminative-Kalman-Filter-4.5-Python).

Executes the code cells of the authors' notebook Paper_Script_45.ipynb unmodified, in order, from the preprocessed
Flint data the authors deposited (flint-data-preprocessing/procd_*.npy). The only substitution is the seed value on
the line `seed = 42`, which the README instructs users to change ("run ... with nine additional different seed
values"); the task's configuration supplies it. Plots are written to a scratch directory. Returned: the normalised
RMSE and MAAE of the Kalman baseline per trial and averaged over the first six trials, and every method's percentage
relative to the Kalman filter (the quantities of the article's Tables 2-5).
"""
from __future__ import annotations

import contextlib
import io
import json
import os
import re
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("MPLBACKEND", "Agg")
METHODS = ["DKF_NW", "DKF_GP", "DKF_NN", "LSTM", "DKF_LSTM", "NW", "GP", "NN", "EKF", "UKF"]


def run(cfg, ctx):
    src = Path(ctx.root("src"))
    nb = json.loads((src / "Paper_Script_45.ipynb").read_text())
    cells = ["".join(c["source"]) for c in nb["cells"] if c["cell_type"] == "code"]
    seed = int(cfg["seed"])
    cwd = os.getcwd()
    with tempfile.TemporaryDirectory() as td:
        os.symlink(src / "flint-data-preprocessing", Path(td) / "flint-data-preprocessing")
        os.chdir(td)
        sys.path.insert(0, str(src))
        g = {"__name__": "__main__", "display": lambda *a, **k: None}
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                for code in cells:
                    code = re.sub(r"^seed = 42\b", f"seed = {seed}", code, flags=re.M)
                    exec(compile(code, str(src / "Paper_Script_45.ipynb"), "exec"), g)
        finally:
            os.chdir(cwd)
            sys.path.remove(str(src))
            import matplotlib.pyplot as plt
            plt.close("all")
    nrmse, maae = g["nrmse"], g["maae"]
    out = {"nrmse_csv": nrmse.to_csv(), "maae_csv": maae.to_csv()}  # the files the notebook saves (results/*_{seed}.csv)
    for name, tab in (("nrmse", nrmse), ("maae", maae)):
        for row in tab.index:
            tag = row if isinstance(row, str) else f"t{int(row) + 1}"  # trial number = run index + 1
            k = float(tab.loc[row, "K"])
            out[f"{name}_K_{tag}"] = k
            for m in METHODS:
                if m in tab.columns:
                    v = tab.loc[row, m]
                    try:
                        out[f"{name}_{m}_rel_{tag}"] = 100.0 * (float(v) / k - 1.0)
                    except (TypeError, ValueError):
                        pass
    return out


def aggregate(cfg, ctx):
    """Tables 4-5: executes the authors' Paper_additional_tables.ipynb over the per-seed result files."""
    src = Path(ctx.root("src"))
    nb = json.loads((src / "Paper_additional_tables.ipynb").read_text())
    cells = ["".join(c["source"]) for c in nb["cells"] if c["cell_type"] == "code"]
    cwd = os.getcwd()
    with tempfile.TemporaryDirectory() as td:
        res = Path(td) / "results"
        res.mkdir()
        for task in cfg["seed_tasks"]:
            up = ctx.input(task)
            seed = cfg["seeds"][task]
            (res / f"nrmse_{seed}.csv").write_text(up["nrmse_csv"])
            (res / f"maae_{seed}.csv").write_text(up["maae_csv"])
        os.chdir(td)
        g = {"__name__": "__main__", "display": lambda *a, **k: None}
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                for code in cells:
                    exec(compile(code, str(src / "Paper_additional_tables.ipynb"), "exec"), g)
        finally:
            os.chdir(cwd)
    out = {"n_seeds": int(g["N"])}
    for name in ("nrmse", "maae"):
        tab = g[name]
        for row in tab.index:
            tag = row.replace("Trial ", "t").replace("Average", "avg")
            for col in tab.columns:
                v = float(tab.loc[row, col])
                out[f"{name}_{col}_{tag}"] = v if col == "K" else 100.0 * v
    return out

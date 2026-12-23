"""Harness for ReScience C 9.2 #1 (Omeragic and Duranovic 2023, [Re] G-Mixup: Graph Data Augmentation for Graph
Classification; repository eomeragic1/g-mixup-reproducibility).

Tables 1-4 of the article are aggregates of the deposited training logs, computed by the repository's analysis
notebooks: experiment_3_analysis.ipynb (Tables 1-2, from results/train_log_exp3_2nd_file.csv; groupby Dataset, Model,
Aug), experiment_6-1_analysis.ipynb (Table 3, label corruption, from results/train_log_exp4.csv) and
experiment_6-2_analysis.ipynb (Table 4, topology corruption, from results/train_log_exp5.csv). The GNN training runs
that produced the logs (31.7 CPU-h + 157 GPU-h) are out of scope (corpus protocol, amendment 2).

One task per notebook. The harness executes the notebook's own code cells 0-4 (imports, dtypes/converters, read_csv,
head, the groupby/agg cell that yields `grouped`) with the working directory src/ as in the repository, and returns
every cell of `grouped`: TestAcc mean and std (scaled to percent, as printed in the article) and, for Tables 3-4,
the mean Time (seconds). Cells after 4 (loss curves for figures, device time totals) do not feed the tables.
"""
from __future__ import annotations

import contextlib
import io
import json
import os
from pathlib import Path

os.environ.setdefault("MPLBACKEND", "Agg")

CELLS = [0, 1, 2, 3, 4]


def analysis(cfg, ctx):
    src = Path(ctx.root("src"))
    nb = json.loads((src / "src" / f"{cfg['notebook']}.ipynb").read_text())
    code = ["".join(c["source"]) for c in nb["cells"] if c["cell_type"] == "code"]
    cwd = os.getcwd()
    os.chdir(src / "src")
    g = {"__name__": "__main__"}
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            for k in CELLS:
                exec(compile(code[k], f"{cfg['notebook']}.ipynb[{k}]", "exec"), g)
    finally:
        os.chdir(cwd)
        import matplotlib.pyplot as plt
        plt.close("all")
    grouped = g["grouped"]
    out = {}
    for idx, row in grouped.iterrows():
        idx = idx if isinstance(idx, tuple) else (idx,)
        if not row[("TestAcc", "count_nonzero")] > 0:  # unobserved category combination
            continue
        k = "_".join(str(x).strip() for x in idx)
        out[f"{k}_acc_mean"] = 100 * float(row[("TestAcc", "mean")])
        out[f"{k}_acc_sd"] = 100 * float(row[("TestAcc", "std")])
        out[f"{k}_n"] = float(row[("TestAcc", "count_nonzero")])
    if "Time" in grouped.columns.get_level_values(0):
        # Average runtime per method and dataset (Tables 3-4 report one runtime per row, over all corruption rates)
        res = g["results"]
        by = [c for c in ("Type", "Aug", "Dataset") if c in res.columns]
        for idx, v in res.groupby(by, observed=True)["Time"].mean().items():
            idx = idx if isinstance(idx, tuple) else (idx,)
            out["_".join(str(x).strip() for x in (idx if "Type" in by else (idx[1], idx[0]))) + "_time_mean"] = float(v)
    return out

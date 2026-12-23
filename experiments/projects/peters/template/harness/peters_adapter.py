"""Harness for ReScience C 8.2 (Peters et al. 2022, [Re-] Reproducing 'Fair Selective Classification via Sufficiency';
repository MLRC2022FSCS/FSCS).

Table 1 of the article (area under the accuracy-coverage curve and area between the group precision curves, for the
reproduced baseline and sufficiency models on Adult, CelebA and Civil Comments) is computed by the repository's
plot.ipynb from the deposited evaluation results Results/<dataset>.pkl and Results/<dataset>_base.pkl (the README:
"To recreate the plots and tables, open plot.ipynb, fill in the name of the desired dataset in the designated cell and
run the notebook"). Model training/evaluation (main.py, needs the datasets and the pretrained models from Google
Drive) is out of scope (corpus protocol, amendment 2).

One task per dataset. The harness executes the notebook's own code cells 0 and 2-4 and 8 (imports; the designated
dataset cell, with dataset_name set to the task's dataset as the README instructs; metrics; the area computations),
skipping the IPython magics of cell 1 (its dataset_params dict is executed) and the plotting cells 5-7, with the
repository root as working directory, and returns the four areas the notebook prints.
"""
from __future__ import annotations

import contextlib
import io
import json
import os
import re
from pathlib import Path

os.environ.setdefault("MPLBACKEND", "Agg")


def table1(cfg, ctx):
    src = Path(ctx.root("src"))
    nb = json.loads((src / "plot.ipynb").read_text())
    code = ["".join(c["source"]) for c in nb["cells"] if c["cell_type"] == "code"]
    cell1 = "\n".join(l for l in code[1].splitlines() if not l.lstrip().startswith("%"))
    assert code[2].count("dataset_name = 'Adult'") == 1, "notebook dataset cell changed"
    cell2 = code[2].replace("dataset_name = 'Adult'", f"dataset_name = {cfg['dataset']!r}")
    cells = [(0, code[0]), (1, cell1), (2, cell2), (3, code[3]), (4, code[4]), (8, code[8])]
    cwd = os.getcwd()
    os.chdir(src)
    g = {"__name__": "__main__"}
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            for k, s in cells:
                exec(compile(s, f"plot.ipynb[{k}]", "exec"), g)
    finally:
        os.chdir(cwd)
        import matplotlib.pyplot as plt
        plt.close("all")
    return {"auc_acc_base": float(g["area_under_groups_base"]), "auc_acc_suff": float(g["area_under_groups"]),
            "abc_prec_base": float(g["area_between_groups_base"]), "abc_prec_suff": float(g["area_between_groups"])}

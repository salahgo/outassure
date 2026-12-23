"""Harness for ReScience C 5.2 #3 (Bardi, von Baussnern, Gjiriti 2019, [Re] Learning Neural PDE Solvers with Convergence
Guarantees; repository francescobardi/pde_solver_deep_learned).

Table 2 of the article (ratios trained solver / existent Jacobi solver of FLOPS, CPU time and #iterations, mean and
standard deviation over 20 test problems, for K = 1..5 layers, grid sizes 32 and 64 and the two geometries) is produced
by the notebook nnpde/main.ipynb, section "Model testing": cell 17 calls agg_for_layer for l in range(1, 6), which
trains the K-layer solver on the 50 problem instances of the Setup cells (seed 9, 16x16 grid, Adadelta, at most 1000
epochs) and tests it with nb_tests = 20; cell 19 prints the table (mean and std of each ratio per K, grid size, shape).

One task per K. The harness executes the notebook's own code cells in order: imports (1), Setup (2, 3),
grid_search_wrapper (4), the Model-testing definitions (16) and cell 17 with its loop range(1, 6) narrowed to the
task's K (textual substitution, asserted to match). Each model is seeded by its constructor (random_seed = 9), so a
K-task computes exactly what the K-th iteration of the notebook loop computes. Cells 5-15 (learning-rate search, loss
plots, bigger-grid demo, domain plots, error curves) do not feed Table 2 and are skipped; cell 0 only widens the
notebook display. Cell 19 cannot run as written (it reads the column 'nb iters ratio', which only cell 20 creates, and
uses tuple column indexing removed in pandas 2), so the harness adds that column as cell 20 does and computes the same
groupby mean/std. Paths are relative as in the notebook (../report/data, ../report/figs) inside a scratch directory.
"""
from __future__ import annotations

import contextlib
import io
import json
import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("MPLBACKEND", "Agg")

CELLS = [1, 2, 3, 4, 16]
LOOP = "for l in range(1, 6)]"
METRICS = {"FLOPS ratio": "flops", "CPU time ratio": "cpu", "nb iters ratio": "iters"}


def layer(cfg, ctx):
    K = int(cfg["nb_layers"])
    src = Path(ctx.root("src"))
    nb = json.loads((src / "nnpde" / "main.ipynb").read_text())
    code = ["".join(c["source"]) for c in nb["cells"] if c["cell_type"] == "code"]
    assert code[17].count(LOOP) == 1, "notebook cell 17 changed: loop over layers not found"
    cells = [(k, code[k]) for k in CELLS] + [(17, code[17].replace(LOOP, f"for l in range({K}, {K + 1})]")), (18, code[18])]
    cwd = os.getcwd()
    pkg = str(src / "nnpde")
    with tempfile.TemporaryDirectory() as td:
        for d in ("nnpde", "report/data", "report/figs"):
            (Path(td) / d).mkdir(parents=True)
        os.chdir(Path(td) / "nnpde")
        sys.path.insert(0, pkg)
        g = {"__name__": "__main__"}
        try:
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                for k, s in cells:
                    exec(compile(s, f"main.ipynb[{k}]", "exec"), g)
        finally:
            os.chdir(cwd)
            sys.path.remove(pkg)
            import matplotlib.pyplot as plt
            plt.close("all")
    raw = g["raw"]
    raw["nb iters ratio"] = raw["nb iters trained solver"] / raw["nb iters existent solver"]  # as notebook cell 20
    t = raw.groupby(["nb_layers", "grid_size", "shape"])[list(METRICS)].agg(["mean", "std"])  # as notebook cell 19
    out = {}
    for (nl, grid, shape), row in t.iterrows():
        assert int(nl) == K
        for col, short in METRICS.items():
            for stat in ("mean", "std"):
                out[f"g{int(grid)}_{shape}_{short}_{stat}"] = float(row[(col, stat)])
    if len(out) != 24:
        raise RuntimeError(f"expected 24 Table 2 values for K={K}, got {len(out)}")
    return out

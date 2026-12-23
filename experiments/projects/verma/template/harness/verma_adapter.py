"""Harness for ReScience C 7.2 #24 (Verma et al. 2021, [Re] Explaining Groups of Points in Low-Dimensional
Representations; repository elfrink1/FACT).

Runs the authors' synthetic-data experiment (experiments/Synthetic/Synthetic.ipynb) with `run = True`, i.e. the TGT
explanations are recomputed instead of loaded from the deposited .npy files: the deposited data (x.npy,
x_modified.npy) and the deposited pretrained autoencoder (Models/best.pt) are used as in the notebook, KMeans with
the authors' deposited KMeans labels (kmeans.pkl), the best of 10 TGT trials (configs/tgt.json, lambda_global = 1.5) by mean correctness, and the
notebook's epsilon search. The notebook does not seed torch; the harness seeds numpy and torch with the replicate
seed (declared harness-level control), so the task is stochastic across seeds.
"""
from __future__ import annotations

import contextlib
import io
import json
import os
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

os.environ.setdefault("MPLBACKEND", "Agg")


def _setup(ctx):
    src = Path(ctx.root("src"))
    if str(src) not in sys.path:
        sys.path.insert(0, str(src))
    import numpy as np
    import torch
    np.random.seed(ctx.seed)
    torch.manual_seed(ctx.seed)
    return src, np, torch


def _epsilon(Explain, model, means, centers, x, indices, np, torch):
    ex = Explain(model, means, centers, use_scaling=False)
    for e in np.linspace(0, 2.0, num=100).tolist():
        mean_, min_, max_ = ex.eval_epsilon(torch.tensor(x), indices, e)
        if mean_ >= 0.95 and min_ >= 0.95 and max_ >= 0.95:
            return e
    return 0


def _run(ctx, modified: bool, scaling: bool):
    src, np, torch = _setup(ctx)
    syn = src / "experiments" / "Synthetic"
    cwd = os.getcwd()
    with tempfile.TemporaryDirectory() as td, contextlib.redirect_stdout(io.StringIO()):
        os.chdir(td)  # TGT writes ./explanation
        try:
            from Model import Model
            from eldr.plotter.myplot import plot_groups
            from eldr.explain.explain_cs import Explain
            x = np.load(syn / "x.npy")
            model = Model.Initialize("autoencoder", x, pretrained_path=str(src / "Models" / "best.pt"))
            rep = model.Encode(x)
            # The notebook fits KMeans(random_state=100) on the representation. Current scikit-learn finds the same
            # partition but numbers the clusters differently, and every explanation is indexed by cluster number; the
            # authors deposited their fitted model (kmeans.pkl), whose numbering the article's tables use.
            import pickle
            labels = pickle.load(open(syn / "kmeans.pkl", "rb")).labels_
            means, centers, indices = plot_groups(x, rep.numpy(), 4, labels, name="rep.png")
            epsilon = _epsilon(Explain, model, means, centers, x, indices, np, torch)
            if modified:
                xm = np.load(syn / "x_modified.npy")
                repm = model.Encode(xm)
                means, centers, indices = plot_groups(xm, repm.numpy(), 4, labels, name="mod.png")
                x = xm
            config = SimpleNamespace(**json.load(open(src / "configs" / "tgt.json")))
            config.lambda_global = 1.5
            best, best_val = None, -1.0
            for _ in range(10):
                ex = Explain(model, means, centers, use_scaling=scaling)
                if scaling:
                    deltas, gamma, _tgt = ex.explain(config)
                    a, b = ex.metrics(torch.tensor(x), indices, deltas, epsilon, logit_gammas=gamma)
                else:
                    deltas, _tgt = ex.explain(config)
                    gamma = None
                    a, b = ex.metrics(torch.tensor(x), indices, deltas, epsilon)
                val = float(np.mean(a))
                if val > best_val:
                    best_val, best = val, (np.asarray(deltas, float), None if gamma is None else np.asarray(gamma, float),
                                           np.asarray(a, float), np.asarray(b, float))
        finally:
            os.chdir(cwd)
    deltas, gamma, a, b = best
    out = {"epsilon": float(epsilon), "mean_correctness": best_val}
    for i in range(deltas.shape[0]):
        for j in range(deltas.shape[1]):
            out[f"delta_{i}_{j + 1}"] = float(deltas[i, j])
    if gamma is not None:
        for j in range(gamma.shape[1]):
            out[f"gamma_0_{j + 1}"] = float(gamma[0, j])
    out.update({"cr_0_1": float(a[0, 1]), "cv_0_1": float(b[0, 1]), "cr_1_0": float(a[1, 0]), "cv_1_0": float(b[1, 0])})
    return out


def synth(cfg, ctx):
    return _run(ctx, modified=False, scaling=False)


def mod_tgt(cfg, ctx):
    return _run(ctx, modified=True, scaling=False)


def mod_scaling(cfg, ctx):
    return _run(ctx, modified=True, scaling=True)

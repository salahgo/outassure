"""Harness for ReScience C 8.2 #32 (Petcu et al. 2022, replication of "Fairness and Bias in Online Selection";
repository pimpraat/FACT-Ai). Calls the authors' functions unmodified (D111).

* secretary: `secretary_experiments.synthetic_experiment` / `unbalanced_synthetic_experiment` (20,000 repetitions
  each), then Table 1's two ratios exactly as `secretary_experiments_results.ipynb` computes them:
  picked = (20000 - MCSA no-picks) / (20000 - SCSA no-picks); max = sum(MCSA max picks) / sum(SCSA max picks).
* prophet_uniform: `prophet.run_experiment(alg, reps, "uniform", n_candidates)` for the six algorithms; the mean
  chosen value with None picks as 0 (Table 2, Uniform row).
* prophet_binomial: the means of the deposited 100k-experiment value files the authors' notebook loads for the
  binomial case "due to computational time" (Table 2, Binomial row).
The replicate seed seeds Python's and numpy's generators (the code itself draws unseeded).
"""
from __future__ import annotations

import contextlib
import io
import os
import random
import sys
from collections import Counter
from pathlib import Path

import numpy as np

ALGS = ["FairGeneralProphet", "FairIIDProphet", "SC", "EHKS", "CFHOV", "DP"]
KEYS = ["FairPA", "FairIID", "SC", "EHKS", "CFHOV", "DP"]


@contextlib.contextmanager
def _in(path: Path):
    cwd = os.getcwd()
    sys.path.insert(0, str(path))
    os.chdir(path)
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            yield
    finally:
        os.chdir(cwd)
        sys.path.remove(str(path))


def secretary(cfg, ctx):
    random.seed(ctx.seed)
    np.random.seed(ctx.seed)
    with _in(Path(ctx.root("src")) / "python implementation" / "secretary"):
        import secretary_experiments as S
        res_sa, res_scsa, res_mcsa = getattr(S, cfg["experiment"])()
    count = lambda r: (Counter(i.color for i in r), Counter(i.color for i in r if i.ismax))
    scsa, mcsa = count(res_scsa), count(res_mcsa)
    return {"picked_ratio": (20000 - mcsa[0][-1]) / (20000 - scsa[0][-1]),
            "max_ratio": sum(mcsa[1].values()) / sum(scsa[1].values()),
            "n_runs": len(res_mcsa)}


IMAGE = "outassure/petcu-py39:1"


def prophet_uniform(cfg, ctx):
    """Runs in the pinned container (D112): prophet.py imports only with numpy < 1.23. Opaque to the tracer."""
    import json
    import subprocess
    src = Path(ctx.root("src")).resolve()
    here = Path(__file__).resolve().parent
    cmd = ["docker", "run", "--rm", "--network", "none", "-u", f"{os.getuid()}:{os.getgid()}",
           "-e", "OMP_NUM_THREADS=1", "-e", "OPENBLAS_NUM_THREADS=1", "-e", "MKL_NUM_THREADS=1", "-e", "HOME=/tmp",
           "-v", f"{src}:/src:ro", "-v", f"{here}:/h:ro", IMAGE,
           "python", "/h/petcu_adapter.py", "prophet_uniform", str(int(cfg["reps"])), str(int(cfg["n_candidates"])),
           str(int(ctx.seed))]
    out = subprocess.run(cmd, capture_output=True, text=True, timeout=3000)
    if out.returncode != 0 or "@@RESULT@@" not in out.stdout:
        raise RuntimeError(out.stdout[-1500:] + "\n" + out.stderr[-3000:])
    return json.loads(out.stdout.split("@@RESULT@@")[1])


def _prophet_uniform_native(reps: int, n_candidates: int, seed: int, src: Path) -> dict:
    random.seed(seed)
    np.random.seed(seed)
    out = {}
    with _in(src / "python implementation" / "prophet"):
        import prophet as P
        for alg, key in zip(ALGS, KEYS):
            _, values = P.run_experiment(alg, reps, "uniform", n_candidates)
            out[key] = float(np.mean(values))
    return out


if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "prophet_uniform":
    import json
    res = _prophet_uniform_native(int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]), Path("/src"))
    print("@@RESULT@@" + json.dumps(res) + "@@RESULT@@")


def prophet_binomial(cfg, ctx):
    data = Path(ctx.root("src")) / "python implementation" / "prophet" / "data"
    return {k: float(np.mean(np.load(data / f"{k}_values100k.npy", allow_pickle=True).astype(float))) for k in KEYS}

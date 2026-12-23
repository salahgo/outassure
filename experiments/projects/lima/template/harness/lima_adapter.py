"""Harness for ReScience C 9.1 #3 (Lima et al. 2023, replication of Joglekar et al. 2018; repository
ViniciusLima94/ReScience-Joglekar). Runs the authors' code unmodified (D113).

Table 4 (average firing rates) is printed by `main.py` protocol 4, which calls `fig4_5_6.simulate` four times:
weak/async, strong/async, weak/sync, strong/sync. A task executes `main.py 4 <threads>` through runpy, with
`fig4_5_6.simulate` wrapped so that only the task's call (index `call`) simulates. The other calls return
placeholders, which main.py only prints. The split is exact: every call reseeds numpy
(`setParams.get_params_spiking_model`) and NEST (`ResetKernel`, `rng_seed`).
Outputs: rate_E and rate_I, the 6th and 7th values `simulate` returns (spikes after the transient per neuron per s).
"""
from __future__ import annotations

import contextlib
import io
import math
import os
import runpy
import sys
from pathlib import Path


def rates(cfg, ctx):
    code = Path(ctx.root("src")) / "code"
    k, threads = int(cfg["call"]), int(cfg["threads"])
    os.environ["MPLBACKEND"] = "Agg"
    cwd, argv = os.getcwd(), sys.argv
    sys.path.insert(0, str(code))
    os.chdir(code)
    got: dict = {}
    try:
        import fig4_5_6
        original = fig4_5_6.simulate
        calls: list = []

        def one_call(*args, **kwargs):
            i = len(calls)
            calls.append(kwargs)
            if i == k:
                res = original(*args, **kwargs)
                got["res"] = res
                return res
            return (None, None, None, None, None, math.nan, math.nan)

        fig4_5_6.simulate = one_call
        sys.argv = ["main.py", "4", str(threads)]
        log = io.StringIO()
        try:
            with contextlib.redirect_stdout(log):
                runpy.run_path(str(code / "main.py"), run_name="__main__")
        except SystemExit as e:  # argparse rejects the protocol or thread count
            raise RuntimeError(f"main.py exited with {e.code}: {log.getvalue()[-1500:]}") from None
        finally:
            fig4_5_6.simulate = original
    finally:
        sys.argv = argv
        os.chdir(cwd)
        sys.path.remove(str(code))
    if "res" not in got:
        raise RuntimeError(f"main.py protocol 4 made {len(calls)} simulate calls; call {k} was not reached")
    res = got["res"]
    return {"rate_E": float(res[5]), "rate_I": float(res[6]), "n_calls": len(calls),
            "simtime": float(calls[k].get("simtime", math.nan)), "seed": int(calls[k].get("seed", -1))}

"""Harness for the CODECHECK 2021-001 case (Edinburgh, Eglen & Ercole, causality indices review).

Runs the authors' analysis script `causality-review-code/misc_ci.py` unmodified (via runpy, as `python misc_ci.py
--fig F --tab T`) in a scratch directory that links the deposited simulation data, and returns
  * for tables: every number of the generated LaTeX table, keyed by method and column,
  * for figures: the SHA-256 of each generated PDF (SOURCE_DATE_EPOCH fixes PDF metadata).
"""
from __future__ import annotations

import hashlib
import os
import re
import runpy
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("MPLBACKEND", "Agg")
os.environ["SOURCE_DATE_EPOCH"] = "0"


def _key(s: str) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "_", s).strip("_")


def _parse_table(txt: str) -> dict:
    out, method = {}, None
    for ln in txt.strip().splitlines():
        cells = [c.strip() for c in ln.rstrip("\\ ").split("&")]
        if cells[0]:
            method = _key(cells[0].replace("$^{(1)}$", "1").replace("$^{(2)}$", "2"))
        if len(cells) > 2 and "langle" in cells[1]:  # Table III layout
            kind = "mu" if "langle\\mu" in cells[1] else "sigma"
            out[f"{method}__{kind}"] = float(cells[1].split("=")[1])
            fn = "f" if kind == "mu" else "g"
            for j, c in enumerate(cells[3:], start=1):
                out[f"{method}__{fn}{j}"] = float(c)
        else:  # Table S.II layout: mean (sd) per column
            for j, c in enumerate(cells[1:], start=1):
                m = re.match(r"([-0-9.eE]+)\s*\(([-0-9.eE]+)\)", c)
                if m:
                    out[f"{method}__c{j}_mean"] = float(m.group(1))
                    out[f"{method}__c{j}_sd"] = float(m.group(2))
    return out


def run(cfg, ctx):
    src = Path(ctx.root("src"))
    script = src / "causality-review-code" / "misc_ci.py"
    with tempfile.TemporaryDirectory() as td:
        os.symlink(src / "simulation-data", Path(td) / "simulation-data")
        (Path(td) / "figures").mkdir()
        cwd, argv = os.getcwd(), sys.argv
        os.chdir(td)
        sys.argv = ["misc_ci.py", "--fig", cfg["fig"], "--tab", cfg["tab"]]
        sys.path.insert(0, str(script.parent))
        try:
            runpy.run_path(str(script), run_name="__main__")
        finally:
            os.chdir(cwd)
            sys.argv = argv
        out = {}
        for p in sorted((Path(td) / "figures").iterdir()):
            if p.suffix == ".txt":
                out.update(_parse_table(p.read_text()))
            elif p.suffix == ".pdf":
                out[f"sha_{p.stem}"] = hashlib.sha256(p.read_bytes()).hexdigest()[:20]
    import matplotlib.pyplot as plt
    plt.close("all")
    return out

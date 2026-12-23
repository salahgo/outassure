"""Harness for ReScience C 10.1 #1 (Wagner et al. 2025, [Re] When Does Label Smoothing Help?; repository
sdwagner/re-labelsmoothing).

Table 4 of the article (errors of the fully-connected teacher and student networks on MNIST, with and without label
smoothing) is produced by FC_MNIST_Accuracy_IMC_Toy.ipynb. The harness executes that notebook's own code cells in
order, from the start (torch.manual_seed(0), deterministic cuDNN) through the training of the hard-label network, the
dropout teacher, its student, the label-smoothing teacher (alpha = 0.1) and its student, then the notebook's four
evaluation cells for Table 4 (whose printed errors are returned). Cells that train the alpha = 0.05/0.15/0.3 networks
and evaluate calibration (Tables 2-3) come after these in the notebook and are not needed for Table 4; they are not
executed (criterion 3 of the corpus protocol: Table 4 fits the GPU budget, Tables 2-3 do not). MNIST is read from a
shared download cache (torchvision layout), linked as ./data.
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
import outassure as _outassure  # noqa: E402

DATA = Path(_outassure.__file__).resolve().parents[2] / "data" / "raw" / "torchvision" / "data"  # shared MNIST cache
CELLS = list(range(0, 10)) + [20, 21, 22, 23]  # code-cell indices (see module docstring)
KEYS = {"Error for teacher network using Dropout": "teacher_dropout_err",
        "Error for teacher network using Label smoothing (alpha = 0.1)": "teacher_ls_err",
        "Error for student network with teacher network using Dropout": "student_dropout_err",
        "Error for student network with teacher network using Label smoothing (alpha = 0.1)": "student_ls_err"}


def kd(cfg, ctx):
    src = Path(ctx.root("src"))
    nb = json.loads((src / "FC_MNIST_Accuracy_IMC_Toy.ipynb").read_text())
    code = ["".join(c["source"]) for c in nb["cells"] if c["cell_type"] == "code"]
    cwd = os.getcwd()
    buf = io.StringIO()
    with tempfile.TemporaryDirectory() as td:
        for d in ("models/FC_MNIST_Accuracy_IMC", "models/FC_MNIST_Toy_Distillation", "figures"):
            (Path(td) / d).mkdir(parents=True)
        os.symlink(DATA, Path(td) / "data")
        os.chdir(td)
        sys.path.insert(0, str(src))
        g = {"__name__": "__main__"}
        try:
            with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(io.StringIO()):
                for k in CELLS:
                    exec(compile(code[k], f"FC_MNIST_Accuracy_IMC_Toy.ipynb[{k}]", "exec"), g)
        finally:
            os.chdir(cwd)
            sys.path.remove(str(src))
            import matplotlib.pyplot as plt
            plt.close("all")
    out = {}
    for line in buf.getvalue().splitlines():
        m = re.match(r"(.*): ([0-9.]+)%$", line.strip())
        if m and m.group(1) in KEYS:
            out[KEYS[m.group(1)]] = float(m.group(2))
    missing = set(KEYS.values()) - set(out)
    if missing:
        raise RuntimeError(f"Table 4 errors not printed: {sorted(missing)}")
    return out

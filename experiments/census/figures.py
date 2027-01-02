"""Figure 2 of the article from the records.  -> paper/figures/fig_sizes.{pdf,eps,png}"""
import json
import math
import os
from pathlib import Path

os.environ["SOURCE_DATE_EPOCH"] = "1798156800"  # the same bytes in every run
import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
S = json.loads((ROOT / "results/stable/summary.json").read_text())
plt.rcParams.update({"font.family": "serif", "font.serif": ["STIXGeneral"], "mathtext.fontset": "stix", "font.size": 8, "pdf.fonttype": 42, "ps.fonttype": 42, "axes.linewidth": .6})
C = {"cran": "Documentation examples", "articles": "Replication scripts"}
pos = lambda v: round(math.log10(v + 1), 5)  # noqa: E731  place on the axis; the logarithms of numpy and matplotlib differ in the last digit between processors
have = [c for c in C if c in S and S[c]["sizes"]]
fig, ax = plt.subplots(1, len(have), figsize=(3.45, 1.95), sharey=True, squeeze=False)
for a, c in zip(ax[0], have):
    z = np.array(S[c]["sizes"])
    y = np.arange(1, len(z) + 1) / len(z) * 100
    a.step([pos(v) for v in np.sort(z[:, 0]).tolist()], y, where="post", color="#16847A", lw=1.4, label="least stable")
    a.step([pos(v) for v in np.sort(z[:, 1]).tolist()], y, where="post", color="#C8501A", lw=1.4, ls=(0, (4, 1.5)), label="all suggested")
    t = [0, 1, 3, 10, 30, 100, 300]
    a.set_xticks([pos(v) for v in t], [str(v) for v in t])
    a.minorticks_off()
    a.set_xlim(0, pos(419))
    a.set_ylim(0, 100)
    a.set_title(f"{C[c]} ({len(z):,})", fontsize=8)
    a.set_xlabel("packages added", fontsize=8)
    a.grid(axis="y", color="#e2e6ea", lw=.5)
    a.set_axisbelow(True)
    for q in ("top", "right"):
        a.spines[q].set_visible(False)
ax[0][0].set_ylabel("scripts (%)", fontsize=8)
ax[0][0].text(pos(3.6), 45, "least\nstable", color="#16847A", fontsize=7.5, va="center", linespacing=.95)
ax[0][0].text(pos(51), 38, "all\nsuggested", color="#C8501A", fontsize=7.5, va="center", linespacing=.95)
fig.tight_layout(pad=.3, w_pad=.8)
out = ROOT / "paper/figures"
out.mkdir(exist_ok=True)
for e in ("pdf", "eps", "png"):
    fig.savefig(out / f"fig_sizes.{e}", dpi=300, metadata={"CreationDate": None} if e == "pdf" else None)

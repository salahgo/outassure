"""Plot of the added packages from the records.  -> paper/figures/fig_additions.{pdf,eps,png}, results/stable/ecdf.csv"""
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
plt.rcParams.update({"font.family": "sans-serif", "font.sans-serif": ["DejaVu Sans"], "font.size": 8, "pdf.fonttype": 42, "ps.fonttype": 42, "axes.linewidth": .7, "axes.edgecolor": "#172B42", "text.color": "#172B42", "axes.labelcolor": "#172B42", "xtick.color": "#172B42", "ytick.color": "#172B42"})
C = (("cran", "a", "Documentation examples"), ("articles", "b", "Replication scripts"))
POLICY = (("First-open policy", "#325F91", "-", 1.45), ("All suggestions", "#526274", (0, (4, 2.5)), 1.35))
pos = lambda v: round(math.log10(v + 1), 5)  # noqa: E731  place on the axis; the logarithms of numpy and matplotlib differ in the last digit between processors
T = [0, 1, 3, 10, 30, 100, 300]
fig, ax = plt.subplots(1, 2, figsize=(7.0, 2.55), sharey=True)
rows = ["collection,policy,packages,scripts,percent"]
for a, (c, letter, title) in zip(ax, C):
    z = S[c]["sizes"]
    assert all(len(r) == 2 and min(r) >= 0 for r in z) and len(z) == S[c]["added"]
    assert [float(np.median([r[j] for r in z])) for j in (0, 1)] == [float(S[c]["packages added"][0]), float(S[c]["packages suggested"][0])]
    for j, (name, color, style, width) in enumerate(POLICY):
        v = sorted(r[j] for r in z)
        k = sorted(set(v))
        y = [round(100 * sum(q <= x for q in v) / len(v), 4) for x in k]
        rows += [f"{c},{name},{x},{v.count(x)},{p}" for x, p in zip(k, y)]
        a.plot([pos(x) for x in [0, *k, 419]], [0 if k[0] else y[0], *y, 100], drawstyle="steps-post", color=color, ls=style, lw=width, label=name, solid_capstyle="butt", dash_capstyle="butt", clip_on=False)
    a.set_xticks([pos(v) for v in T], [str(v) for v in T])
    a.minorticks_off()
    a.set_xlim(0, pos(419))
    a.set_ylim(0, 100)
    a.set_yticks(range(0, 101, 20))
    a.set_title(f"{letter}  {title} (n = {len(z):,})", fontsize=9, loc="left")
    a.set_xlabel("Packages added")
    a.grid(axis="y", color="#CDD5DF", lw=.4)
    a.set_axisbelow(True)
    for q in ("top", "right"):
        a.spines[q].set_visible(False)
ax[0].set_ylabel("Scripts at or below count (%)")
fig.legend(*ax[0].get_legend_handles_labels(), loc="lower center", ncols=2, frameon=False, handlelength=4, fontsize=8.5)
fig.tight_layout(pad=.3, w_pad=1.6, rect=(0, .09, 1, 1))
(ROOT / "results/stable/ecdf.csv").write_text("\n".join(rows) + "\n")
out = ROOT / "paper/figures"
out.mkdir(exist_ok=True)
for e in ("pdf", "eps", "png"):
    fig.savefig(out / f"fig_additions.{e}", dpi=300, metadata={"CreationDate": None} if e == "pdf" else None)

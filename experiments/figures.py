"""Empirical figures and generated tables of the paper (all numbers from results).  Specification: research/takeover/figure-design-specification.md"""
import json
import os
from pathlib import Path

os.environ.setdefault("SOURCE_DATE_EPOCH", "1798675200")  # fixed date in the files: rebuilding changes nothing
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from scipy.stats import beta  # noqa: E402

R = Path(__file__).resolve().parents[1]
M = R / "paper"
F = M / "figures"
MM = 1 / 25.4
CONS, DEPA, VIOL, UNCE, INK = "#24557A", "#16847A", "#C8501A", "#8A929C", "#263238"
plt.rcParams.update({"font.family": "STIXGeneral", "mathtext.fontset": "stix", "font.size": 8.5, "axes.titlesize": 9, "axes.labelsize": 8.5, "xtick.labelsize": 8, "ytick.labelsize": 8.5, "text.color": INK,
                     "axes.labelcolor": INK, "xtick.color": INK, "ytick.color": INK, "axes.edgecolor": INK, "axes.linewidth": .6, "xtick.major.width": .6, "ytick.major.width": 0, "pdf.fonttype": 42, "ps.fonttype": 42})


def cp(k, n):
    return (0. if k == 0 else beta.ppf(.025, k, n - k + 1), 1. if k == n else beta.ppf(.975, k + 1, n - k))


def clean(a):
    for s in ("top", "right", "left"):
        a.spines[s].set_visible(False)
    a.tick_params(axis="y", length=0)


def save(fig, name):
    F.mkdir(exist_ok=True)
    meta = {"CreationDate": None}
    fig.savefig(F / f"{name}.pdf", metadata=meta)
    fig.savefig(F / f"{name}.eps")
    fig.savefig(F / f"{name}.png", dpi=600)
    plt.close(fig)


def forest(a, y, k, n, color, marker, label, filled=True, dx=None):
    lo, hi = cp(k, n)
    a.plot([100 * lo, 100 * hi], [y, y], color=color, lw=1.3, solid_capstyle="butt", zorder=2)
    a.plot(100 * k / n, y, marker, color=color, ms=5.2, mfc=color if filled else "white", mew=1.1, zorder=3)
    a.text(100 * hi + (dx or 0), y, label, va="center", ha="left", fontsize=8)


def main():
    P = json.loads((R / "results/cran/pooled.json").read_text())
    t, S = P["total"], P["samples"]
    n = t["packages"]
    # --- prevalence: 180 x 54 mm, two panels -------------------------------------------------
    fig, (a, b) = plt.subplots(1, 2, figsize=(180 * MM, 58 * MM), gridspec_kw={"width_ratios": [1.25, 1], "wspace": .34, "left": .185, "right": .985, "top": .8, "bottom": .185})
    for y, k, c, mk, fl, lab in ((3, t["packages_beyond"], UNCE, "D", True, "missing content\nrequested"), (2, t["failed_packages"], UNCE, "s", True, "error"),
                                 (1, t["silent_packages"], CONS, "o", True, "altered output,\nnormal exit"), (0, t["no_notice"], VIOL, "o", False, r"$\hookrightarrow$ without notice")):
        forest(a, y, k, n, c, mk, f"{k}  ({100 * k / n:.1f}%)", fl, .7)
        a.text(-.02, y, lab, transform=a.get_yaxis_transform(), ha="right", va="center", fontsize=8.5)
    a.set_yticks([])
    a.set_ylim(-.6, 3.6)
    a.set_xlim(0, 31)
    a.set_xlabel("packages with at least one such script (%)")
    a.set_title(f"(a) All samples, n = {n:,}", loc="left", fontweight="bold", pad=17)
    clean(a)
    for i, q in enumerate(S):
        y = 3 - i
        forest(b, y + .16, q["silent_packages"], q["packages"], CONS, "o", f"{q['silent_packages']}/{q['packages']}", True, .15)
        forest(b, y - .18, q["no_notice"], q["packages"], VIOL, "o", f"{q['no_notice']}/{q['packages']}", False, .15)
    b.set_yticks(range(4), ["D", "C", "B", "A"])
    b.set_ylim(-.6, 3.6)
    b.set_xlim(0, 10)
    b.set_xlabel("packages (%)")
    b.set_title("(b) By sample", loc="left", fontweight="bold", pad=17)
    b.legend([Line2D([], [], color=CONS, marker="o", ms=5, lw=1.3), Line2D([], [], color=VIOL, marker="o", mfc="white", ms=5, lw=1.3)], ["altered output", "without notice"], frameon=False, fontsize=8, loc="lower left",
             bbox_to_anchor=(-.03, .97), ncol=2, handlelength=1.6, columnspacing=1.2, borderpad=0)
    clean(b)
    save(fig, "fig_prevalence")
    # --- tests: 180 x 50 mm, two panels --------------------------------------------------------
    I = P["islands"]
    fig, (a, b) = plt.subplots(1, 2, figsize=(180 * MM, 50 * MM), gridspec_kw={"width_ratios": [1.25, 1], "wspace": .16, "left": .13, "right": .985, "top": .8, "bottom": .21})
    for y, k in ((2, "one"), (1, "two"), (0, "three")):
        q = I[k]
        o, d, u = 100 * q["prefix"], 100 * q["islands"], 100 * q["same"]
        a.plot([o, d], [y, y], color=UNCE, lw=1.6, zorder=1)
        a.plot(o, y, "s", color=CONS, ms=6, zorder=3)
        a.plot(d, y, "o", color=DEPA, ms=6.4, zorder=3)
        a.plot([u, u], [y - .24, y + .24], color=INK, lw=1.3)
        a.text(o - 1.3, y, f"{o:.0f}", ha="right", va="center", color=CONS)
        a.text(d + 1.4, y, f"{d:.0f}", ha="left", va="center", color=DEPA)
        a.text((o + d) / 2, y + .13, f"+{d - o:.0f}", ha="center", va="bottom", fontsize=8, color=INK)
        a.text(u + 1, y, f"{u:.0f}", ha="left", va="center")
        lo, hi = cp(q["wrong_packages"], q["packages"])
        b.plot([100 * lo, 100 * hi], [y, y], color=VIOL, lw=1.3)
        b.plot(100 * q["wrong_packages"] / q["packages"], y, "X", color=VIOL, ms=7, mec="white", mew=.5)
        b.text(100 * hi + .4, y, f"{q['wrong_packages']}/{q['packages']}  ({q['wrong']}/{q['scripts']})", va="center", fontsize=8)
    for x in (a, b):
        x.set_ylim(-.55, 2.55)
        clean(x)
    a.set_yticks(range(3), ["Test 3\n(sample D)", "Test 2\n(sample C)", "Test 1\n(sample B)"])
    b.set_yticks(range(3), ["", "", ""])
    a.set_xlim(0, 60)
    b.set_xlim(0, 20)
    a.set_xlabel("certified share of printed lines (%), mean over packages")
    b.set_xlabel("packages with an incorrect certificate (%)")
    a.set_title("(a) Coverage", loc="left", fontweight="bold", pad=17)
    b.set_title("(b) Reliability of the dependency-aware level", loc="left", fontweight="bold", pad=17)
    a.legend([Line2D([], [], color=CONS, marker="s", ls="", ms=5.5), Line2D([], [], color=DEPA, marker="o", ls="", ms=6), Line2D([], [], color=INK, marker="|", ls="", ms=8, mew=1.3)],
             ["observational", "dependency-aware", "limit: unchanged lines"], frameon=False, fontsize=8, loc="lower left", bbox_to_anchor=(-.02, .97), ncol=3, handletextpad=.3, columnspacing=1.3, borderpad=0)
    save(fig, "fig_tests")
    # --- ablation: single column, 88 x 64 mm -----------------------------------------------------
    A = json.loads((R / "results/islands/ablation.json").read_text())
    v = {x["name"]: x for x in A["variants"]}
    seq = [("variables", "program variables only", (-7, 4), "right"), ("+ shared objects, random and graphics state", "+ hidden state", (-6, 1), "right"), ("+ files", "+ files", (-6, 0), "right"),
           ("+ exports of absent packages", "+ exports", (8, -1), "left"), ("+ callers of such methods (final)", "+ methods\n(final)", (0, 9), "center"), ("+ any printing after an absent method (strict)", "strict", (1, 10), "center"),
           ("prefix", "observational", (-14, 22), "left")]
    fig, a = plt.subplots(figsize=(88 * MM, 64 * MM), gridspec_kw={"left": .135, "right": .97, "top": .96, "bottom": .165})
    x, y = [100 * v[k]["coverage"] for k, *_ in seq], [v[k]["wrong_scripts"] for k, *_ in seq]
    a.plot(x, y, color=UNCE, lw=1.1, zorder=1)
    for (k, lab, off, ha), xi, yi in zip(seq, x, y):
        obs = k == "prefix"
        a.plot(xi, yi, "s" if obs else "o", color=CONS if obs else DEPA, ms=6, mfc="white" if "strict" in k else None, mew=1.2, zorder=3)
        a.annotate(lab, (xi, yi), xytext=off, textcoords="offset points", ha=ha, va="center" if off[1] < 9 else "bottom", fontsize=8, linespacing=.95, bbox={"fc": "white", "ec": "none", "pad": .6}, zorder=2)
    u = 100 * v["unchanged"]["coverage"]
    a.axvline(u, color=INK, lw=.8, ls=(0, (4, 3)), zorder=0)
    a.text(u - .8, 36, "unchanged lines", rotation=90, ha="right", va="center", fontsize=8)
    a.set_xlim(8, 56)
    a.set_ylim(-4, 100)
    a.set_xlabel("certified share of printed lines (%)")
    a.set_ylabel(f"scripts with an incorrect certificate (of {A['scripts']})")
    a.spines[["top", "right"]].set_visible(False)
    a.tick_params(axis="y", length=2.5, width=.6)
    save(fig, "fig_ablation")
    # --- tables ------------------------------------------------------------------------------------
    pc = lambda q, d=1: f"{100 * q:.{d}f}"  # noqa: E731
    num = lambda q: f"{q:,}".replace(",", "{,}")  # noqa: E731
    dev = I["dev"]
    role = ["RQ1, RQ2; development for RQ3", "RQ1, RQ2; test 1", "RQ1, RQ2; test 2", "RQ1, RQ2; test 3 (final)"]
    so = [dev["scripts"], I["one"]["scripts"], I["two"]["scripts"], I["three"]["scripts"]]
    L = [f"CRAN sample {c} & random & {q['packages']} & {num(q['examples'])} & {q['reads_beyond']} & {w} & {r} \\\\" for c, q, w, r in zip("ABCD", S, so, role)]
    J = json.loads((R / "results/jss/summary.json").read_text())
    s0 = json.loads((R / "results/summary.json").read_text())
    fl = lambda T: sum(T[m]["flagged"] for m in ("shadow", "guarded"))  # noqa: E731
    L += [r"\addlinespace", f"Python projects & all usable & {len(s0['sizes'])} & {sum(z['tasks'] for z in s0['sizes'].values())}$^{{a}}$ & {num(fl(s0['all']))}$^{{b}}$ & -- & RQ2; takeover of projects \\\\",
          f"R projects with articles & random & {J['analysed']} & {J['scripts']}$^{{a}}$ & {num(fl(J['table']['all']))}$^{{b}}$ & {J['table']['all']['shadow']['flagged'] + J['table']['all']['guarded']['flagged']}$^{{b}}$ & RQ2; takeover of projects \\\\",
          f"Generated programs & random & -- & {s0['generated']['n']} & {s0['generated']['shadow_flagged']} & {s0['generated']['n']} & RQ2; check of the monitor \\\\", r"\bottomrule",
          r"\multicolumn{7}{@{}l}{\scriptsize $^{a}$ Experiments of the published projects. $^{b}$ Runs with a refused query, over all versions and packages.}\\"]
    (M / "tab_corpora.tex").write_text("\n".join(L) + "\n")
    L = []
    for i, (k, c) in enumerate((("one", "B"), ("two", "C"), ("three", "D")), 1):
        q = I[k]
        g = q["gain"]
        L.append(f"{i} & {c} & {pc(q['prefix'])} & {pc(q['islands'])} & {pc(g[0])} ({pc(g[1])}--{pc(g[2])}) & {pc(q['same'])} & " + " & ".join(f"{a}/{b} ({pc(a / b)})" for a, b in ((q['wrong'], q['scripts']), (q['wrong_packages'], q['packages']), (q['extended_wrong'], q['extended']), (q['extended_wrong_packages'], q['extended_packages']))) + r" \\")
    (M / "tab_tests.tex").write_text("\n".join(L) + "\n\\bottomrule\n")
    L = []
    for c, q in list(zip("ABCD", S)) + [("All", t)]:
        ci = lambda k: f"{k} ({pc(k / q['packages'])}; {pc(cp(k, q['packages'])[0])}--{pc(cp(k, q['packages'])[1])})"  # noqa: E731
        if c == "All":
            L.append(r"\addlinespace")
        L.append(f"{c} & {num(q['sample'])} & {num(q['packages'])} & {num(q['examples'])} & {q['packages_beyond']} & {q['failed_packages']} & {ci(q['silent_packages'])} & {ci(q['no_notice'])} \\\\")
    (M / "tab_samples.tex").write_text("\n".join(L) + "\n\\bottomrule\n")
    nm = {"prefix": "Whole store (observational level)", "variables": "Program variables only", "unchanged": "Lines that did not change (limit)"}
    L = [f"{nm.get(x['name'], x['name'][0].upper() + x['name'][1:] if x['name'][0] != '+' else x['name'])} & {pc(x['coverage'])} & {pc(x['lo'])}--{pc(x['hi'])} & {x['certified_scripts'] if x['name'] != 'unchanged' else '--'} & "
         f"{x['wrong_scripts'] if x['name'] != 'unchanged' else '--'} & {x['wrong_packages'] if x['name'] != 'unchanged' else '--'} \\\\" for x in A["variants"]]
    (M / "tab_ablation.tex").write_text("\n".join(L) + "\n\\bottomrule\n")
    print("figures and tables written")


if __name__ == "__main__":
    main()

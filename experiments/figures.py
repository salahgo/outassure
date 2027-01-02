"""Empirical figures and generated tables of the paper (all numbers from results).  Specification: research/takeover/figure-design-specification.md"""
import json
import os
import re
from pathlib import Path

os.environ.setdefault("SOURCE_DATE_EPOCH", "1798070400")  # fixed date in the files: rebuilding changes nothing
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from scipy.stats import beta  # noqa: E402

R = Path(__file__).resolve().parents[1]
M = R / "paper/printed_output"
F = M / "figures"
MM = 1 / 25.4
CONS, DEPA, VIOL, UNCE, INK = "#24557A", "#126E63", "#B24712", "#8A929C", "#263238"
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
    t, S, I = P["total"], P["samples"], P["islands"]
    AD = R / "results/audit149"
    n = t["packages"]
    pc = lambda q, d=1: f"{100 * q:.{d}f}"  # noqa: E731
    num = lambda q: f"{q:,}".replace(",", "{,}")  # noqa: E731
    # --- outcomes: 180 x 58 mm, two panels --------------------------------------------------------
    ar = json.loads((R / "results/articles/summary.json").read_text())
    ap = ar["all"]
    fig, (a, b) = plt.subplots(1, 2, figsize=(180 * MM, 58 * MM), gridspec_kw={"width_ratios": [1.45, 1], "wspace": .36, "left": .18, "right": .985, "top": .772, "bottom": .205})
    for axis in (a, b):
        axis.grid(axis="x", color="#E4E8EC", linewidth=.55)
        axis.set_axisbelow(True)
    for y, k, r, lab in ((3, t["packages_beyond"], ap["requesting"], "reference requests\noptional content"), (2, t["failed_packages"], ap["fails"], "default run fails"),
                         (1, t["silent_packages"], ap["altered"], "altered output,\nnormal exit"), (0, t["no_notice"], ap["no message"], "altered with no\npackage message")):
        forest(a, y + .19, k, n, CONS, "o", f"{k}  ({100 * k / n:.1f}%)", True, .8)
        forest(a, y - .19, r["articles"], ap["articles"], VIOL, "s", f"{r['articles']}  ({100 * r['articles'] / ap['articles']:.1f}%)", False, .8)
        a.text(-.02, y, lab, transform=a.get_yaxis_transform(), ha="right", va="center", fontsize=8, linespacing=1.0)
    a.set_yticks([])
    a.set_ylim(-.6, 3.6)
    a.set_xlim(0, 60)
    a.set_xlabel("packages or articles with at least one such script (%)")
    a.set_title("(a) Outcomes by study population", loc="left", fontweight="bold", pad=17)
    a.legend([Line2D([], [], color=CONS, marker="o", ms=5, lw=1.3), Line2D([], [], color=VIOL, marker="s", mfc="white", ms=5, lw=1.3)], [f"{n:,} CRAN packages (samples A\u2013D)", f"{ap['articles']} published articles"], frameon=False, fontsize=8, loc="lower left",
             bbox_to_anchor=(-.02, .97), ncol=2, handlelength=1.6, columnspacing=1.2, borderpad=0)
    clean(a)
    for i, q in enumerate(S):
        y = 3 - i
        forest(b, y + .19, q["silent_packages"], q["packages"], CONS, "o", f"{q['silent_packages']}/{q['packages']}", True, .15)
        forest(b, y - .19, q["no_notice"], q["packages"], DEPA, "s", f"{q['no_notice']}/{q['packages']}", False, .15)
    b.set_yticks(range(4), ["D", "C", "B", "A"], linespacing=1.0)
    b.set_ylim(-.6, 3.6)
    b.set_xlim(0, 10)
    b.set_xlabel("packages (%)")
    b.set_title("(b) Altered output by sample", loc="left", fontweight="bold", pad=17)
    b.legend([Line2D([], [], color=CONS, marker="o", ms=5, lw=1.3), Line2D([], [], color=DEPA, marker="s", mfc="white", ms=5, lw=1.3)], ["altered output", "no message"], frameon=False, fontsize=8, loc="lower left",
             bbox_to_anchor=(-.03, .97), ncol=2, handlelength=1.6, columnspacing=1.2, borderpad=0)
    clean(b)
    save(fig, "fig_prevalence")
    # --- rules: 180 x 70 mm, two aligned dot plots --------------------------------------------------
    A = json.loads((AD / "variants.json").read_text())
    v = {x["name"]: x for x in A["variants"]}
    seq = [("observation", "Completed before refusal"), ("base only", "Base R only after refusal"), ("strict", "Strict print rule"), ("final", "Final analysis"), ("+ methods", "Omit callers of missing methods"),
           ("+ exports", "Also omit missing methods"), ("+ files", "Also omit missing package exports"), ("+ state", "Also omit files"), ("variables", "Program variables only")]
    fig, (a, b) = plt.subplots(1, 2, figsize=(180 * MM, 70 * MM), sharey=True, gridspec_kw={"width_ratios": [1.35, 1], "wspace": .07, "left": .27, "right": .985, "top": .81, "bottom": .156})
    for i, (k, _) in enumerate(seq):
        y = len(seq) - 1 - i
        x, z, w = 100 * v[k]["issued"][0], 100 * v[k]["correct"][0], v[k]["wrong_scripts"]
        c, mk = (CONS, "s") if k == "observation" else (DEPA, "o")
        for q in (a, b):
            q.axhline(y, color="#E3E7EA", lw=.6, zorder=0)
        a.plot([z, x], [y, y], color=c, lw=1.1, zorder=1)
        a.plot(x, y, mk, color=c, ms=4.5, zorder=3)
        a.plot(z, y, mk, color=c, ms=8 if abs(x - z) < .6 else 6, mfc="white", mew=1.1, zorder=2)
        a.text(79, y, f"{x:.1f} / {z:.1f}", va="center", ha="right", fontsize=8)
        b.plot(w, y, "X" if w else "o", color=VIOL, ms=6.5, mfc=VIOL if w else "white", mew=.6 if w else 1.1, mec="white" if w else VIOL, zorder=3)
        b.text(w + 4.5, y, str(w), va="center", fontsize=8)
    for axis in (a, b):
        axis.axhspan(4.55, 5.45, facecolor="#DEF1EE", zorder=-1)
        axis.axhline(4.5, color=UNCE, lw=.8)
    u = 100 * A["unchanged"][0]
    a.axvline(u, color=INK, lw=.8, ls=(0, (4, 3)), zorder=0)
    a.text(u - .8, len(seq) - 1.5, f"exact text\n{u:.1f}%", ha="right", va="center", fontsize=8, bbox={"fc": "white", "ec": "none", "pad": .8})
    a.set_yticks(range(len(seq)), [s[1] for s in seq][::-1])
    a.set_ylim(-.6, len(seq) - .4)
    a.set_xlim(0, 80)
    a.set_xticks(range(0, 61, 10))
    a.text(79, len(seq) - .42, "all / filtered", ha="right", va="bottom", fontsize=8)
    b.set_xlim(-5, 108)
    a.set_xlabel("certified lines (%), mean over packages")
    b.set_xlabel("scripts with a false certificate (count)")
    a.set_title(f"(a) Coverage, retrospective, samples A\u2013D", loc="left", fontweight="bold", pad=15)
    b.set_title(f"(b) Errors among {A['scripts']} scripts", loc="left", fontweight="bold", pad=15)
    a.legend([Line2D([], [], color=INK, marker="o", ls="", ms=5.5), Line2D([], [], color=INK, marker="o", ls="", ms=5.5, mfc="none")], ["all issued", "filtered"], frameon=False, fontsize=8, loc="lower left", bbox_to_anchor=(-.02, .975), ncol=2, handletextpad=.3, columnspacing=1.3, borderpad=0)
    clean(a)
    clean(b)
    save(fig, "fig_ablation")
    # --- tables ------------------------------------------------------------------------------------
    so = [I[k]["scripts"] for k in ("dev", "one", "two", "three")]
    J = json.loads((R / "results/jss/summary.json").read_text())
    s0 = json.loads((R / "results/summary.json").read_text())
    rows = [json.loads(l) for d in ("", "skip400", "skip800", "skip1200") for l in open(R / "results/cran" / d / "rows.jsonl")]
    jr = [r for f in sorted((R / "results/jss/rows").glob("*.jsonl")) if "v087" not in f.name for r in map(json.loads, open(f))]
    jm = [r for r in jr if r["mode"] in ("shadow", "guarded") and r.get("status")]
    fl = lambda T, k: sum(T[m][k] for m in ("shadow", "guarded"))  # noqa: E731
    L = [r"\setlength{\tabcolsep}{2.4pt}\begin{tabular}{@{}llrrrr@{}}", r"\toprule", r"Subjects & Role & Units & Scripts & Request- & With \\", r" & & & & ing & output \\", r"\midrule"]
    for c, q, w, r in zip("ABCD", S, so, ("development", "test 1", "test 2", "test 3")):
        L.append(f"CRAN, sample {c} & {r} & {q['packages']} & {num(q['examples'])} & {q['reads_beyond']} & {w} \\\\")
    L += [f"Published articles & test 4 & {ar['all']['articles']} & {ar['all']['scripts']} & {ar['all']['requesting']['scripts']} & {ar['test']['scripts']} \\\\",
          r"\addlinespace[4pt]", r" & & & Experi- & Monitored & With \\", r" & & & ments & runs & refusal \\", r"\addlinespace",
          f"Python projects & later versions & {len(s0['sizes'])} & {sum(z['tasks'] for z in s0['sizes'].values())} & {num(fl(s0['all'], 'n'))} & {num(fl(s0['all'], 'flagged'))} \\\\",
          f"R projects & later versions & {J['analysed']} & {len({(r['case'], r['exp']) for r in jm})} & {num(fl(J['table']['all'], 'n'))} & {num(fl(J['table']['all'], 'flagged'))} \\\\",
          f"Generated programs & check & -- & {s0['generated']['n']} & {s0['generated']['n']} & {s0['generated']['shadow_flagged']} \\\\", r"\bottomrule", r"\end{tabular}"]
    (M / "tab_corpora.tex").write_text("\n".join(L) + "\n")
    macros = dict(re.findall(r"\\newcommand\{\\(\w+)\}\{(.*)\}", (M / "numbers.tex").read_text()))
    Y = json.loads((AD / "yield.json").read_text())
    L = [r"\begin{tabular}{@{}llrrrrrrrrr@{}}", r"\toprule", r" & & \multicolumn{5}{c}{Coverage (\% of lines)} & \multicolumn{2}{c}{False certificate} & \multicolumn{2}{c}{False, if coverage was added} \\",
         r"Test & Sample & Completed- & Issued & Gain (95\,\% & Without & No flagged & Scripts & Packages & Scripts & Packages (95\,\% \\", r" & & step baseline & & interval) & detected errors & difference & & & & interval, \%) \\", r"\midrule"]
    for i, (k, c) in enumerate((("one", "B"), ("two", "C"), ("three", "D")), 1):
        q, y = I[k], Y[c]
        g = y["gain_issued"]
        lo, hi = cp(q["wrong_packages"], q["extended_packages"])
        L.append(f"{i} & {c} & {pc(y['observation'][0])} & {pc(y['issued'][0])} & {pc(g[0])} ({pc(g[1])}--{pc(g[2])}) & {pc(y['correct'][0])} & {macros['unflagged' + c]} & {q['wrong']}/{q['scripts']} & {q['wrong_packages']}/{q['packages']} & "
                 f"{q['extended_wrong']}/{q['extended']} & {q['extended_wrong_packages']}/{q['extended_packages']} ({pc(lo)}--{pc(hi)}) \\\\")
    x = ar["test"]
    cv, (ws, wp) = x["coverage"], x["false_with_gain"]
    lo, hi = cp(wp, cv["gain_packages"])
    pc1 = lambda v: f"{v:.1f}"  # noqa: E731  (these values are percentages already)
    L += [r"\addlinespace", f"4 & Articles & {pc1(cv['baseline'])} & {pc1(cv['coverage'])} & {pc1(cv['gain'])} ({pc1(cv['gain_ci'][0])}--{pc1(cv['gain_ci'][1])}) & {pc1(x['correct'])} & {pc1(x['unchanged'])} & {cv['false_scripts']}/{cv['scripts']} & {cv['false_packages']}/{cv['packages']} & "
          f"{ws}/{cv['gain_scripts']} & {wp}/{cv['gain_packages']} ({pc(lo)}--{pc(hi)}) \\\\"]
    (M / "tab_tests.tex").write_text("\n".join(L) + "\n\\bottomrule\n\\end{tabular}\n")
    L = []
    for c, q in [*zip("ABCD", S), ("All", t)]:
        ci = lambda k: f"{k} ({pc(k / q['packages'])}; {pc(cp(k, q['packages'])[0])}--{pc(cp(k, q['packages'])[1])})"  # noqa: E731
        if c == "All":
            L.append(r"\addlinespace")
        L.append(f"{c} & {num(q['sample'])} & {num(q['packages'])} & {num(q['examples'])} & {q['packages_beyond']} & {q['failed_packages']} & {ci(q['silent_packages'])} & {ci(q['no_notice'])} \\\\")
    (M / "tab_samples.tex").write_text("\n".join(L) + "\n\\bottomrule\n")
    L = []
    for k, lab in seq:
        x = v[k]
        L.append(f"{lab[0].upper() + lab[1:]} & {pc(x['issued'][0])} ({pc(x['issued'][1])}--{pc(x['issued'][2])}) & {pc(x['correct'][0])} & {x['wrong_scripts']} & {x['wrong_packages']} \\\\")
    (M / "tab_ablation.tex").write_text("\n".join(L) + "\n\\bottomrule\n")
    B = json.loads((AD / "boundary.json").read_text())["cases"]
    esc = lambda x: x[0].upper() + x[1:]  # noqa: E731
    cell = lambda c: f"{esc(c['case'])} & \\texttt{{{c['status'].replace('-', 'a').replace('x', 'f')}}} & {'yes' if c['default_altered'] else 'no'}"  # noqa: E731
    h = (len(B) + 1) // 2
    L = [r"\begin{tabular}{@{}llc@{\hspace{9mm}}llc@{}}", r"\toprule", r"Mechanism & Status & Default & Mechanism & Status & Default \\", r"\midrule"]
    for i in range(h):
        L.append(cell(B[i]) + " & " + (cell(B[i + h]) if i + h < len(B) else "& &") + r" \\")
    (M / "tab_boundary.tex").write_text("\n".join(L) + "\n\\bottomrule\n\\end{tabular}\n")
    print("figures and tables written")


if __name__ == "__main__":
    main()

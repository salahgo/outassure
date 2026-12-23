"""Harness for the ReScience replication of Qian et al. (2014).

Runs the upstream figure-generator functions headless and extracts the plotted traces, so the
code under test is exactly the code that produced the published figures.
"""
from __future__ import annotations

import os

os.environ.setdefault("MPLBACKEND", "Agg")
import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from scipy.signal import argrelmax  # noqa: E402


def _lines(fn, *args, **kw):
    plt.figure()
    fn(*args, **kw)
    out = []
    for ax in plt.gcf().axes:
        for ln in ax.lines:
            out.append((np.asarray(ln.get_xdata(), float), np.asarray(ln.get_ydata(), float)))
    plt.close("all")
    return out


def _spikes(t, v, after=0.0, thr=-40.0):
    idx = argrelmax(v)[0]
    idx = idx[(v[idx] > thr) & (t[idx] > after)]
    return idx


def fig1b(cfg, ctx):
    from generators import figure_1

    t, i_na = _lines(figure_1.figure_1b, "B")[0]
    # pulses every 100 ms: minimum current within each 100-ms window
    mins = [float(np.min(i_na[(t >= k) & (t < k + 100)])) for k in range(0, 500, 100)]
    return {"first_min": mins[0], "last_min": mins[-1], "mins": mins}


def fig1d(cfg, ctx):
    from generators import figure_1

    t, v = _lines(figure_1.figure1d, "D", panel=cfg["panel"])[0]
    sp = _spikes(t, v)
    return {"peak_mean": float(np.mean(v[sp])), "trough": float(np.min(v)), "n_spikes": int(len(sp)),
            "period_ms": float(np.mean(np.diff(t[sp]))) if len(sp) > 1 else float("nan")}


def fig2a(cfg, ctx):
    from generators import figure_2

    t, v = _lines(figure_2.figure2a, "A")[0]
    return {"block_potential": float(v[-1]), "n_spikes_after": int(len(_spikes(t, v, 2000.0)))}


def fig3a(cfg, ctx):
    from generators import figure_3

    lines = _lines(figure_3.figure3a, "A1", ix=0)
    t, v = max(lines, key=lambda l: len(l[0]))  # the voltage trace
    sp = _spikes(t, v, 2000.0)
    return {"block_potential": float(v[-1]), "n_spikes_after": int(len(sp)),
            "last_spike_ms": float(t[sp[-1]]) if len(sp) else float("nan")}


def fig6(cfg, ctx):
    from generators import figure_6

    t, v = _lines(figure_6.figure6, "A1", cfg["channel"], cfg["version"])[0]
    ix = np.where(t > 7500)[0][0]
    return {"block_potential": float(v[ix]), "n_spikes_after": int(len(_spikes(t, v, 2000.0)))}

"""Harness for VADER (Hutto & Gilbert, ICWSM 2014).

Calls whatever VADER implementation the research state contains:
* 2016+ versions: ``vaderSentiment.vaderSentiment.SentimentIntensityAnalyzer`` (Python 3);
* the 2014 published artifact / early repository versions: module ``vaderSentiment`` with a
  ``sentiment(text)`` function, written for Python 2 -> executed in a pinned ``python:2.7-slim``
  container (an opaque subprocess from the tracer's point of view).

Metrics: Pearson r between compound score and ground-truth mean rating; 3-class
(positive/neutral/negative) classification with thresholds +-0.05 on the compound score.
The paper does not state how ground-truth classes or "overall" P/R/F1 were derived; several
reasonable variants are computed and reported (protocol ambiguity, see E1).
"""
from __future__ import annotations

import json
import math
import os
import subprocess
from pathlib import Path

PY2_IMAGE = "python@sha256:6c1ffdff499e29ea663e6e67c9b6b9a3b401d554d2c9f061f9a45344e3992363"  # resolved via docker image inspect (2026-11-18)
PY2_IMAGE_TAG = "python:2.7-slim"


def _read_corpus(path: Path):
    ids, gt, texts = [], [], []
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            parts = line.rstrip("\n").split("\t", 2)
            if len(parts) < 3:
                continue
            ids.append(parts[0])
            gt.append(float(parts[1]))
            texts.append(parts[2])
    return ids, gt, texts


def _find_impl(src: Path):
    pkg = src / "vaderSentiment" / "vaderSentiment.py"
    if pkg.exists():
        return "pkg", pkg
    top = src / "vaderSentiment.py"
    if top.exists():
        return "top", top
    raise FileNotFoundError("no VADER implementation found in state")


def _is_py3(path: Path) -> bool:
    try:
        compile(path.read_text(encoding="utf-8", errors="replace"), str(path), "exec")
        return True
    except SyntaxError:
        return False


def _scores_py3(kind: str, texts, impl: Path | None = None):
    if kind == "pkg":
        from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer
    else:
        from vaderSentiment import SentimentIntensityAnalyzer  # top-level module, py3 era
    cwd = os.getcwd()
    if impl is not None:
        os.chdir(impl.parent)  # early versions open the lexicon relative to the working directory
    try:
        sia = SentimentIntensityAnalyzer()
    finally:
        os.chdir(cwd)
    return [sia.polarity_scores(t)["compound"] for t in texts]


_PY2_SCRIPT = r"""
import sys, json, os
moddir = os.path.dirname('/src/' + sys.argv[1]) or '/src'
sys.path.insert(0, moddir)  # resolve the module file, not the package of the same name
os.chdir(moddir)
mod = __import__(sys.argv[2])
out = []
for line in open('/corpus'):
    parts = line.rstrip('\n').split('\t', 2)
    if len(parts) < 3:
        continue
    if hasattr(mod, 'SentimentIntensityAnalyzer'):
        s = mod.SentimentIntensityAnalyzer().polarity_scores(parts[2])
    else:
        s = mod.sentiment(parts[2])
    out.append(s['compound'])
sys.stdout.write(json.dumps(out))
"""


def _scores_py2(src: Path, impl: Path, corpus: Path):
    rel = impl.relative_to(src)
    mod = impl.stem
    cmd = ["docker", "run", "--rm", "--network", "none", "-v", f"{src}:/src:ro", "-v", f"{corpus}:/corpus:ro",
           PY2_IMAGE, "python", "-c", _PY2_SCRIPT, str(rel), mod]
    if impl.parent != src:
        cmd[-1] = mod
    out = subprocess.run(cmd, capture_output=True, text=True, check=True, timeout=1200)
    return json.loads(out.stdout)


def _pearson(x, y):
    n = len(x)
    mx, my = sum(x) / n, sum(y) / n
    sxx = sum((a - mx) ** 2 for a in x)
    syy = sum((b - my) ** 2 for b in y)
    sxy = sum((a - mx) * (b - my) for a, b in zip(x, y))
    return sxy / math.sqrt(sxx * syy)


def _cls(v, pos, neg):
    return 1 if v >= pos else (-1 if v <= neg else 0)


def _prf(pred, true, classes=(-1, 0, 1)):
    out = {}
    tot = len(true)
    P, R, F, W = [], [], [], []
    for c in classes:
        tp = sum(1 for p, t in zip(pred, true) if p == c and t == c)
        npred = sum(1 for p in pred if p == c)
        ntrue = sum(1 for t in true if t == c)
        prec = tp / npred if npred else 0.0
        rec = tp / ntrue if ntrue else 0.0
        f = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
        P.append(prec); R.append(rec); F.append(f); W.append(ntrue / tot)
    out["p_macro"], out["r_macro"], out["f1_macro"] = sum(P) / 3, sum(R) / 3, sum(F) / 3
    out["p_weighted"] = sum(p * w for p, w in zip(P, W))
    out["r_weighted"] = sum(r * w for r, w in zip(R, W))
    out["f1_weighted"] = sum(f * w for f, w in zip(F, W))
    out["accuracy"] = sum(1 for p, t in zip(pred, true) if p == t) / tot
    return out


def evaluate(cfg, ctx):
    src = ctx.root("src")
    corpus = ctx.data("gt", cfg["corpus"])
    _, gt, texts = _read_corpus(corpus)
    kind, impl = _find_impl(src)
    try:  # Python-3 implementation: import and run under tracing
        comp = _scores_py3(kind, texts, impl)
        runtime = "py3"
    except SyntaxError:  # Python-2-only implementation: legacy container
        comp = _scores_py2(src, impl, corpus)
        runtime = "py2-container"
    pos, neg = cfg["thresholds"]["pos"], cfg["thresholds"]["neg"]
    scale = cfg["gt_scale"]
    pred = [_cls(c, pos, neg) for c in comp]
    res = {"n": len(comp), "r": _pearson(comp, gt), "runtime": runtime,
           "compound_digest": __import__("hashlib").sha256(json.dumps(comp).encode()).hexdigest()[:16]}
    # ground-truth class variants (protocol not specified in the paper)
    for name, true in {
        "gtnorm": [_cls(g / scale, pos, neg) for g in gt],  # same +-0.05 rule after scaling GT to [-1,1]
        "gtsign": [_cls(g, 1e-12, -1e-12) for g in gt],      # sign of the mean human rating
    }.items():
        m = _prf(pred, true)
        for k, v in m.items():
            res[f"{name}_{k}"] = v
        # "overall F1" as harmonic mean of overall P and R (consistent with Table 4's P/R/F1 triples)
        for agg in ("macro", "weighted"):
            p, r = m[f"p_{agg}"], m[f"r_{agg}"]
            res[f"{name}_hm_{agg}"] = 2 * p * r / (p + r) if p + r else 0.0
    res["f1"] = res["gtnorm_f1_weighted"]  # primary operationalisation, fixed before inspecting results
    return res


EXAMPLES = [
    "VADER is smart, handsome, and funny.", "VADER is smart, handsome, and funny!",
    "VADER is very smart, handsome, and funny.", "VADER is VERY SMART, handsome, and FUNNY.",
    "VADER is VERY SMART, handsome, and FUNNY!!!", "The book was good.", "The book was kind of good.",
    "The plot was good, but the characters are uncompelling and the dialog is not great.",
    "A really bad, horrible book.", "At least it isn't a horrible book.", ":) and :D", "", "Today sux",
    "Today sux!", "Today SUX!", "Today kinda sux! But I'll get by, lol",
]


def examples(cfg, ctx):
    src = ctx.root("src")
    kind, impl = _find_impl(src)
    try:
        comp = _scores_py3(kind, EXAMPLES, impl)
    except SyntaxError:
        return {"skipped": "py2"}
    return {"compounds": comp}

"""Harness for python-louvain (Blondel et al. 2008 method).

Evaluation uses networkx's modularity and a local NMI so that quality metrics do not depend on
the code under test.  Works across python-louvain API generations (random_state / randomize / none).
"""
from __future__ import annotations

import inspect
import json
import math
import random
from collections import Counter

import networkx as nx
import numpy as np


def _algo():
    import community  # upstream package (python-louvain)

    return community


def _partition(G, seed, resolution=1.0):
    c = _algo()
    sig = inspect.signature(c.best_partition).parameters
    kw = {}
    if "resolution" in sig:
        kw["resolution"] = resolution
    if "random_state" in sig:
        kw["random_state"] = seed
    elif "randomize" in sig:
        random.seed(seed); np.random.seed(seed)
        kw["randomize"] = True
    return c.best_partition(G, **kw)


def _q(G, part, resolution=1.0, weight="weight"):
    comms = {}
    for n, k in part.items():
        comms.setdefault(k, set()).add(n)
    return nx.algorithms.community.modularity(G, list(comms.values()), weight=weight, resolution=resolution)


def _disconnected_fraction(G, part):
    comms = {}
    for n, k in part.items():
        comms.setdefault(k, set()).add(n)
    bad = sum(1 for c in comms.values() if len(c) > 1 and not nx.is_connected(G.subgraph(c)))
    return bad / len(comms)


def _nmi(a, b):
    n = len(a)
    ca, cb = Counter(a), Counter(b)
    cab = Counter(zip(a, b))
    mi = sum(v / n * math.log(v * n / (ca[x] * cb[y])) for (x, y), v in cab.items())
    ha = -sum(v / n * math.log(v / n) for v in ca.values())
    hb = -sum(v / n * math.log(v / n) for v in cb.values())
    return 2 * mi / (ha + hb) if ha + hb > 0 else 1.0


GRAPHS = {
    "karate": lambda: nx.karate_club_graph(),
    "lesmis": lambda: nx.les_miserables_graph(),
    "florentine": lambda: nx.florentine_families_graph(),
}


def detect(cfg, ctx):
    G = GRAPHS[cfg["graph"]]()
    if cfg.get("unweighted"):
        G = nx.Graph(G.edges())  # the 2008 paper's networks are unweighted; networkx>=2.x weights karate
    res = cfg.get("resolution", 1.0)
    part = _partition(G, ctx.seed, res)
    return {"q": _q(G, part, res), "ncom": len(set(part.values())),
            "disconnected": _disconnected_fraction(G, part)}


def gen_lfr(cfg, ctx):
    p = cfg["lfr"]
    G = nx.LFR_benchmark_graph(p["n"], p["tau1"], p["tau2"], cfg["mu"], average_degree=p["avg_degree"],
                               min_community=p["min_community"], seed=p["seed"])
    truth = {}
    for n in G.nodes:
        truth[n] = min(G.nodes[n]["community"])
    G.remove_edges_from(nx.selfloop_edges(G))
    path = ctx.artifact("lfr.json")
    path.write_text(json.dumps({"edges": [list(e) for e in G.edges()], "truth": truth}))
    return {"path": str(path), "n": G.number_of_nodes(), "m": G.number_of_edges()}


def detect_lfr(cfg, ctx):
    up = ctx.input(cfg["source"])
    d = json.loads(open(up["path"]).read())
    G = nx.Graph()
    G.add_nodes_from(int(k) for k in d["truth"])
    G.add_edges_from(tuple(e) for e in d["edges"])
    part = _partition(G, ctx.seed)
    nodes = sorted(G.nodes)
    return {"nmi": _nmi([part[n] for n in nodes], [d["truth"][str(n)] for n in nodes]), "q": _q(G, part),
            "ncom": len(set(part.values())), "disconnected": _disconnected_fraction(G, part)}


def known_partition_q(cfg, ctx):
    """Upstream modularity() on the ground-truth karate split (deterministic)."""
    G = nx.karate_club_graph()
    part = {n: (0 if G.nodes[n]["club"] == "Mr. Hi" else 1) for n in G.nodes}
    return {"q": _algo().modularity(part, G)}


def dendrogram(cfg, ctx):
    c = _algo()
    G = GRAPHS[cfg["graph"]]()
    sig = inspect.signature(c.generate_dendrogram).parameters
    kw = {"random_state": ctx.seed} if "random_state" in sig else {}
    dendo = c.generate_dendrogram(G, **kw)
    qs = [_q(G, c.partition_at_level(dendo, lv)) for lv in range(len(dendo))]
    ind = c.induced_graph(c.partition_at_level(dendo, 0), G)
    return {"levels": len(dendo), "q_top": qs[-1], "q_first": qs[0], "induced_nodes": ind.number_of_nodes()}

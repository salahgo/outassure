"""Cheapest package that supports a declared class of edits.

A workflow is a DAG of tasks; task ``t`` reads files ``reads[t]`` (sizes ``size``) and outputs of ``needs[t]`` (sizes
``out``).  The successor may edit any subset of ``editable``.  Every task such an edit can affect, and that some claim
depends on, must stay executable: its files are shipped, and each of its inputs is either shipped as a recorded output
or produced by a task that is executable as well.  All other tasks travel as evidence only (digests and values).

Choosing which inputs to ship and which to recompute is a minimum cut; the same reduction serves run-time reuse in
HELIX (Xin et al., VLDB 2018), here with file sharing, forced nodes and unshippable files (size ``inf``).
"""
from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass
class Plan:
    cost: float                # bytes; inf if no package exists
    execute: frozenset         # tasks shipped executable
    archive: frozenset         # tasks whose output is shipped as an input
    files: frozenset           # files shipped with content


def ancestors(needs: dict, targets) -> set:
    out, todo = set(), list(targets)
    while todo:
        t = todo.pop()
        if t not in out:
            out.add(t)
            todo += needs.get(t, ())
    return out


def affected(needs: dict, reads: dict, editable, claims) -> set:
    """Tasks that an edit of ``editable`` can affect and that a claim depends on."""
    editable = set(editable)
    anc = ancestors(needs, claims)
    hit = {t for t in anc if editable & set(reads[t])}
    grew = True
    while grew:
        new = {t for t in anc - hit if hit & set(needs.get(t, ()))}
        hit |= new
        grew = bool(new)
    return hit


def evaluate(needs, reads, size, out, execute) -> tuple[float, frozenset, frozenset]:
    files = frozenset(f for t in execute for f in reads[t])
    arch = frozenset(p for t in execute for p in needs.get(t, ()) if p not in execute)
    return sum(size[f] for f in files) + sum(out[p] for p in arch), arch, files


def optimal(needs: dict, reads: dict, size: dict, out: dict, editable, claims) -> Plan:
    import networkx as nx

    forced = affected(needs, reads, editable, claims)
    G = nx.DiGraph()
    G.add_nodes_from(["s", "z"])
    for t in ancestors(needs, forced):
        if t in forced:
            G.add_edge("s", ("t", t))  # no capacity attribute = infinite
        for f in reads[t]:
            G.add_edge(("t", t), ("f", f))
            if not math.isinf(size[f]):
                G.add_edge(("f", f), "z", capacity=size[f])
            else:
                G.add_edge(("f", f), "z")
        for p in needs.get(t, ()):
            G.add_edge(("t", t), ("n", p))
            if not math.isinf(out[p]):
                G.add_edge(("n", p), ("t", p), capacity=out[p])
            else:
                G.add_edge(("n", p), ("t", p))
    try:
        cost, (S, _) = nx.minimum_cut(G, "s", "z")
    except nx.NetworkXUnbounded:
        return Plan(math.inf, frozenset(), frozenset(), frozenset())
    ex = frozenset(n[1] for n in S if isinstance(n, tuple) and n[0] == "t")
    c, arch, files = evaluate(needs, reads, size, out, ex)
    assert c <= cost or math.isclose(c, cost, rel_tol=1e-9)
    return Plan(c, ex, arch, files)

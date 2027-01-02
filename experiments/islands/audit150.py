"""Kinds of altered output, results without the stability filter, overlap of dependencies between samples (D150, retrospective, recorded runs).  -> results/audit149/pass2.json"""
import collections
import itertools
import json
import re
from concurrent.futures import ProcessPoolExecutor

import numpy as np

import audit149 as a
from island_study import *  # noqa: F401,F403

NUM = re.compile(r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")
S = (("", "A"), ("skip400", "B"), ("skip800", "C"), ("skip1200", "D"))
rows = [dict(json.loads(l), s=s) for d, s in S for l in open(cran.RES / d / "rows.jsonl")]
used = [r for r in rows if r["used"]]
silent = {(o["package"], o["topic"]) for d, _ in S for o in json.loads((cran.RES / d / "notices.json").read_text()) if not o["notice"]}
txt = lambda P, t, m: cran.text(P.run(t, m)).decode(errors="replace").split("\n")  # noqa: E731


def kind(r):
    P = cran.Pkg(a.ix, r["package"], a.inst)
    ref, out = txt(P, r["topic"], "complete"), txt(P, r["topic"], "default")
    if len(out) == len(ref):
        _, st = cran.stable(P, r["topic"], cran.REPS + cran.MORE)
        d = [i for i in (st if st is not None else range(len(ref))) if ref[i] != out[i]]
        bare = lambda l: " ".join(NUM.sub("#", l).split())  # the width of a column follows its numbers (D164)  # noqa: E731
        k = "numbers" if all(bare(ref[i]) == bare(out[i]) for i in d) else "text"
        t = k == "numbers" and all(re.search(r"(?i)time taken|elapsed", ref[i]) for i in d)  # rule corrected after the first run, see D150
        return "elapsed time" if t else k
    it = iter(ref)
    return "omission" if len(out) < len(ref) and all(l in it for l in out) else "text"


def unfiltered(r):
    """Does the output differ from the first reference execution in any line?"""
    P = cran.Pkg(a.ix, r["package"], a.inst)
    return txt(P, r["topic"], "complete") != txt(P, r["topic"], "default"), txt(P, r["topic"], "complete") != [l.decode(errors="replace") for l in cran.text(P.run(r["topic"], "complete", 1)).split(b"\n")]


def cert(x):
    s, r = x
    P, t = cran.Pkg(a.ix, r["package"], a.inst), r["topic"]
    g, early, _ = run(P, t, "guarded")
    if s in "BC":
        mod = a.frozen_test1 if s == "B" else a.frozen_test2
        g2, e2 = a.events(P, t, mod)
        ok = mod.certify(g2, P.all - P.hard, a.M, a.G, a.X, e2)
    else:
        ok = islands.certify(g, P.all - P.hard, a.M, a.G, a.X, early, P.all)
    q, q2 = run(P, t, "complete", 0)[0], run(P, t, "complete", 1)[0]
    bad = lambda u, v: [i for i in range(min(len(u), len(v))) if ok[i] and (u[i].out != v[i].out or bool(u[i].error) != bool(v[i].error))]  # noqa: E731
    return s, bool(bad(g, q)), bool(bad(q2, q))


def main():
    alt = [r for r in used if r.get("default", {}).get("status") == "ok" and r["default"].get("n_differ")]
    todo = [(s, r) for f, s in (("dev_v3", "A"), ("test_v1", "B"), ("test2_v2", "C"), ("test3", "D")) for r in map(json.loads, open(RES0 / f"{f}.jsonl")) if r["judged"] and r["lines"]]
    req = [r for r in used if r["beyond"] and r["default"]["status"] == "ok"]
    with ProcessPoolExecutor(20) as ex:
        K = list(ex.map(kind, alt, chunksize=2))
        U = list(ex.map(unfiltered, req, chunksize=4))
        C = list(ex.map(cert, todo, chunksize=4))
    res = {"kinds": {"scripts": collections.Counter(K), "without_notice": collections.Counter(k for k, r in zip(K, alt) if (r["package"], r["topic"]) in silent),
                     "packages": {k: len({r["package"] for q, r in zip(K, alt) if q == k}) for k in set(K)}}}
    pk = lambda f: len({r["package"] for r, u in zip(req, U) if f(u)})  # noqa: E731
    res["unfiltered"] = {"requesting_scripts_normal_exit": len(req), "scripts_default_differs": sum(u[0] for u in U), "packages_default_differs": pk(lambda u: u[0]), "scripts_second_reference_differs": sum(u[1] for u in U),
                         "packages_second_reference_differs": pk(lambda u: u[1]), "packages_default_differs_reference_repeats": pk(lambda u: u[0] and not u[1])}
    res["unfiltered_certificates"] = {s: {"scripts": sum(c[0] == s for c in C), "certified_step_differs_from_first_reference": sum(c[1] for c in C if c[0] == s), "same_steps_differ_between_two_references": sum(c[2] for c in C if c[0] == s)} for s in "ABCD"}
    dep = {s: set() for s in "ABCD"}
    pac = {s: {r["package"] for r in rows if r["s"] == s} for s in "ABCD"}
    for r in {r["package"]: r for r in used}.values():
        dep[r["s"]] |= cran.Pkg(a.ix, r["package"], a.inst).all - {r["package"]}
    res["overlap"] = {"dependencies": {s: len(v) for s, v in dep.items()}, "D_shared_with_ABC": len(dep["D"] & (dep["A"] | dep["B"] | dep["C"])), "D_sampled_packages_used_as_dependency_before": len(pac["D"] & (dep["A"] | dep["B"] | dep["C"])),
                      "sampled_packages_disjoint": all(not pac[x] & pac[y] for x, y in itertools.combinations("ABCD", 2))}
    (a.OUT / "pass2.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()

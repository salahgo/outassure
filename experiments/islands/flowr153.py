"""Static slices of flowR as bound on reads (D153, retrospective comparison).  -> results/audit153/flowr.jsonl

The same rule is applied to the scripts of adversarial153.py (-> flowr_against.json).

A step is certified if it precedes the first refusal, or if neither it nor a step in its backward slice was refused a file.  The slice is taken from all nodes of the step.  Nothing is tuned, and there is no rule
for hidden state.  Scripts, runs and scoring are those of steps.jsonl, which has to exist.  flowR (https://github.com/flowr-analysis/flowr) runs from its public image and is not part of this package.
usage: flowr153.py [--jobs 12] | --against     (resumable; slices are kept in the work directory)
"""
import argparse
import collections
import hashlib
import json
import subprocess
from concurrent.futures import ThreadPoolExecutor

import audit149 as a
import runner_check as rc
from island_study import *  # noqa: F401,F403

IMAGE = "eagleoutice/flowr@sha256:3a1560bb4738583510d30639cb7de39e51f5c70139e57962ee76d16ce30615bb"  # flowR 2.17.23
OUT, F = RES0.parent / "audit153", cran.workdir("flowr153")
key = lambda p, t: hashlib.sha256(f"{p}|{t}".encode()).hexdigest()[:16]  # noqa: E731


def query(k, q):
    p = subprocess.run(["docker", "run", "--rm", "--network", "none", "-v", f"{F / 's'}:/s:ro", IMAGE, "--no-ansi", "-e", f":query* {json.dumps(q, separators=(',', ':'))} file:///s/{k}.R"], capture_output=True, text=True, timeout=240)
    t = p.stdout
    return json.loads(t[t.find("{"):t.rfind("}") + 1])


def ranges():
    """Position of every top-level expression, from R's own parser."""
    code = r'''for (f in list.files("/s", full.names = TRUE)) { e <- parse(f, keep.source = TRUE, encoding = "UTF-8"); s <- attr(e, "srcref")
      for (i in seq_along(s)) cat(basename(f), i, s[[i]][c(1, 5, 3, 6)], "\n", sep = "\t") }'''
    o = subprocess.run(["docker", "run", "--rm", "--network", "none", "-v", f"{F / 's'}:/s:ro", cran.IMG, "Rscript", "--vanilla", "-e", code], capture_output=True, text=True, check=True).stdout
    r = collections.defaultdict(list)
    for l in o.splitlines():
        c = l.split("\t")
        r[c[0][:-2]].append(tuple(map(int, c[2:6])))
    return r


def slices(k, st):
    """Step -> steps in its backward slice."""
    f = F / "o" / f"{k}.json"
    if not f.exists():
        within = lambda l, q: (l[0], l[1]) >= (q[0], q[1]) and (l[2], l[3]) <= (q[2], q[3])  # noqa: E731
        pos = {i: v["location"] for i, v in query(k, [{"type": "id-map"}])["id-map"]["idMap"]["k2v"] if isinstance(i, int) and isinstance(v, dict) and v.get("location")}
        step = {i: next((j for j, q in enumerate(st) if within(l, q)), None) for i, l in pos.items()}
        ids = collections.defaultdict(list)
        for i, j in step.items():
            if j is not None:
                ids[j].append(i)
        J, res = sorted(ids), {}
        for b in range(0, len(J), 8):
            part = J[b:b + 8]
            out = list(query(k, [{"type": "static-slice", "criteria": [f"${i}" for i in ids[j]], "noReconstruction": True} for j in part])["static-slice"]["results"].values())
            assert len(out) == len(part), k
            for j, v in zip(part, out):
                res[j] = sorted({step[i] for i in v["slice"]["result"] if isinstance(i, int) and step.get(i) is not None})
        f.write_text(json.dumps(res))
    return {int(i): v for i, v in json.loads(f.read_text()).items()}


def against():
    """The rule on the scripts written against our analysis; statuses as in adversarial.json."""
    res = json.loads((OUT / "adversarial.json").read_text())["against"]
    head = "library(front)\noptions(device.ask.default = FALSE)\nset.seed(1)\n"
    d = F / "against"
    d.mkdir(exist_ok=True)
    out = []
    import adversarial153 as v
    v.build()
    ix = {"front": {"hard": {"aux"}, "sug": {"opt"}, "version": "1.0"}, "opt": {"hard": {"front"}, "sug": set(), "version": "1.0"}, "aux": {"hard": set(), "sug": set(), "version": "1.0"}}
    P = cran.Pkg(ix, "front", {"front", "opt", "aux"})
    for n, c in enumerate(res, 1):
        k = f"against{n}"
        (F / "s" / f"{k}.R").write_text(head + c["script"] + "\n")
    st = ranges()
    for n, c in enumerate(res, 1):
        k = f"against{n}"
        g, early, _ = run(P, f"case{n}", "guarded")
        ref = {i for i, q in enumerate(g) if q.refused}
        sl, first = slices(k, st[k]), min(ref)
        ok = [i < first or (i not in ref and i in sl and not ref & set(sl[i])) for i in range(len(g))][3:]
        out.append({"case": c["case"], "ours": c["status"], "flowr": "".join("-" if not o else "c" if u == w else "x" for o, u, w in zip(ok, c["reference"], c["monitored"]))})
    (OUT / "flowr_against.json").write_text(json.dumps(out, indent=1))
    print("scripts written against our rules: false certificates", sum("x" in o["ours"] for o in out), "ours,", sum("x" in o["flowr"] for o in out), "with the slices of flowR")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--against", action="store_true", help="only the scripts of adversarial153.py")
    p.add_argument("--jobs", type=int, default=12)
    q = p.parse_args()
    jobs = q.jobs
    for d in ("s", "o"):
        (F / d).mkdir(parents=True, exist_ok=True)
    if q.against:
        return against()
    T = rc.todo()
    for _, r in T:
        f = F / "s" / f"{key(r['package'], r['topic'])}.R"
        if not f.exists():
            f.write_text(script(cran.Pkg(a.ix, r["package"], a.inst), r["topic"]))
    st, rec = ranges(), {(r["package"], r["topic"]): r for r in map(json.loads, open(OUT / "steps.jsonl"))}

    def one(x):
        s, r = x
        q, k = rec[r["package"], r["topic"]], key(r["package"], r["topic"])
        n, ref = len(q["certified"]), {i - 1 for i in q["refused"]}
        assert len(st[k]) == n, k
        sl, first = slices(k, st[k]), min(ref, default=n)
        assert set(sl) == set(range(n)) and all(sl.values()), k  # a slice for every step
        ok = [not q["early"] and (i < first or (i not in ref and i in sl and not ref & set(sl[i]))) for i in range(n)]
        return {"sample": s, "package": r["package"], "topic": r["topic"], "certified": "".join("01"[o] for o in ok)}
    with ThreadPoolExecutor(jobs) as ex:
        rows = list(ex.map(one, T))
    (OUT / "flowr.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    print(len(rows), "scripts")


if __name__ == "__main__":
    main()

"""Event prefix and completed-step prefix on the same scripts, with and without the source code that R echoes (D149, post hoc).  -> results/audit149/prefix.json

The prefix study ran `example(topic, echo = TRUE)`, whose output contains the source; the step study evaluates the same script expression by expression without echo.  Echoed lines start with a mark made of the
topic (`topic> `, `topic+ `).  Shares: certified complete lines / lines of the reference, mean over scripts of a package, then over packages.
"""
import collections
import json
import re
from pathlib import Path

import numpy as np

from island_study import *  # noqa: F401,F403

OUT = RES0.parent / "audit149"
ix = cran.index()
inst = {p.name for p in (W / "lib").iterdir() if (p / "DESCRIPTION").exists()}
steps = {(r["package"], r["topic"]): r for f in ("dev_v3", "test_v3", "test2_v3", "test3") for r in map(json.loads, open(RES0 / f"{f}.jsonl"))}
rows = []
for d, s in (("", "A"), ("skip400", "B"), ("skip800", "C"), ("skip1200", "D")):
    for r in map(json.loads, open(cran.RES / d / "rows.jsonl")):
        if not (r["used"] and r["beyond"]):
            continue
        P = cran.Pkg(ix, r["package"], inst)
        g, full = P.run(r["topic"], "guarded"), P.run(r["topic"], "complete")
        ref = cran.text(full).decode(errors="replace").split("\n")[:-1]
        pre = cran.text(g)[:g["certified"]].decode(errors="replace").split("\n")[:-1]
        e = re.compile(r"^\S{1,60}[>+] ?")
        echo = lambda l: bool(re.match(r"^" + re.escape(r["topic"][:6]), l) and e.match(l)) or bool(re.match(r"^[\w.\-]{1,40}[>+] ", l)) or bool(re.match(r"^[\w.\-]{1,40}[>+]$", l))  # noqa: E731
        q = steps.get((r["package"], r["topic"]))
        rows.append({"sample": s, "package": r["package"], "topic": r["topic"], "ref": len(ref), "ref_noecho": sum(not echo(l) and l.strip() != "" for l in ref), "pre": len(pre), "pre_noecho": sum(not echo(l) and l.strip() != "" for l in pre),
                     "step_lines": q["lines"] if q and q["judged"] else None, "step_prefix": q["prefix_lines"] if q and q["judged"] else None})


def share(sel, a, b):
    per = collections.defaultdict(list)
    for r in sel:
        if r[b]:
            per[r["package"]].append(min(1, r[a] / r[b]))
    v = np.array([np.mean(x) for x in per.values()])
    return {"mean": float(v.mean()), "scripts": sum(bool(r[b]) for r in sel), "packages": len(v)}


res = {}
donttest = {(r["package"], r["topic"]) for r in rows if r["step_lines"] and "## No test:" in script(cran.Pkg(ix, r["package"], inst), r["topic"])}  # example() skips this code, the step scripts contain it
errors = sum(any(s.error for s in run(cran.Pkg(ix, r["package"], inst), r["topic"], "complete", 0)[0]) for r in rows if r["step_lines"])
both = [r for r in rows if r["step_lines"] and r["ref_noecho"] and (r["package"], r["topic"]) not in donttest]
res["steps"] = {"scripts_with_output": sum(bool(r["step_lines"]) for r in rows), "with_code_that_example_skips": len(donttest), "reference_step_errors": errors}
res["matched"] = {"scripts": len(both), "packages": len({r["package"] for r in both}), "event_prefix_with_echo": share(both, "pre", "ref"), "event_prefix_without_echo": share(both, "pre_noecho", "ref_noecho"), "completed_steps_without_echo": share(both, "step_prefix", "step_lines")}
for s in "ABCD":
    m = [r for r in rows if r["sample"] == s]
    res[s] = {"requesting": len(m), "nonempty_with_echo": sum(r["pre"] > 0 for r in m), "nonempty_without_echo": sum(r["pre_noecho"] > 0 for r in m), "with_echo": share(m, "pre", "ref"), "without_echo": share(m, "pre_noecho", "ref_noecho")}
res["all"] = {"requesting": len(rows), "nonempty_with_echo": sum(r["pre"] > 0 for r in rows), "nonempty_without_echo": sum(r["pre_noecho"] > 0 for r in rows), "no_reference_output": sum(r["ref"] == 0 for r in rows), "with_echo": share(rows, "pre", "ref"), "without_echo": share(rows, "pre_noecho", "ref_noecho")}
(OUT / "prefix.json").write_text(json.dumps(res, indent=1))
(OUT / "prefix_rows.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
print(json.dumps(res, indent=1))

"""Certified prefixes of the R projects without echoed source code (D149, post hoc; the runs are those of salvage.py).  -> results/audit149/prefix_jss.json"""
import re
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import jsskit
from outassure.record import STRACE_OUT

sys.path.insert(0, str(Path(__file__).parent))  # this directory's run.py, not the first corpus's
from run import MORE, REPS, RES, X  # noqa: E402

jsskit.STRACE = STRACE_OUT
X.argv = lambda self, exp, _a=X.argv: ["stdbuf", "-oL", *_a(self, exp)]  # line-buffered output (D142 A1)
out = []
for rec in map(json.loads, open(RES / "enrol.jsonl")):
    if not rec["enrolled"]:
        continue
    x = X(rec)
    h = rec["versions"][0][0]
    scripts = ["script:" + s for s in rec["runnable"]]

    def f(r):
        src = scripts if r["source"] == "scripts" else [r["source"]]
        kl, ks, dirs = x.kept([x.trace(x.execute(h, e)) for e in src], r["mode"])
        q = x.execute(r["version"], r["exp"], kl, ks, r["mode"], dirs, rep=102)
        n = x.trace(q).certified
        pre = "\n".join(x.stdout(q)).encode()[:n].split(b"\n")[:-1]
        ec = re.compile(r"^[\w.\-]{0,40}[>+]( |$)")
        ne = lambda v: sum(bool(l.strip()) and not ec.match(l) for l in v)  # noqa: E731
        prt = [l.decode(errors="replace") for l in pre]
        for reps in (REPS, REPS + MORE):
            ref, st = x.stable(r["version"], r["exp"], reps)
            if st is None:
                return {"case": r["case"], "mode": r["mode"], "exp": r["exp"], "version": r["version"], "lines": len(pre), "total": len(ref) - 1, "wrong": None}
            wrong = [i for i in range(len(pre)) if i >= len(ref) or (i in st and pre[i] != ref[i].encode())]
            if not wrong:
                break
        return {"case": r["case"], "mode": r["mode"], "exp": r["exp"], "version": r["version"], "source": r["source"], "lines": len(pre), "total": len(ref) - 1, "noecho": ne(prt), "total_noecho": ne(ref[:-1]), "wrong": len(wrong), "flagged": len(q["flags"]) > 0}
    rows = [r for r in map(json.loads, open(RES / "rows" / f"{rec['id']}.jsonl")) if r["mode"] in ("shadow", "guarded") and r.get("n_flags")]
    with ThreadPoolExecutor(8) as ex:
        out += list(ex.map(f, rows))
    print(rec["package"], len(rows), flush=True)
rec = json.loads((RES / "salvage.json").read_text())
key = lambda r: (r["case"], r["mode"], r["exp"], r["version"], r.get("source"))  # noqa: E731
same = {key(r): (r["lines"], r["wrong"]) for r in rec} == {key(r): (r["lines"], r["wrong"]) for r in out}
s = {"runs": len(out), "same_as_recorded": same, "nonempty_with_echo": sum(r["lines"] > 0 for r in out), "nonempty_without_echo": sum(r["noecho"] > 0 for r in out), "wrong": sum(bool(r["wrong"]) for r in out), "by_variant": {m: [sum(r["mode"] == m for r in out), sum(r["mode"] == m and r["lines"] > 0 for r in out), sum(r["mode"] == m and r["noecho"] > 0 for r in out)] for m in ("shadow", "guarded")}, "projects_without_echo": len({r["case"] for r in out if r["noecho"]})}
(RES.parent / "audit149/prefix_jss.json").write_text(json.dumps(s, indent=1))
print(s)

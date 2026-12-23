"""TK13 (D142): how much of a flagged run is certified?  Repeats every flagged shadow and guarded run of the second corpus with ordered output."""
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
        for reps in (REPS, REPS + MORE):
            ref, st = x.stable(r["version"], r["exp"], reps)
            if st is None:
                return {"case": r["case"], "mode": r["mode"], "exp": r["exp"], "version": r["version"], "lines": len(pre), "total": len(ref) - 1, "wrong": None}
            wrong = [i for i in range(len(pre)) if i >= len(ref) or (i in st and pre[i] != ref[i].encode())]
            if not wrong:
                break
        return {"case": r["case"], "mode": r["mode"], "exp": r["exp"], "version": r["version"], "source": r["source"], "lines": len(pre), "total": len(ref) - 1, "wrong": len(wrong), "flagged": len(q["flags"]) > 0}
    rows = [r for r in map(json.loads, open(RES / "rows" / f"{rec['id']}.jsonl")) if r["mode"] in ("shadow", "guarded") and r.get("n_flags")]
    with ThreadPoolExecutor(8) as ex:
        out += list(ex.map(f, rows))
    print(rec["package"], len(rows), flush=True)
(RES / "salvage.json").write_text(json.dumps(out, indent=0))
import collections
for m in ("shadow", "guarded"):
    r = [x for x in out if x["mode"] == m]
    print(m, len(r), "wrong", sum(bool(x["wrong"]) for x in r), "some lines", sum(x["lines"] > 0 for x in r), "share", sum(x["lines"] / max(x["total"], 1) for x in r) / len(r))

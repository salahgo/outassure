"""Every changed result from a restored state with the package really absent (D174, D175).  A unit has one record per tested expression; the best outcome counts.  -> results/census/raw/crossed.jsonl, crossed.json

usage: crossed.py run|judge      run: needs the library of the census"""
import collections
import json
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

import analyse as a
from match import changed, plain

RAW = a.RES / "raw/crossed.jsonl"
U = {(u["package"], u["function"], u["optional"]): u for u in json.loads((a.RES / "match.json").read_text())["units"] if changed(u)}
CELL = {c["cell"]: c for c in map(json.loads, open(a.RES / "raw/cells.jsonl"))}


def run():
    import absent as B
    W, OUT = B.W, B.W / "crossed"
    OUT.mkdir(exist_ok=True)

    def one(k):
        c, d = CELL[k], OUT / k
        if (d / "done").exists():
            return
        shutil.rmtree(d, ignore_errors=True)
        d.mkdir()
        (d / "cell.json").write_text(json.dumps({**c, "functions": [f for f in c["functions"] if (c["package"], f, c["optional"]) in U]}))
        steps, f = ",".join(map(str, c["steps"])), "|".join(c["functions"])
        sh = f"mkdir /tmp/s; R_LIBS=/tk/all timeout 150 Rscript --vanilla /c/crossed.R store {c['package']} '{c['topic']}' {steps} /tmp/s > /o/store.log 2>&1; cp -r /tmp/w /tmp/w0; " + "".join(
            f"rm -rf /tmp/w; cp -r /tmp/w0 /tmp/w; R_LIBS={lib} timeout 150 Rscript --vanilla /c/crossed.R call {c['package']} {i} '{f}' /tmp/s /o/{n}_{i}.rds > /o/{n}_{i}.log 2>&1; " for i in c["steps"] for n, lib in (("full1", "/tk/all"), ("full2", "/tk/all"), ("absent", "/tk/view")))
        cmd = ["docker", "run", "--rm", "--name", "tk-cross-" + k, "--network", "none", "--cap-drop", "ALL", "--security-opt", "no-new-privileges", "-u", B.cran.user(), "--memory", "8g", "--cpus", "1", "--tmpfs", "/tmp:exec,size=2g"]
        for x, y in {"HOME": "/tmp", "FULL": "/tk/all", "LANG": "en_US.UTF-8", "TZ": "UTC", "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "NO_COLOR": "1", "COLUMNS": "80"}.items():
            cmd += ["-e", f"{x}={y}"]
        subprocess.run([*cmd, "-v", f"{W}/lib:/tk/all:ro", "-v", f"{B.view(c['optional'])}:/tk/view:ro", "-v", f"{B.C.HERE}:/c:ro", "-v", f"{d}:/o", B.cran.IMG, "sh", "-c", sh], capture_output=True)
        (d / "done").write_text("")
    K = [k for k, c in CELL.items() if any((c["package"], f, c["optional"]) in U for f in c["functions"])]
    print(len(K), "cells", flush=True)
    with ThreadPoolExecutor(16) as ex:
        list(ex.map(one, K))
    subprocess.run(["docker", "run", "--rm", "--network", "none", "-u", B.cran.user(), "--memory", "24g", "-e", "R_LIBS=/tk/all", "-v", f"{W}/lib:/tk/all:ro", "-v", f"{B.C.HERE}:/c:ro", "-v", f"{W}:/w", B.cran.IMG, "Rscript", "--vanilla", "/c/crossed_judge.R", *(f"/w/absent/{d}" for d in B.C.arms()), "/w/crossed", "/w/match/crossed.jsonl"], check=True, capture_output=True)
    shutil.copy(W / "match/crossed.jsonl", RAW)


ORDER = ["same", "other", "none", "not assessable"]


def outcome(u, r):
    if not r["ran"] or any(r["errors"]) or min(r["returns"]) == 0 or r["restored"]["class"] not in ("same", "opaque", "negligible", "cosmetic"):
        return "not assessable"
    c = r["change"]
    if c["class"] not in a.CONTENT:
        return "none" if c["class"] != "failed" else "not assessable"
    s = u["screening"]
    return "same" if (c["class"], c["path"], plain(c["detail"])) == (s["class"], s["path"], plain(s["detail"])) else "other"


if __name__ == "__main__":
    if sys.argv[1] == "run":
        run()
    V = collections.defaultdict(list)
    for r in map(json.loads, open(RAW)):
        c = CELL[r["cell"]]
        k = (c["package"], r["level"], c["optional"])
        V[k].append((outcome(U[k], r), r))
    out = []
    for k, u in sorted(U.items()):
        o, r = min(V[k], key=lambda v: ORDER.index(v[0]))
        out.append({"package": k[0], "function": k[1], "optional": k[2], "first_party": u["first_party"], "outcome": o, "change": r.get("change"), "restored": r.get("restored"), "errors": r.get("errors"), "new_messages": r.get("cond"), "records": len(V[k]), "why": None if o != "not assessable" else "the call fails" if any(r["errors"]) else "the complete library gives another value from the restored state"})
    S = {"all": dict(sorted(collections.Counter(x["outcome"] for x in out).items())), "records": sum(x["records"] for x in out), "units with several records": sum(x["records"] > 1 for x in out), "why not assessable": dict(sorted(collections.Counter(x["why"] for x in out if x["why"]).items()))}
    (a.RES / "crossed.json").write_text(json.dumps({"summary": S, "units": out}, indent=0))
    print(S)
    for x in out:
        if x["outcome"] != "same":
            print(x["outcome"], x["package"], x["function"], x["optional"], "| now", x["change"], "| screen", U[x["package"], x["function"], x["optional"]]["screening"], "| restored", x["restored"], x["errors"])

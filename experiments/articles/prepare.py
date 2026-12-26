"""Scripts and named packages of each article (D155).  -> results/articles/scripts.jsonl"""
import hashlib
import json
import re
import subprocess
from pathlib import Path

from collect import FRAME, RES, E, W

BASE = set("base compiler datasets graphics grDevices grid methods parallel splines stats stats4 tcltk tools utils boot class cluster codetools foreign KernSmooth lattice MASS Matrix mgcv nlme nnet rpart spatial survival".split())
MAX = 3
frame = {a["id"]: a for a in map(json.loads, open(FRAME))}
rows = [json.loads(l) for l in open(RES / "collected.jsonl")]
(W / "files.txt").write_text("".join(f"{r['id']}/state/{f}\n" for r in rows if r["status"] == "ok" for f in r["r_files"]))
o = subprocess.run(["docker", "run", "--rm", "--network", "none", "-v", f"{W}/articles:/a:ro", "-v", f"{W}/files.txt:/files.txt:ro", "-v", f"{Path(__file__).with_name('scan.R')}:/scan.R:ro", E.IMG, "Rscript", "--vanilla", "/scan.R", "/a", "/files.txt"],
                   capture_output=True, text=True, check=True, errors="replace").stdout
hit = {}
for l in o.splitlines():
    k, f, v = (l.split("\t") + ["", ""])[:3]
    i, _, p = f.split("/", 2)
    hit.setdefault(i, []).append((k, p, v.strip()))
out = []
for r in rows:
    h = hit.get(r["id"], [])
    parsed = [p for k, p, _ in h if k == "PARSED"]
    src = {v for k, _, v in h if k == "SOURCED"}
    run = [p for p in parsed if Path(p).name not in src]
    run.sort(key=lambda p: hashlib.sha256(("D155" + r["id"] + p).encode()).hexdigest())
    own = next((m[1] for f in frame[r["id"]]["files"] for m in [re.search(r"package \(([\w.]+)\)", f[0], re.I)] if m), None)
    named = sorted({v for k, _, v in h if k == "NAMED" and re.fullmatch(r"[A-Za-z][\w.]*", v)} | ({own} if own else set()))
    out.append({"id": r["id"], "date": r["date"], "status": r["status"], "r_files": len(r.get("r_files", [])), "unparsed": sum(k == "UNPARSED" for k, *_ in h), "sourced": len(parsed) - len(run), "own": own,
                "named": [p for p in named if p not in BASE], "scripts": run[:MAX], "not_chosen": len(run[MAX:])})
(RES / "scripts.jsonl").write_text("".join(json.dumps(x) + "\n" for x in out))
print(len(out), "articles;", sum(bool(x["scripts"]) for x in out), "with a script;", sum(len(x["scripts"]) for x in out), "scripts;", len({p for x in out for p in x["named"]}), "named packages")

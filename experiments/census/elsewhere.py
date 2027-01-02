"""Runs elsewhere.R for every silent unit in the library without the optional package.  -> results/census/validation_elsewhere.json"""
import json
import subprocess
from concurrent.futures import ThreadPoolExecutor

import analyse as a  # before the next line: experiments/cran has a module of the same name
import absent as B  # noqa: E402

cells = [json.loads(x) for n in ("cells_main.jsonl", "cells_main7.jsonl") if (B.W / n).exists() for x in open(B.W / n)]  # the second file: D165 A7
cells = [c for c in cells if c["group"] == "silent"]


def f(c):
    cmd = ["docker", "run", "--rm", "--network", "none", "--cap-drop", "ALL", "-u", B.cran.user(), "--memory", "8g", "--cpus", "1", "--tmpfs", "/tmp:exec,size=2g", "-e", "HOME=/tmp", "-e", "FULL=/tk/all", "-e", "R_LIBS=/tk/view", "-e", "LANG=en_US.UTF-8", "-e", "TZ=UTC", "-e", "OMP_NUM_THREADS=1", "-e", "NO_COLOR=1",
           "-v", f"{B.W}/lib:/tk/all:ro", "-v", f"{B.view(c['optional'])}:/tk/view:ro", "-v", f"{B.C.HERE}:/tk/census:ro", B.cran.IMG, "timeout", "150", "Rscript", "--vanilla", "/tk/census/elsewhere.R", c["package"], c["topic"], str(max(c["steps"])), c["optional"]]
    p = subprocess.run(cmd, capture_output=True, text=True, errors="replace")
    h = [x.split("\t", 2) for x in p.stdout.splitlines() if x.startswith("ELSEWHERE")]
    return {**{k: c[k] for k in ("package", "topic", "optional")}, "function": c["functions"][0], "steps": c["steps"], "lines": int(h[0][1]) if h else None, "text": h[0][2] if h else p.stderr[-200:]}


with ThreadPoolExecutor(8) as ex:
    r = list(ex.map(f, cells))
(a.RES / "validation_elsewhere.json").write_text("[\n" + ",\n".join(json.dumps(x) for x in r) + "\n]\n")
print(len(r), "cells;", sum(x["lines"] is None for x in r), "without result;", sum(bool(x["lines"]) for x in r), "with a line that names the package")

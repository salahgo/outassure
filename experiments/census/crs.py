"""Coordinate reference systems in the values stored by the second program, compared by meaning (D173).  -> work directory census/match/crs.tsv; `match.py store` copies it to raw/crs.tsv.gz

usage: crs.py      Cells: units with a changed result whose content is a coordinate system or whose optional package is sf."""
import json
import subprocess

import analyse as a
import census as C

F = {(x["package"], x["function"], x["optional"]): x for x in json.loads((a.RES / "final.json").read_text())}
Q = []
for c in map(json.loads, open(a.RES / "raw/cells.jsonl")):
    for f in c["functions"]:
        x = F.get((c["package"], f, c["optional"]))
        if x and x["purpose"] == "result" and x["final"] in ("confirmed", "announced elsewhere") and (x["content"] == "coordinates" or x["optional"] == "sf"):
            Q.append(c["cell"] + "\t" + f + "\n")
W = C.W
(W / "match").mkdir(exist_ok=True)
(W / "match/crs.tsv").write_text("")
if Q:
    subprocess.run(["docker", "run", "--rm", "-i", "--name", "tk-crs", "--network", "none", "-u", C.cran.user(), "--memory", "24g", "-e", "R_LIBS=/tk/all", "-e", "HOME=/tmp", "-v", f"{W}/lib:/tk/all:ro", "-v", f"{C.HERE}:/c:ro", "-v", f"{W}/absent:/d:ro", "-v", f"{W}/match:/o",
                    C.cran.IMG, "Rscript", "--vanilla", "/c/crs.R", *(f"/d/{d}" for d in C.arms()), "/o/crs.tsv"], input="".join(Q), text=True, check=True, stderr=subprocess.DEVNULL)
print(len(Q), "cells")

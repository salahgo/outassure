"""Licences of the sampled CRAN packages and of the packages of the R projects, from the index of the snapshot -> results/licences.csv"""
import csv
import json
import re

from study import RES, SNAP, W, index

index()  # downloads the index if necessary
lic = {}
for b in (W / "PACKAGES").read_text(errors="replace").split("\n\n"):
    f = dict(m.groups() for m in re.finditer(r"^(\w+): ?(.*)$", re.sub(r"\n[ \t]+", " ", b), re.M))
    lic[f.get("Package")] = (f.get("Version"), f.get("License"))
rows = []
for d, s in (("", "CRAN sample A"), ("skip400", "CRAN sample B"), ("skip800", "CRAN sample C"), ("skip1200", "CRAN sample D")):
    rows += [(p, *lic[p], s) for p in json.loads((RES / d / "sample.json").read_text())["sample"]]
for r in map(json.loads, open(RES.parent / "jss/enrol.jsonl")):
    if r.get("enrolled"):
        rows.append((r["package"], *lic.get(r["package"], (None, "not in the snapshot")), "R project " + r["id"]))
with open(RES.parent / "licences.csv", "w", newline="") as f:
    w = csv.writer(f, lineterminator="\n")
    w.writerow(("package", "version_in_snapshot", "licence", "used_as"))
    w.writerows(rows)
print(len(rows), "packages, snapshot", SNAP, "without licence field:", sum(not r[2] for r in rows))

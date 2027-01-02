"""Packages whose examples run again under D165 A7: those that ask for another package by packageDescription() or packageVersion(), and those of the main run with such a question.  usage: bypass.py BYPASS.tsv   -> prints a list for census.py --only"""
import re
import sys

import analyse as a

S = set()
for x in open(sys.argv[1], errors="replace"):
    p, _, how, code = x.rstrip("\n").split("\t")[:4]
    if how not in ("packageDescription", "packageVersion"):
        continue
    m = re.match(r'^(?:utils::+)?package(?:Description|Version)\((?:pkg = )?["\']([\w.]+)["\']', code)
    if not (m and m[1] == p) and not re.search(r"\((pkg = )?(\.packageName|utils::packageName\(\)|packageName\(\)|pkgname)", code):
        S.add(p)
S |= {p["package"] for p in a.packages("main" if not (a.RES / "preA7/main.jsonl.gz").exists() else "preA7/main") if any(any(q["o"] == t["optional"] and q["how"] == "packageVersion" for q in t["asked"]) for t in p["ablations"] or [])}
print(",".join(sorted(S - set((a.RES / "raw/order.txt").read_text().split()[-400:]))))

"""Does a default run whose output differs tell the reader so?  (post hoc, D142 A3)

A *notice* is a line on standard output or standard error of the default run that the complete run does not print and that names a package that is absent
(as a whole word), or says that a package is missing, required, needed or not installed.  Every such example is repeated with complete capture.
Since D164 a line that only names the package must contain at least two more words: a method in a table of results can have the name of the package (`ucminf NA NA`).
"""
import collections
import gzip
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from study import RES, W, Pkg, index

if len(sys.argv) > 1:
    RES = RES / sys.argv[1]
ix = index()
inst = {p.name for p in (W / "lib").iterdir() if (p / "DESCRIPTION").exists()}
rows = [r for r in map(json.loads, open(RES / "rows.jsonl")) if r.get("default", {}).get("status") == "ok" and r["default"].get("n_differ")]
SAY = re.compile(r"no package called|not installed|(package|library)s?\b.*\b(required|needed|missing|unavailable|not available)|(required|needed|install)\b.*\b(package|library)|requires the", re.I)


def named(l, absent):
    """Does the line name an absent package in a sentence?"""
    for q in absent:
        m = r"(?<![\w.])%s(?![\w.])" % re.escape(q)
        if re.search(m, l) and len(re.findall(r"[A-Za-z]{2,}", re.sub(r"\b(NA|NaN|Inf|TRUE|FALSE|NULL)\b", " ", re.sub(m, " ", l)))) >= 2:
            return True
    return False


def one(r):
    P = Pkg(ix, r["package"], inst)
    a, f = P.run(r["topic"], "default", 200), P.run(r["topic"], "complete", 200)
    rd = lambda x, n: gzip.open(Path(x["path"]) / n, "rb").read().decode(errors="replace").splitlines()  # noqa: E731
    absent = (P.all - P.hard)
    new = [(s, l) for s in ("stdout.gz", "stderr.gz") for l in rd(a, s) if l.strip() and l not in set(rd(f, "stdout.gz")) | set(rd(f, "stderr.gz"))]
    hit = [[s[:6], l[:160]] for s, l in new if (SAY.search(l) and "Loading required package" not in l) or named(l, absent)]
    n = len(rd(f, "stdout.gz")) - len(rd(a, "stdout.gz"))
    lost = [l for l in rd(f, "stdout.gz") if l.strip() and l not in set(rd(a, "stdout.gz"))]
    return {"package": r["package"], "topic": r["topic"], "status": a["status"], "fewer_lines": n, "lost": len(lost), "lost_sample": lost[:3], "notice": hit[:3]}


with ThreadPoolExecutor(14) as ex:
    out = list(ex.map(one, rows))
(RES / "notices.json").write_text(json.dumps(out, indent=1))
g = collections.defaultdict(list)
for o in out:
    g[o["package"]].append(o)
for p, v in g.items():
    print(p, len(v), "no notice", sum(not o["notice"] for o in v), "lost lines", [o["fewer_lines"] for o in v][:5], v[0]["notice"][:1], v[0]["lost_sample"][:2])
q = [o for o in out if not o["notice"]]
print("without notice", len(q), "examples", len({o["package"] for o in q}), "packages; fewer lines", sum(o["fewer_lines"] > 0 for o in q), len({o["package"] for o in q if o["fewer_lines"] > 0}))

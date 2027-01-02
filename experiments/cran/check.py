"""Repeat six recorded CRAN packages from the download to the certificates and compare with the records (D146).

The packages have small dependency sets; `wsyn` is the example of the paper, `pkgcache` contains the incorrect certificate of the final test.
usage: check.py [PACKAGE...]     exit status 0 iff every comparison agrees; stops before any run if a download fails.  Needs Docker, the R image, network for the downloads, about 1 GB.
"""
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "islands")]
import study as cran  # noqa: E402

cran.W = cran.workdir("check")  # never reuse runs of the study
import island_study as steps  # noqa: E402

PACKAGES = ["checkglobals", "formatBibtex", "wsyn", "nofrills", "scaleAlign", "pkgcache"]
SAMPLES = (("", "dev_v3"), ("skip400", "test_v3"), ("skip800", "test2_v3"), ("skip1200", "test3"))  # records of the final version of the analysis

names = sys.argv[1:] or PACKAGES
rec, isl = {}, {}
for d, f in SAMPLES:
    rec |= {(r["package"], r["topic"]): r for r in map(json.loads, open(cran.RES / d / "rows.jsonl")) if r["package"] in names}
    isl |= {(r["package"], r["topic"]): r for r in map(json.loads, open(steps.RES0 / f"{f}.jsonl")) if r["package"] in names}
ix = cran.index()
lost = cran.install(ix, names)
if lost:
    sys.exit(f"Download failed: {', '.join(lost)}.  Nothing was compared; run the command again, finished downloads are kept.")
inst = {p.name for p in (cran.W / "lib").iterdir() if (p / "DESCRIPTION").exists()}
P = {n: cran.Pkg(ix, n, inst) for n in names}
topics = [(n, t) for n in names for t in P[n].topics()]
bad = [] if set(topics) == set(rec) else [("different scripts", set(topics) ^ set(rec))]


def view(r):
    """What is compared: everything except times, messages and paths of temporary files."""
    m = lambda x: x and (x["status"], x["n_flags"] > 0, x.get("n_differ"), x.get("certified_lines"), x.get("certified_wrong"))  # noqa: E731
    return r["complete"], r["used"], r["lines"], r["beyond"] > 0, m(r.get("default")), m(r.get("guarded"))


with ThreadPoolExecutor(8) as ex:
    new = dict(zip(topics, ex.map(lambda x: cran.one(P[x[0]], x[1]), topics)))


def varies(k, mode, a, b):
    """The records and this run differ only in the number of differing lines, and six runs of the same kind print different text, for example random names of files (D171)."""
    if not a or not b or a[:2] + a[3:] != b[:2] + b[3:]:
        return a == b
    return a == b or len({cran.text(P[k[0]].run(k[1], mode, i)) for i in range(6)}) > 1


note = []
for k in topics:
    if k in rec and view(rec[k]) != view(new[k]):
        a, b = view(rec[k]), view(new[k])
        if a[:4] == b[:4] and varies(k, "default", a[4], b[4]) and varies(k, "guarded", a[5], b[5]):
            note.append(f"   {'::'.join(k)}: {a[4:]} in the records, {b[4:]} here; repeated runs differ among themselves")
        else:
            bad.append((k, a, b))
M, G, X = steps.meta(inst)
flagged = [k for k in topics if new[k].get("beyond") and new[k]["used"]]
for n in {k[0] for k in flagged}:
    steps.script(P[n], next(t for p, t in flagged if p == n))
with ThreadPoolExecutor(8) as ex:
    two = dict(zip(flagged, ex.map(lambda x: steps.one(P[x[0]], x[1], M, G, X), flagged)))
F = ("judged", "steps", "ok", "prefix_steps", "lines", "ok_lines", "prefix_lines", "same_lines", "n_wrong")
for k in flagged:  # where the length of the output varies between complete runs, totals of lines cannot be compared
    f = [x for x in F if x not in ("lines", "same_lines") or all(s[1] is not None for s in steps.truth(P[k[0]], k[1], steps.REPS))]
    if k not in isl or [isl[k].get(x) for x in f] != [two[k].get(x) for x in f]:
        bad.append((k, "levels", isl.get(k), two[k]))
alt = [k for k in topics if new[k].get("default", {}).get("n_differ")]
print(f"{len(names)} packages, {len(topics)} scripts repeated; {len(flagged)} request missing content; altered output with normal exit: {', '.join('::'.join(k) for k in alt)}")
print(f"certified lines: observational {sum(r.get('prefix_lines', 0) for r in two.values())}, dependency-aware {sum(r.get('ok_lines', 0) for r in two.values())}, all {sum(r.get('lines', 0) for r in two.values())}; "
      f"incorrect certificates: {[k for k in flagged if two[k].get('n_wrong')]}")
print("\n".join(note)) if note else None
print("agrees with the records" + (", except for lines that vary by themselves" if note else "") if not bad else "DIFFERENCES")
for b in bad:
    print("  ", b)
sys.exit(bool(bad))

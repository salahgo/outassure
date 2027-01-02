"""Repeats the experiment on stable installations for a few packages, from the download on, and compares with the records.  (D169)

usage: stable_check.py [PACKAGE...]     default: six packages of `cran/check.py`, whose library and reference runs in the work directory check/ are used if they exist.  Needs Docker, the R image, network for the downloads.
For every script: stable.py (rounds, packages added, output against the complete installation), then superset.py (all suggested packages added).  The runs in stable installations are new.  The records in results/ serve
for the comparison, for the list of scripts, and to know which packages the library needs besides those that the six packages suggest.
Order and choice of the packages must be equal.  A different number of differing lines is reported as *known* (`counter.py` repeated this comparison in the study, and the difference did not persist; it examined the final installation only, never the default one), *varies* (runs of one installation differ among
themselves now) or *unexplained*.  Exit status 0 iff nothing is unexplained."""
import json
import shutil
import sys
from concurrent.futures import ThreadPoolExecutor

import stable as S

cran = S.cran
cran.W = cran.workdir("check")  # never the runs of the study
import superset as T  # noqa: E402

names = sys.argv[1:] or ["checkglobals", "formatBibtex", "wsyn", "nofrills", "scaleAlign", "pkgcache"]
rec = {(r["unit"], r["script"]): r for r in map(json.loads, open(cran.ROOT / "results/stable/cran.jsonl")) if r["unit"] in names}
sup = {(r["unit"], r["script"]): r for r in map(json.loads, open(cran.ROOT / "results/stable/superset_cran.jsonl")) if r["unit"] in names}
ix = cran.index()
lost = cran.install(ix, sorted({*names, *(p for r in rec.values() for p in r["added"])}))  # also what dependencies ask for
if lost:
    sys.exit(f"Download failed: {', '.join(lost)}.  Run the command again, finished downloads are kept.")
inst = {p.name for p in (cran.W / "lib").iterdir() if (p / "DESCRIPTION").exists()}
P = {n: cran.Pkg(ix, n, inst) for n in names}
for p in P.values():
    shutil.rmtree(p.d / "stable", ignore_errors=True)  # runs of an earlier check
rows = [(n, t, {"beyond": rec[n, t]["beyond"]}) for n, t in rec]
with ThreadPoolExecutor(6) as ex:
    new = {k[:2]: v for k, v in zip(rows, ex.map(lambda x: S.one(ix, inst, P[x[0]], x[1], x[2]), rows))}
    add = [k for k in new if new[k]["added"] and not new[k]["listed"]]
    two = dict(zip(add, ex.map(lambda k: T.one(P[k[0]], new[k]), add)))
known = {(r["unit"], r["script"], r["kind"]) for r in map(json.loads, open(cran.ROOT / "results/stable/counter_cran.jsonl")) if r["verdict"] == "varies by itself"}
course = lambda r: (r["default"], r["open"], r["added"], r["listed"], r["final"], r["unknown"], sorted(r["extra"]))  # noqa: E731


def varies(k, pkgs):
    """Do six runs in this installation print different text?"""
    q, m = S.installation(P[k[0]], pkgs)
    return len({cran.text(q.run(k[1], m, i)) for i in range(6)}) > 1


bad, note, exact = [], [], 0
for k in rec:
    hard, full = set(P[k[0]].hard), set(P[k[0]].hard) | set(P[k[0]].all)
    end = hard | set(new[k]["extra"])
    if course(rec[k]) != course(new[k]):
        bad.append((k, course(rec[k]), course(new[k])))
        continue
    same = True
    for arm, kind, a, b, sides in (("default against complete", "default", rec[k]["default_differs"], new[k]["default_differs"], (hard, full)), ("final against complete", "complete", rec[k]["final_differs"], new[k]["final_differs"], (end, full)),
                                   ("final against all suggested added", "union", sup.get(k, {}).get("differ"), two.get(k, {}).get("differ"), (end, end | full))):
        if a == b:
            continue
        same = False
        why = "known" if (*k, kind) in known else "varies" if any(varies(k, x) for x in sides) else "unexplained"
        note.append(f"   {'::'.join(k)}, {arm}: {a} differing lines in the records, {b} here: {why}")
        if why == "unexplained":
            bad.append((k, arm, a, b))
    exact += same
print(f"{len(names)} packages, {len(rec)} scripts repeated in {sum(len(r['rounds']) for r in new.values())} rounds; {sum(not r['open'] and not r['listed'] for r in new.values())} looked up no absent name; packages added to {len(add)}; all suggested packages added: {sum(r['differ'] == 0 for r in two.values())} of {len(two)} unchanged")
print(f"order and choice of packages equal and all numbers of differing lines equal: {exact} of {len(rec)} scripts")
print("\n".join(note)) if note else None
print("no unexplained difference" if not bad else "DIFFERENCES")
for b in bad:
    print("  ", *b)
sys.exit(bool(bad))

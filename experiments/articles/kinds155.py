"""What differs in the altered output of the replication scripts (D155 A4, retrospective).  -> results/articles/kinds.json

usage: kinds155.py      Needs the recorded outputs of study155.py (not part of the archive).

Repeats the comparison of the study after a part of the output has been removed from all runs.  If no difference is left, this part explains the change:
  session   the lists of loaded packages printed by sessionInfo()
  cld       the tables printed by the package microbenchmark, provided that the reference tables have a column `cld` and the default ones have not
  spaces    the number of spaces between words
For a default run that fails, the first line of the error message that names an absent package is recorded.
"""
import gzip
import hashlib
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "cran")]
import study as cran  # noqa: E402

W, RES = cran.workdir("articles") / "articles", cran.ROOT / "results/articles"
HEAD = {"expr", "min", "lq", "mean", "median", "uq", "max", "neval", "cld"}


def session(x):
    out, skip = [], False
    for ln in x:
        if ln.startswith(("other attached packages:", "loaded via a namespace")):
            skip = True
        elif not ln.strip():
            skip = False
        if not skip:
            out.append(ln)
    return out


def tables(x):
    """Without the tables of microbenchmark: a line of column names and as many lines as there are expressions, repeated while the table is continued."""
    out, i = [], 0
    while i < len(x):
        if x[i].split() and x[i].split()[0] == "expr" and set(x[i].split()) <= HEAD:
            k = 0
            while i + 1 + k < len(x) and len(re.findall(r"(?<!\S)[\d.]+(?!\S)", x[i + 1 + k])) >= 3 and not set(x[i + 1 + k].split()) <= HEAD:
                k += 1
            i += 1 + k
            while i < len(x) and x[i].split() and set(x[i].split()) <= HEAD:
                i += 1 + k
            continue
        out.append(x[i])
        i += 1
    return out


CUT = {"session": session, "cld": tables, "spaces": lambda x: [" ".join(ln.split()) for ln in x], "session and cld": lambda x: tables(session(x))}


def differ(ref, out):
    """The comparison of the study; None if the number of lines varies between the reference runs."""
    if len({len(r) for r in ref}) > 1:
        return None
    if len(out) != len(ref[0]):
        return ["length"]
    return [i for i in range(len(out)) if len({r[i] for r in ref}) == 1 and out[i] != ref[0][i]]


def main():
    res = []
    for r in map(json.loads, open(RES / "rows.jsonl")):
        if not r["used"]:
            continue
        if r["default"]["status"] != "ok":  # which absent package does the error message name?
            d = W / r["article"] / "runs" / hashlib.sha256(json.dumps([r["script"], "default", 0]).encode()).hexdigest()[:16]
            e = gzip.open(d / "stderr.gz", "rb").read().decode(errors="replace").splitlines()
            e = e[max(i for i, x in enumerate(e) if x.startswith("Error")):]
            hit = [(p, x.strip()) for x in e for p in r["beyond_pkgs"] if re.search(r"(?<![\w.])%s(?![\w.])" % re.escape(p), x)]
            res.append({"article": r["article"], "script": r["script"], "status": r["default"]["status"], "error names": hit[0][0] if hit else None, "line": hit[0][1][:160] if hit else None})
            print(r["article"], r["script"], "fails; the error names", res[-1]["error names"])
            continue
        if r["default"]["n_differ"] == 0:
            continue

        def rd(mode, rep=0):
            d = W / r["article"] / "runs" / hashlib.sha256(json.dumps([r["script"], mode, rep]).encode()).hexdigest()[:16]
            return gzip.open(d / "stdout.gz", "rb").read().decode(errors="replace").splitlines() if d.exists() else None
        ref, dflt = [x for x in (rd("complete", i) for i in range(8)) if x is not None], rd("default")
        d = differ(ref, dflt)
        assert (d is None) == (r["default"]["n_differ"] is None) and (d is None or len(d) == r["default"]["n_differ"])
        cld = lambda x: sum(ln.split()[-1:] == ["cld"] for ln in x)  # noqa: E731
        by = [k for k, f in CUT.items() if differ([f(x) for x in ref], f(dflt)) == []]
        res.append({"article": r["article"], "script": r["script"], "status": "ok", "comparable": d is not None, "removing leaves no difference": by, "columns cld": [cld(ref[0]), cld(dflt)], "message": r["default"].get("notice") or [], "wanted": r["beyond_pkgs"]})
        print(r["article"], r["script"], "comparable" if d is not None else "not comparable", by, res[-1]["columns cld"])
    (RES / "kinds.json").write_text(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()

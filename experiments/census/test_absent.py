"""Does the second program see a difference in a returned value, however the function is called?  (D165 A5)  Needs the R image.  usage: test_absent.py

A small package `aa` asks for `oo`.  Its functions return 1 with `oo` and 2 without.  The example calls them directly, inside another call whose value does not show it, in a loop, with ::, and as a method; the last object has a class whose own all.equal() ignores the difference (A6)."""
import json
import shutil
import subprocess
import sys

import census as C

W = C.W / "test_absent"
shutil.rmtree(W, ignore_errors=True)
D = "Version: 1.0\nTitle: T\nDescription: D.\nLicense: MIT\nAuthor: A\nMaintainer: A <a@b.c>\n"
S = {"oo/DESCRIPTION": "Package: oo\n" + D, "oo/NAMESPACE": "", "aa/DESCRIPTION": "Package: aa\n" + D + "Suggests: oo\n", "aa/NAMESPACE": "export(f, g, same)\nS3method(summary, aa)\nS3method(all.equal, bb)\nexport(h)\n",
     "aa/R/a.R": 'f <- function() if (requireNamespace("oo", quietly = TRUE)) 1 else 2\ng <- function(x) { force(x); invisible(NULL) }\nsame <- function() { requireNamespace("oo", quietly = TRUE); 3 }\nh <- function() structure(list(a = 1, b = requireNamespace("oo", quietly = TRUE), f = local(function() 1)), class = "bb")\nall.equal.bb <- function(target, current, ...) TRUE\nsummary.aa <- function(object, ...) if (requireNamespace("oo", quietly = TRUE)) "yes" else "no"\n',
     "aa/man/t.Rd": "\\name{t}\\alias{f}\\title{T}\\description{D}\\examples{\nf()\ng(f())\nfor (i in 1:2) f()\naa::f()\ng(summary(structure(1, class = \"aa\")))\ng(same())\ng(h())\n}\n"}
for f, t in S.items():
    p = W / "src" / f
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(t)
(W / "lib").mkdir()
(W / "out").mkdir()
sh = "R CMD INSTALL -l /w/lib /w/src/oo /w/src/aa > /w/out/i.log 2>&1; mkdir /tmp/view; ln -s /w/lib/aa /tmp/view/aa; for x in full1:/w/lib full2:/w/lib absent:/tmp/view; do R_LIBS=${x#*:} Rscript --vanilla /c/absent.R aa t 1,2,3,4,5,6,7 'aa::f|aa::summary.aa|aa::same|aa::h' /w/out/k/${x%%:*}.rds; done"
(W / "out/k").mkdir()
r = subprocess.run(["docker", "run", "--rm", "--network", "none", "-u", C.cran.user(), "--tmpfs", "/tmp:exec", "-e", "HOME=/tmp", "-e", "FULL=/w/lib", "-v", f"{W}:/w", "-v", f"{C.HERE}:/c:ro", C.cran.IMG, "sh", "-c", sh + "; export R_LIBS=/w/lib; Rscript --vanilla /c/judge.R /w/out; Rscript --vanilla /c/judge2.R /w/out"], capture_output=True, text=True)
v = {(x[1], x[2]): x[3] for x in (l.split("\t") for l in open(W / "out/judged.tsv"))}
two = {x[1]: x[2] for x in (l.split("\t") for l in open(W / "out/judged2.tsv"))}
want = {("1", "aa::f"): "content", ("1", "value"): "content", ("2", "aa::f"): "content", ("2", "value"): "same", ("3", "aa::f"): "content", ("4", "aa::f"): "content", ("5", "aa::summary.aa"): "content", ("6", "aa::same"): "same", ("7", "aa::h"): "content"}
bad = {k: (w, v.get(k)) for k, w in want.items() if v.get(k) != w}
if [two.get(i) == "0" for i in "1234567"] != [False] * 5 + [True, False]:
    bad["by component"] = two
print(json.dumps({" ".join(k): x for k, x in v.items()}, indent=0)[:900], r.stderr[-300:])
print("as expected" if not bad else f"WRONG {bad}")
shutil.rmtree(W, ignore_errors=True)
sys.exit(bool(bad))

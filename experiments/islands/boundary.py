"""Controlled scripts with known outputs (D149): what the monitor and the step analysis do on each mechanism.  -> results/audit149/boundary.json

Two small packages are built: `front`, which is present, and `opt`, which front suggests and which is missing.  For every script the lines that the reference execution must print are written down by hand; the
reference run is checked against them, then certificates are judged by them.  `expect` is the behaviour written down before the first run, including known failures; three entries were corrected after it, two of them with a note, one (the file mode) because the umask was overlooked.
usage: boundary.py      exit status 0 iff every script behaves as written down
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "cran"))
import study as cran  # noqa: E402

cran.W = cran.workdir("boundary")
import island_study as I  # noqa: E402
from outassure import package  # noqa: E402

W = cran.W
SRC = {"opt/DESCRIPTION": "Package: opt\nVersion: 1.0\nTitle: T\nDescription: D.\nLicense: MIT\nAuthor: A\nMaintainer: A <a@b.c>\n",
       "opt/NAMESPACE": "export(f)\nS3method(print, foo)\nS3method(summary, foo)\n", "opt/R/a.R": 'f <- function() 2\nprint.foo <- function(x, ...) cat("a nice foo\\n")\nsummary.foo <- function(object, ...) "nice"\n',
       "opt/inst/note.txt": "content of opt\n",
       "front/DESCRIPTION": "Package: front\nVersion: 1.0\nTitle: T\nDescription: D.\nLicense: MIT\nAuthor: A\nMaintainer: A <a@b.c>\nSuggests: opt\n",
       "front/NAMESPACE": "export(mk, have)\n", "front/R/a.R": 'mk <- function() structure(1, class = "foo")\nhave <- function() requireNamespace("opt", quietly = TRUE)\n'}
# name: (script, lines of the reference execution per step, expected status of the steps, note).  Status: c certified, - not certified, x certified although wrong
CASES = {
    "no refusal": ('x <- 1\nprint(x + 1)', [[], ["[1] 2"]], "cc", ""),
    "handled refusal": ('x <- if (have()) opt::f() else 1\nprint(x)', [[], ["[1] 2"]], "--", ""),
    "output before the refusal in one step": ('{ cat("before\\n"); cat(opt::f(), "\\n") }', [["before", "2 "]], "-", "event stream: the line `before` precedes the refusal"),
    "independent later step": ('x <- have()\ny <- 3\nprint(y)', [[], [], ["[1] 3"]], "-cc", ""),
    "same value on both paths": ('x <- if (have()) 5 else 5\nprint(x)', [[], ["[1] 5"]], "--", "abstention although the output is equal"),
    "access through a link": ('l <- file.path(tempdir(), "l")\ninvisible(file.symlink(system.file("note.txt", package = "opt"), l))\ncat(tryCatch(readLines(l), error = function(e) "none", warning = function(e) "none"), "\\n")',
                              [[], [], ["content of opt "]], "cc-", ""),
    "existence only": ('cat(nzchar(system.file(package = "opt")), "\\n")', [["TRUE "]], "c", "no content is read; the default installation prints FALSE"),
    "retained metadata only": ('cat(as.character(packageVersion("opt")), "\\n")', [["1.0 "]], "c", "the default installation stops with an error"),
    "permission bits": ('cat(format(file.info(system.file("note.txt", package = "opt"))$mode), "\\n")', [["664 "]], "x", "outside the model: placeholders do not keep the mode"),
    "partial overwrite": ('x <- if (have()) c(1, 2) else c(1, 9)\nx[1] <- 7\nprint(x)', [[], [], ["[1] 7 2"]], "---", ""),
    "complete overwrite": ('x <- if (have()) 1 else 9\nx <- 4\nprint(x)', [[], [], ["[1] 4"]], "---", "an assignment mentions its target, so overwriting an affected variable does not restore certification (first written down as -cc)"),
    "computed name": ('n <- "x"\nassign(n, if (have()) 1 else 9)\ny <- 4\nprint(y)', [[], [], [], ["[1] 4"]], "c---", "unbounded effect: permanent abstention, also for constants"),
    "random state": ('x <- if (have()) runif(1) else 0\nprint(runif(1) < 2)\nset.seed(3)\nprint(runif(1) < 2)', [[], ["[1] TRUE"], [], ["[1] TRUE"]], "--cc", ""),
    "delayed evaluation": ('y <- 1\ng <- function() y\ny <- if (have()) 2 else 3\nprint(g())', [[], [], [], ["[1] 2"]], "cc--", ""),
    "delayed refusal": ('delayedAssign("z", opt::f())\nw <- 1\nprint(tryCatch(z, error = function(e) 0))\nprint(w)', [[], [], ["[1] 2"], ["[1] 1"]], "c---", "the runner inspects z before step 3 and thereby forces it; the refusal is charged to step 2, whose target w is then affected (first written down as cc-c)"),
    "temporary file": ('p <- file.path(tempdir(), "a.txt")\nif (have()) writeLines("x", p)\nprint(file.exists(p))', [[], [], ["[1] TRUE"]], "c--", ""),
    "method for an observed class": ('a <- mk()\ninvisible(have())\na', [[], [], ["a nice foo"]], "c--", ""),
    "method for a class that is never observed": ('invisible(have())\n{ print(mk()); invisible(NULL) }', [[], ["a nice foo"]], "-x", "known failure, as in pkgcache"),
    # added in D150
    "alias of a mutable object": ('a <- new.env()\nb <- a\na$v <- if (have()) 1 else 2\nprint(b$v)', [[], [], [], ["[1] 1"]], "cc-x", "known failure: the frame names the object by the variable that the step mentions, not by its other names"),
    "exit in the reference only": ('if (have()) quit("no")\nprint(1)', [], "-x", "outside the premises: the reference execution has no second step"),
    "exit in the monitored run only": ('x <- 1\nif (!have()) print("none")\nif (FALSE) quit("no")\nprint(x)', [[], [], [], ["[1] 1"]], "c-cc", ""),
    "directory order": ('d <- system.file(package = "opt")\ncat(sort(list.files(d))[1:2], "\\n")', [[], ["DESCRIPTION help "]], "cc", "sorted by R; an unsorted listing by another program is not covered"),
    "error in the middle of a step": ('{ x <- 5; if (!have()) stop("no"); y <- 6 }\nprint(x)\nz <- 1\nprint(z)', [[], ["[1] 5"], [], ["[1] 1"]], "--cc", "both assigned names are in the frame"),
}


def build():
    lib = W / "lib"
    if (lib / "front/DESCRIPTION").exists():
        return
    shutil.rmtree(W, ignore_errors=True)
    lib.mkdir(parents=True)
    for f, t in SRC.items():
        p = W / "src" / f
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(t)
    r = subprocess.run(["docker", "run", "--rm", "--network", "none", "-u", cran.user(), "-e", "HOME=/tmp", "-v", f"{W}:/w", "-w", "/w/src", cran.IMG, "R", "CMD", "INSTALL", "-l", "/w/lib", "opt", "front"], capture_output=True, text=True)
    assert (lib / "front/DESCRIPTION").exists(), r.stderr[-800:]
    for p in ("opt", "front"):
        e = package.scan(lib / p)
        package.build(lib / p, W / "shadow" / p, {f for f in e if cran.META.match(f)}, "shadow", e)


build()
ix = {"front": {"hard": set(), "sug": {"opt"}, "version": "1.0"}, "opt": {"hard": set(), "sug": set(), "version": "1.0"}}
P = cran.Pkg(ix, "front", {"front", "opt"})
M, G, X = I.meta({"front", "opt"})
(P.d / "ex").mkdir(exist_ok=True)
rows, bad = [], 0
for i, (name, (code, ref, expect, note)) in enumerate(CASES.items()):
    t = f"case{i}"
    (P.d / "ex" / f"{t}.R").write_text(code)
    full = [x[0] for x in I.truth(P, t, 1)][3:]  # after library, options, set.seed
    g, early, _ = I.run(P, t, "guarded")
    df = [x.out for x in I.run(P, t, "default")[0]][3:]
    ok = I.islands.certify(g, P.all - P.hard, M, G, X, early, P.all)[3:]
    g = g[3:]
    got = "".join("-" if not o else "c" if s.out == r and not s.error else "x" for o, s, r in zip(ok, g, ref))
    k = next((j for j, s in enumerate(g) if s.refused), None)
    first = None
    if k is not None:  # event prefix: lines of the refused step written before the refusal cannot be seen in captured output; they are known by construction
        first = k + 1
    got += "".join("x" if o else "-" for o in ok[len(ref):])  # steps that the reference never reaches
    good = full == ref and got == expect
    bad += not good
    rows.append({"case": name, "script": code, "reference": ref, "reference_as_written": full == ref, "monitored": [s.out for s in g], "default": df, "refused_step": first, "status": got, "expected": expect, "as_expected": good,
                 "default_altered": df != ref, "note": note})
    print("ok " if good else "BAD", f"{name:42}", got, "" if good else f"expected {expect} full {full} mon {[s.out for s in g]} err {[s.error for s in g]}", "| default altered" if df != ref else "")
out = cran.RES.parent / "audit149"
out.mkdir(exist_ok=True)
(out / "boundary.json").write_text(json.dumps({"cases": rows, "n": len(rows), "certified_steps": sum(r["status"].count("c") for r in rows), "erroneous_steps": sum(r["status"].count("x") for r in rows)}, indent=1))
sys.exit(bool(bad))

"""Scripts written against the rules of the step analysis (D153, retrospective).  -> results/audit153/adversarial.json

They come from reading runner.R and islands.py and asking what these cannot see.  Three toy packages: `aux` and `front` are present, `opt` is missing.  Status per step: c certified and equal to the reference,
x certified although different, - not certified.  `PREFIX` holds prints of attributes of a missing file before any content is requested; there an x contradicts the certified prefix.  The last case appends
`sessionInfo()` to the script of Fig. 1 and needs the library of the study or of `make cran-check`; it is left out if neither exists.
usage: adversarial153.py [--write]      exit status 0 iff every script behaves as recorded here; the file is changed only with --write.  Needs only the R image.
"""
import json
import shutil
import subprocess
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "cran"))
import study as cran  # noqa: E402

LIBRARY = next((w for w in (cran.workdir("cran"), cran.workdir("check")) if (w / "lib/wsyn/DESCRIPTION").exists() and (w / "meta.json").exists()), None)
cran.W = cran.workdir("adversarial")
import island_study as I  # noqa: E402
from outassure import package, sandbox  # noqa: E402
from outassure.record import STRACE  # noqa: E402

W = cran.W
D = "Version: 1.0\nTitle: T\nDescription: D.\nLicense: MIT\nAuthor: A\nMaintainer: A <a@b.c>\n"
SRC = {
    "opt/DESCRIPTION": "Package: opt\n" + D + "Imports: methods, front\n",
    "opt/NAMESPACE": "export(f, sd)\nS3method(print, foo)\nimportFrom(front, Acc)\nimportClassesFrom(front, Acc)\nimport(methods)\nexportMethods(show)\n",
    "opt/R/a.R": 'f <- function() 2\nsd <- function(x) "sd of opt"\nprint.foo <- function(x, ...) cat("a nice foo\\n")\nsetMethod("show", "Acc", function(object) cat("show method of opt\\n"))\n.onAttach <- function(l, p) options(digits = 3)\n',
    "front/DESCRIPTION": "Package: front\n" + D + "Imports: methods, aux\nSuggests: opt\n",
    "front/NAMESPACE": "export(have, setst, getst, compact, Acc)\nimport(methods)\nimportFrom(aux, auxg)\nexportClasses(Acc)\n",
    "front/R/a.R": 'have <- function() requireNamespace("opt", quietly = TRUE)\n.st <- new.env()\n.st$v <- 1\nsetst <- function(v) { .st$v <- v; invisible() }\ngetst <- function() .st$v\ncompact <- function() { options(digits = 3); invisible() }\nAcc <- setClass("Acc", representation(b = "numeric"))\n',
    "aux/DESCRIPTION": "Package: aux\n" + D, "aux/NAMESPACE": "export(auxg)\n", "aux/R/a.R": 'auxg <- function() "aux attached"\n'}
ATTACH = "suppressWarnings(try(library(opt), silent = TRUE))\n"
X = "x <- if (have()) 1 else 2\n"
# name: (script, expected status)
AGAINST = {
    "search()": (ATTACH + 'print("package:opt" %in% search())', "-x"),
    "sessionInfo()": (ATTACH + "print(names(sessionInfo()$otherPkgs))", "-x"),
    ".packages()": (ATTACH + 'print("opt" %in% .packages())', "-x"),
    "loadedNamespaces()": ('invisible(have())\nprint("opt" %in% loadedNamespaces())', "-x"),
    "isNamespaceLoaded()": ('invisible(have())\nprint(isNamespaceLoaded("opt"))', "-x"),
    "query of a registered S3 method": ('invisible(have())\nprint(is.null(getS3method("print", "foo", optional = TRUE)))', "-x"),
    "library() over a vector of names, masked function": ('pkgs <- c("stats", "opt")\nfor (p in pkgs) suppressWarnings(try(library(p, character.only = TRUE), silent = TRUE))\nprint(sd(c(1, 2, 4)))', "c-x"),
    "formula stored before its variable is affected": ("y <- c(1, 2, 3.5)\nx <- c(1, 2, 3)\nm <- y ~ x\nx <- if (have()) c(1, 2, 3) else c(3, 1, 2)\nprint(unname(coef(lm(m))))", "ccc-x"),
    "stored expression": ("e <- quote(x + 1)\n" + X + "print(eval(e))", "c-x"),
    "function of the script named in a string": ("h <- function() x\n" + X + 'print(do.call("h", list()))', "c-x"),
    "function of the script stored in a list": ("L <- list(h = function() x)\n" + X + "print(L$h())", "c-x"),
    "position of an open connection": ('con <- textConnection(c("a", "b", "c"))\nif (have()) invisible(readLines(con, 1))\nprint(readLines(con, 1))', "c-x"),
    "state inside a present package": ("if (have()) setst(5)\nprint(getst())", "-x"),
    "present package attached in the reference only": ('if (have()) library(aux)\nprint(tryCatch(auxg(), error = function(e) "none"))', "-x"),
    "options set by a function of a present package": ("if (have()) compact()\nprint(pi)", "-x"),
    "options set by attaching the missing package": (ATTACH + "print(pi)", "-x"),
    "S4 method of the missing package": ("a <- Acc(b = 1)\ninvisible(have())\na", "c-x"),
    "file in the parent directory": ('if (have()) writeLines("x", "../tk_f.txt")\nprint(file.exists("../tk_f.txt"))', "-x"),
    "file in shared memory": ('if (have()) writeLines("x", "/dev/shm/tk_f.txt")\nprint(file.exists("/dev/shm/tk_f.txt"))', "-x"),
    "query of the kind of random generator": ('if (have()) RNGkind("Wichmann-Hill")\nprint(RNGkind()[1])', "-x"),
    "objects()": ('if (have()) zz <- 1\nprint("zz" %in% objects())', "--"),
    "output of a child process": ('x <- if (have()) "one" else "two"\nsystem(paste("echo", x))\nprint("end")', "--c"),
}
CONTROLS = {
    "masked function, package named in the step": (ATTACH + "print(sd(c(1, 2, 4)))", "--"),
    "function of the script called directly": ("h <- function() x\n" + X + "print(h())", "c--"),
    "ls()": ('if (have()) zz <- 1\nprint("zz" %in% ls())', "--"),
}
PREFIX = {
    "resolved path of the missing package": ('cat(normalizePath(system.file(package = "opt")), "\\n")', "x"),
    "permission bits": ('cat(format(file.info(system.file("R", "opt.rdb", package = "opt"))$mode), "\\n")', "x"),
    "unresolved path": ('cat(find.package("opt"), "\\n")', "c"),
    "size and modification time": ('i <- file.info(system.file("R", "opt.rdb", package = "opt"))\ncat(i$size, format(i$mtime, "%s"), "\\n")', "cc"),
}


def build():
    lib = W / "lib"
    if (lib / "opt/DESCRIPTION").exists():
        return
    shutil.rmtree(W, ignore_errors=True)
    lib.mkdir(parents=True)
    for f, t in SRC.items():
        p = W / "src" / f
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(t)
    r = subprocess.run(["docker", "run", "--rm", "--network", "none", "-u", cran.user(), "-e", "HOME=/tmp", "-v", f"{W}:/w", "-w", "/w/src", cran.IMG, "R", "CMD", "INSTALL", "--no-test-load", "-l", "/w/lib", "aux", "front", "opt"], capture_output=True, text=True)
    assert (lib / "opt/DESCRIPTION").exists(), r.stderr[-800:]
    for p in ("aux", "front", "opt"):
        e = package.scan(lib / p)
        package.build(lib / p, W / "shadow" / p, {f for f in e if cran.META.match(f)}, "shadow", e)


def session():
    """The script of Fig. 1 with `sessionInfo()` as its last line, on the real packages."""
    L = LIBRARY
    cran.W = I.W = L
    ix = cran.index()
    inst = {p.name for p in (L / "lib").iterdir() if (p / "DESCRIPTION").exists()}
    P = cran.Pkg(ix, "wsyn", inst)
    code = I.script(P, "clust_methods").rstrip() + "\nsessionInfo()\n"

    def go(mode):
        out = W / f"session_{mode}"
        shutil.rmtree(out, ignore_errors=True)
        (out / "wd").mkdir(parents=True)
        (out / "script.R").write_text(code)
        env = {"HOME": "/tmp", "R_LIBS": "/tk/lib", "LANG": "en_US.UTF-8", "TZ": "UTC", "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "COLUMNS": "80", "NO_COLOR": "1"}
        m = [(str(L / "lib"), "/tk/all", "ro"), (str(P.view(mode)), "/tk/lib", "ro"), (str(out), "/tk/out", "rw"), (str(I.RUNNER), "/tk/runner.R", "ro")] + ([(str(L / "shadow"), "/tk/sh", "ro")] if mode == "guarded" else [])
        cmd = sandbox.container(m, f"tk-{uuid.uuid4().hex[:10]}", env, cran.IMG, cwd="/tk/out/wd")
        i = cmd.index(f"{sandbox.SRC}:{sandbox.SRC}:ro")
        del cmd[i - 1:i + 1]
        subprocess.run([*cmd, *STRACE, "-o", "/tk/out/strace.txt", "Rscript", "--vanilla", "/tk/runner.R", "/tk/out/script.R", "/tk/out"], capture_output=True, timeout=240)
        st = I.islands.read_steps((out / "steps.txt").read_text(errors="replace"))
        with open(out / "strace.txt", errors="surrogateescape") as f:
            return st, I.islands.locate(f, st, "/tk/out/wd")
    ref, (g, early) = go("complete")[0], go("guarded")
    M, G, X_ = I.meta(inst)
    ok = I.islands.certify(g, P.all - P.hard, M, G, X_, early, P.all)
    u, v = ref[-1].out, g[-1].out
    return {"certified": ok[-1], "equal": u == v, "only_reference": [l for l in u if l not in v], "only_monitored": [l for l in v if l not in u]}


def main():
    build()
    ix = {"front": {"hard": {"aux"}, "sug": {"opt"}, "version": "1.0"}, "opt": {"hard": {"front"}, "sug": set(), "version": "1.0"}, "aux": {"hard": set(), "sug": set(), "version": "1.0"}}
    P = cran.Pkg(ix, "front", {"front", "opt", "aux"})
    M, G, X_ = I.meta({"front", "opt", "aux"})
    (P.d / "ex").mkdir(exist_ok=True)
    res, bad, n = {}, 0, 0
    for kind, cases in (("against", AGAINST), ("controls", CONTROLS), ("prefix", PREFIX)):
        res[kind] = []
        for name, (code, expect) in cases.items():
            n += 1
            t = f"case{n}"
            (P.d / "ex" / f"{t}.R").write_text(code)
            ref, (g, early, _) = I.run(P, t, "complete")[0][3:], I.run(P, t, "guarded")  # after library, options, set.seed
            ok, g = I.islands.certify(g, P.all - P.hard, M, G, X_, early, P.all)[3:], g[3:]
            assert kind == "prefix" or any(s.refused for s in g), name
            got = "".join("-" if not o else "c" if s.out == r.out and bool(s.error) == bool(r.error) else "x" for o, s, r in zip(ok, g, ref))
            bad += got != expect
            res[kind].append({"case": name, "script": code, "reference": [s.out for s in ref], "monitored": [s.out for s in g], "status": got, "as_recorded": got == expect})
            print("ok " if got == expect else "BAD", f"{kind:9}{name:52}", got, "" if got == expect else f"expected {expect}")
    if LIBRARY:
        res["session"] = session()
        bad += not (res["session"]["certified"] and not res["session"]["equal"])
        print("sessionInfo() after the script of Fig. 1:", "certified" if res["session"]["certified"] else "not certified", "and", "equal" if res["session"]["equal"] else "different")
    else:
        print("sessionInfo() after the script of Fig. 1: left out, no library with wsyn")
    if "--write" in sys.argv:
        out = I.RES0.parent / "audit153"
        out.mkdir(exist_ok=True)
        (out / "adversarial.json").write_text(json.dumps(res, indent=1))
    print("as recorded" if not bad else f"{bad} DIFFERENCES")
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()

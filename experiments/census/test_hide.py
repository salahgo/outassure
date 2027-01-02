"""Does the first program hide a package from every way of asking for it?  (D165 A7)  Needs the R image.  usage: test_hide.py

The package `aa` suggests `oo` and has one function per way of asking; each returns another value without `oo`.  ablate.R must record the question and see the difference."""
import json
import shutil
import subprocess
import sys

import census as C
import prepare

W = C.W / "test_hide"
shutil.rmtree(W, ignore_errors=True)
D = "Version: 1.0\nTitle: T\nDescription: D.\nLicense: MIT\nAuthor: A\nMaintainer: A <a@b.c>\n"
WAYS = {"requireNamespace": 'requireNamespace("oo", quietly = TRUE)', "require": 'suppressWarnings(require("oo", quietly = TRUE, character.only = TRUE))', "loadNamespace": 'is.environment(tryCatch(loadNamespace("oo"), error = function(e) NULL))',
        "colons": 'is.function(tryCatch(oo::k, error = function(e) NULL))', "find.package": 'length(find.package("oo", quiet = TRUE)) > 0', "system.file": 'nzchar(system.file(package = "oo"))', "packageVersion": 'inherits(tryCatch(utils::packageVersion("oo"), error = function(e) NULL), "package_version")',
        "packageDescription": 'is.list(suppressWarnings(utils::packageDescription("oo")))', "packageDescriptionField": '!is.na(suppressWarnings(utils::packageDescription("oo", fields = "Version")))', "installed.packages": 'requireNamespace("oo", quietly = TRUE) + ("oo" %in% rownames(utils::installed.packages())) > 0',
        "loaded": '{ requireNamespace("oo", quietly = TRUE); isNamespaceLoaded("oo") }', "loadedNamespaces": '{ requireNamespace("oo", quietly = TRUE); "oo" %in% loadedNamespaces() }'}
S = {"oo/DESCRIPTION": "Package: oo\n" + D, "oo/NAMESPACE": "export(k)\n", "oo/R/k.R": "k <- function() 1\n", "aa/DESCRIPTION": "Package: aa\n" + D + "Suggests: oo\n", "aa/NAMESPACE": "".join(f"export(f{i})\n" for i in range(len(WAYS))),
     "aa/R/a.R": "".join(f"f{i} <- function() if ({w}) c(1, 5) else 2\n" for i, w in enumerate(WAYS.values())), "aa/man/t.Rd": "\\name{t}\\alias{f0}\\title{T}\\description{D}\\examples{\n" + "".join(f"f{i}()\n" for i in range(len(WAYS))) + "}\n"}
for f, t in S.items():
    p = W / "src" / f
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(t)
(W / "lib").mkdir()
(W / "meta").mkdir()
(W / "out").mkdir()
run = lambda *c, env=(): subprocess.run(["docker", "run", "--rm", "--network", "none", "-u", C.cran.user(), "--tmpfs", "/tmp:exec", "-e", "HOME=/tmp", "-e", "R_LIBS=/tk/all", "-v", f"{W}/src:/src:ro", "-v", f"{W}/lib:/tk/all", "-v", f"{W}/meta:/tk/meta", "-v", f"{C.HERE}:/tk/census:ro", "-v", f"{W}/out:/tk/out", C.cran.IMG, *c], capture_output=True, text=True, check=True)  # noqa: E731
run("sh", "-c", "R CMD INSTALL -l /tk/all /src/oo /src/aa 2>&1")
prepare.prepare(W)
run("Rscript", "--vanilla", "/tk/census/ablate.R", "aa", "/tk/out/aa.jsonl", "20")
got = {}
for x in map(json.loads, open(W / "out/aa.jsonl")):
    if x.get("optional") == "oo":
        got[x["code"]] = {k: v["class"] for k, v in x["levels"].items() if "::" in k}
bad = {w: got.get(f"f{i}()") for i, w in enumerate(WAYS) if got.get(f"f{i}()") not in ({f"aa::f{i}": "value"}, {f"aa::f{i}": "missing"})}
print("as expected" if not bad else f"NOT HIDDEN OR NOT RECORDED {bad}")
shutil.rmtree(W, ignore_errors=True)
sys.exit(bool(bad))

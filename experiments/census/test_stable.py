"""The command `stable` on scripts whose dependence on an absent package is known.  (D168)  Needs the R image.  usage: test_stable.py

Each script runs with two libraries without the package `oo`, and again after `oo` has been installed in the first one.  "stable" before and another output after would be a false certificate.
All scripts run twice: with the libraries given by their paths, and with the first one given by a symbolic link (D169)."""
import json
import shutil
import subprocess
import sys

import census as C

W = C.W / "test_stable"
shutil.rmtree(W, ignore_errors=True)
SRC = C.HERE
while not (SRC / "src").is_dir():
    SRC = SRC.parent
PKG = "outassure" if (SRC / "src/outassure").is_dir() else "outassure"
S = {  # script -> verdict before the installation
    "plain": ("print(1 + 1)", "stable"), "usual": ('print(requireNamespace("oo", quietly = TRUE))', "not stable"), "ignored": ('invisible(requireNamespace("oo", quietly = TRUE)); print(7)', "not stable"),
    "first_library": ('print(length(find.package("oo", lib.loc = .libPaths()[1], quiet = TRUE)))', "not stable"), "second_library": ('print(nzchar(system.file(package = "oo", lib.loc = .libPaths()[2])))', "not stable"),
    "version": ('print(tryCatch(as.character(packageVersion("oo")), error = function(e) "none"))', "not stable"), "listing": ('print("oo" %in% rownames(installed.packages()))', "undecided"),
    "packages_all": ('print("oo" %in% .packages(all.available = TRUE))', "undecided"), "file_exists": ('print(any(file.exists(file.path(.libPaths(), "oo"))))', "not stable"),
    "other_root": ('dir.create("/tmp/ll", FALSE); .libPaths(c("/tmp/ll", .libPaths())); print(requireNamespace("oo", quietly = TRUE))', "undecided"),
    "other_lib_loc": ('print(length(find.package("pp", lib.loc = "/w/elsewhere", quiet = TRUE)))', "undecided"), "part": ('print(length(find.package("inst2", lib.loc = .libPaths()[1], quiet = TRUE)))', "undecided"),
    "suppressed": ('suppressMessages({ if (!requireNamespace("oo", quietly = TRUE)) message("no oo") }); print(3)', "not stable"), "installed": ('print(requireNamespace("inst2", quietly = TRUE))', "stable"), "random": ('print(Sys.time()); print(Sys.getpid())', "undecided"),
    "fails": ('library(oo)', "not stable"),
    "environment": ('print(dir.exists(file.path(strsplit(Sys.getenv("R_LIBS"), ":")[[1]][1], "oo")))', "not stable"), "environment_loc": ('print(nzchar(system.file(package = "oo", lib.loc = strsplit(Sys.getenv("R_LIBS"), ":")[[1]][1])))', "not stable"),
    "environment_list": ('print("oo" %in% list.files(strsplit(Sys.getenv("R_LIBS"), ":")[[1]][1]))', "undecided"), "alias": ('print(dir.exists("/w/alias/oo"))', "not stable"), "relative": ('setwd("/w/s"); print(file.exists("../alias/oo/DESCRIPTION"))', "not stable"),
    "mount": ('print(dir.exists("/mount/oo"))', "not stable"), "own_link": ('unlink("/tmp/k"); invisible(file.symlink("/w/l1", "/tmp/k")); print(file.exists("/tmp/k/oo")); invisible(unlink("/tmp/k"))', "not stable"),
    "proc": ('setwd("/w/l1"); print(file.exists("/proc/self/cwd/oo"))', "undecided"), "proc_root": ('print(file.exists("/proc/self/root/w/l1/oo"))', "undecided"), "child": ('print(system("test -e /w/alias/oo"))', "not stable"), "child_cd": ('print(system("cd /w/alias && test -e oo"))', "not stable"),
    "tar": ('cat(system("tar cf - -C /w l1 | wc -c", intern = TRUE))', "undecided"), "cwd": ('setwd(.libPaths()[1]); print(file.exists("oo"))', "not stable"), "fork": ('print(unlist(parallel::mclapply(1:2, function(i) file.exists(file.path(.libPaths()[1], "oo")))))', "not stable"),
    "cluster": ('cl <- parallel::makeCluster(1); print(unlist(parallel::clusterEvalQ(cl, requireNamespace("oo", quietly = TRUE)))); parallel::stopCluster(cl)', "not stable"),
    "glob": ('print(length(Sys.glob("/w/alias/o*")))', "undecided"), "project": ('print(file.exists("DESCRIPTION"))', "stable"), "elsewhere": ('print(file.exists("/w/elsewhere/oo"))', "stable")}
# the first library holds an empty directory `emp` and a link `dan` to nowhere; both packages are then installed in the second library (D170)
S |= {"empty_dir": ('print(requireNamespace("emp", quietly = TRUE))', "not stable"), "empty_dir_sf": ('print(nzchar(system.file(package = "emp")))', "not stable"), "dangling": ('print(length(find.package("dan", quiet = TRUE)))', "not stable"),
      "package_link": ('setwd("/w/s"); print(dir.exists("pkg"))', "not stable"), "file_link": ('setwd("/w/s"); print(file.exists("desc"))', "not stable"), "parent": ('print(file.exists(file.path(.libPaths()[1], "oo", "..")))', "not stable"),
      "removed_link": ('setwd(tempdir()); invisible(file.symlink("/w/s/pkg", "a")); print(file.exists("a")); invisible(file.remove("a"))', "not stable")}
# the second library holds a damaged package `dam`; it and a package with the name `translations` are then installed in the first library (D171)
S |= {"damaged": ('print(requireNamespace("dam", quietly = TRUE))', "not stable"), "translations": ('print(requireNamespace("translations", quietly = TRUE))', "not stable"), "translations_sf": ('print(nchar(system.file(package = "translations", lib.loc = .libPaths()[1])) > 0)', "not stable"),
      "translations_fork": ('print(unlist(parallel::mclapply(1:2, function(i) file.exists(file.path(.libPaths()[1], "translations/DESCRIPTION")))))', "not stable"), "language": ('Sys.setenv(LANGUAGE = "de"); print(try(log(-1), silent = TRUE)); print(system("Rscript -e 1", intern = TRUE))', "stable")}
KNOWN = {"links": 'cat(system("stat -c %h /w/l1", intern = TRUE))'}  # documented limit: false certificates
D = "Version: 1.0\nTitle: T\nDescription: D.\nLicense: MIT\nAuthor: A\nMaintainer: A <a@b.c>\n"
for p in ("oo", "inst2", "emp", "dan", "dam", "translations"):
    (W / "src" / p).mkdir(parents=True)
    (W / "src" / p / "DESCRIPTION").write_text(f"Package: {p}\n" + D)
    (W / "src" / p / "NAMESPACE").write_text("")
for d in ("l1", "l2", "s", "elsewhere"):
    (W / d).mkdir()
(W / "alias").symlink_to("l1")
(W / "l1/emp").mkdir()
(W / "l2/dam/Meta").mkdir(parents=True)
for f in ("DESCRIPTION", "Meta/package.rds"):
    (W / "l2/dam" / f).write_text("")
(W / "l1/dan").symlink_to("/nowhere")
(W / "s/pkg").symlink_to("../l1/oo")
(W / "s/desc").symlink_to("../l1/oo/DESCRIPTION")
for n, code in [*((n, c) for n, (c, _) in S.items()), *KNOWN.items()]:
    (W / "s" / f"{n}.R").write_text(code + "\n")
sh = f"""export PYTHONPATH=/code/src; R CMD INSTALL -l /w/l2 /w/src/inst2 >/dev/null 2>&1
for k in before after; do for how in l1 alias; do export R_LIBS=/w/$how:/w/l2 how k; echo {" ".join([*S, *KNOWN])} | tr ' ' '\\n' | xargs -P 8 -I@ sh -c 'mkdir -p /tmp/@; TMPDIR=/tmp/@ python3 -m {PKG}.stable /w/s/@.R --repeat --json > /w/@.$how.$k.json; echo $? > /w/@.$how.$k.exit'; done; R CMD INSTALL -l /w/l1 /w/src/oo /w/src/dam /w/src/translations >/dev/null 2>&1; R CMD INSTALL -l /w/l2 /w/src/emp /w/src/dan >/dev/null 2>&1; done"""
subprocess.run(["docker", "run", "--rm", "--network", "none", "-u", C.cran.user(), "-e", "HOME=/tmp", "-v", f"{W}:/w", "-v", f"{W}/l1:/mount", "-v", f"{SRC}:/code:ro", C.cran.IMG, "sh", "-c", sh], check=True)
bad = 0
for n, (_, want) in S.items():
    for how in ("l1", "alias"):
        b, a = (json.loads((W / f"{n}.{how}.{k}.json").read_text()) for k in ("before", "after"))
        code = int((W / f"{n}.{how}.before.exit").read_text())
        false = b["verdict"] == "stable" and (a["stdout"], a["status"]) != (b["stdout"], b["status"])
        ok = b["verdict"] == want and not false and code == {"stable": 0, "not stable": 1, "undecided": 2}[want]
        bad += not ok
        print("ok  " if ok else "BAD ", f"{n:17}{how:6}", b["verdict"], "| output after installing oo:", "same" if a["stdout"] == b["stdout"] else "other", "" if ok else {k: v for k, v in b.items() if k != "stdout"})
for n in KNOWN:
    b, a = (json.loads((W / f"{n}.l1.{k}.json").read_text()) for k in ("before", "after"))
    print("KNOWN LIMIT", n, b["verdict"], "| output after installing oo:", "same" if a["stdout"] == b["stdout"] else "other")
shutil.rmtree(W, ignore_errors=True)
print(f"as expected, {2 * len(S)} runs" if not bad else f"{bad} WRONG")
sys.exit(bool(bad))

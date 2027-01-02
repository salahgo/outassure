"""Required packages of every package of the snapshot, from the installed descriptions.  -> workdir census/meta/hard.rds"""
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "cran"))
import study as cran  # noqa: E402



def prepare(W):
    (W / "meta").mkdir(exist_ok=True)
    code = r'''p <- list.files("/tk/all"); p <- p[file.exists(file.path("/tk/all", p, "DESCRIPTION"))]
f <- function(q) { d <- read.dcf(file.path("/tk/all", q, "DESCRIPTION"), c("Depends", "Imports", "LinkingTo")); x <- unlist(strsplit(d[!is.na(d)], ",")); x <- sub("[ \n\t(].*", "", trimws(x)); setdiff(x[nzchar(x)], "R") }
h <- setNames(lapply(p, f), p); saveRDS(h, "/tk/meta/hard.rds"); cat(length(h), "packages\n")'''
    subprocess.run(["docker", "run", "--rm", "--network", "none", "-u", cran.user(), "-v", f"{W}/lib:/tk/all:ro", "-v", f"{W}/meta:/tk/meta", cran.IMG, "Rscript", "--vanilla", "-e", code], check=True)


if __name__ == "__main__":
    prepare(Path(os.environ.get("CENSUS_WORK") or cran.workdir("census")))

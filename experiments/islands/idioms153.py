"""Use of the idioms of adversarial153.py in the replication scripts of the screened JSS articles (D153).  -> results/audit153/idioms.json
The scripts are parsed by R; comments and strings do not count.  Articles: those of enrol.jsonl with an R script.  The scripts themselves are not redistributed, only the article numbers are recorded."""
import json
import subprocess

from island_study import *  # noqa: F401,F403

J, OUT = cran.workdir("jss") / "cases", RES0.parent / "audit153"
CODE = r'''
a <- commandArgs(TRUE); fs <- readLines("/o/files.txt")
walk <- function(x, art) {
  hit <- function(k) cat("HIT", art, k, sep = "\t", "\n")
  if (is.call(x)) {
    f <- if (is.symbol(x[[1]])) as.character(x[[1]]) else ""
    if (f %in% c("sessionInfo", "session_info")) hit("sessionInfo")
    if (f %in% c("search", "loadedNamespaces", ".packages") && length(x) == 1) hit("search")
    if (f %in% c("library", "require") && any(names(x) == "character.only")) hit("library over names")
    if (f == "options") hit("options")
    if (f %in% c("<-", "=") && length(x) == 3 && is.call(x[[3]]) && is.symbol(x[[3]][[1]])) {
      g <- as.character(x[[3]][[1]])
      if (g %in% c("~", "as.formula", "formula")) hit("stored formula")
      if (g %in% c("quote", "expression", "bquote")) hit("stored expression")
    }
    for (y in as.list(x)) if (!missing(y)) walk(y, art)
  } else if (is.pairlist(x)) for (y in as.list(x)) if (!missing(y)) walk(y, art)
}
for (f in fs) { art <- sub("/.*", "", f); e <- tryCatch(parse(file.path("/c", f), keep.source = FALSE), error = function(z) NULL)
  cat(if (is.null(e)) "UNPARSED" else "PARSED", art, f, sep = "\t", "\n"); for (y in as.list(e)) walk(y, art) }'''
ids = [json.loads(l)["id"] for l in open(RES0.parent / "jss/enrol.jsonl")]
files = [p.relative_to(J).as_posix() for i in ids for d in [J / i / "state"] if d.exists() for p in sorted([*d.glob("*"), *d.glob("*/*")]) if p.suffix.lower() == ".r" and p.is_file() and p.stat().st_size < 2_000_000]
O = cran.workdir("idioms153")
O.mkdir(parents=True, exist_ok=True)
(O / "files.txt").write_text("\n".join(files) + "\n")
(O / "count.R").write_text(CODE)
o = subprocess.run(["docker", "run", "--rm", "--network", "none", "-v", f"{J}:/c:ro", "-v", f"{O}:/o:ro", cran.IMG, "Rscript", "--vanilla", "/o/count.R"], capture_output=True, text=True, check=True).stdout
rows = [l.rstrip("\t").split("\t") for l in o.splitlines()]
parsed = sorted({r[1] for r in rows if r[0] == "PARSED"})
hits = {}
for r in rows:
    if r[0] == "HIT" and r[1] in parsed:
        hits.setdefault(r[2], set()).add(r[1])
OUT.mkdir(exist_ok=True)
(OUT / "idioms.json").write_text(json.dumps({"screened": len(ids), "with_script": len({f.split("/")[0] for f in files}), "parsed": len(parsed), "files": len(files), "unparsed_files": sum(r[0] == "UNPARSED" for r in rows), "articles": {k: sorted(v) for k, v in sorted(hits.items())}}, indent=1))
print(len(ids), "screened,", len(parsed), "with a script that R parses;", {k: len(v) for k, v in hits.items()})

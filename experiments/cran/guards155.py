"""What the guards in altered scripts without a message do (D155 A3, retrospective).  -> results/cran/guards155.json"""
import json
import subprocess
from pathlib import Path

from study import IMG, RES, W, user

q = [(o["package"], o["topic"]) for d in ("", "skip400/", "skip800/", "skip1200/") for o in json.loads((RES / f"{d}notices.json").read_text()) if not o["notice"]]
code = r'''test <- function(x) { n <- all.names(x); any(n %in% c("requireNamespace", "require", "library", "system.file") | grepl("(installed|available|loadable)$", n)) }
for (a in readLines("/w/guards155.txt")) {
  x <- strsplit(a, "::")[[1]]; db <- tools::Rd_db(x[1], lib.loc = "/tk/all"); r <- db[[paste0(x[2], ".Rd")]]
  if (is.null(r)) { cat("@@", a, "none", "\n", sep = "\t"); next }
  t <- tempfile(); tools::Rd2ex(r, t); ex <- parse(t, keep.source = FALSE); g <- els <- ro <- 0
  walk <- function(e) if (is.call(e)) {
    if (identical(e[[1]], as.name("if")) && test(e[[2]])) { g <<- g + 1; if (length(e) == 4) els <<- els + 1; if ("withAutoprint" %in% all.names(e[[3]])) ro <<- ro + 1 }
    for (y in as.list(e)) if (!missing(y)) walk(y) } else if (is.pairlist(e)) for (y in as.list(e)) if (!missing(y)) walk(y)
  for (e in as.list(ex)) walk(e)
  cat("@@", a, g, els, ro, "\n", sep = "\t") }'''
(W / "guards155.txt").write_text("".join("::".join(x) + "\n" for x in q))
r = subprocess.run(["docker", "run", "--rm", "--network", "none", "-u", user(), "-v", f"{W}/lib:/tk/all:ro", "-v", f"{W}/guards155.txt:/w/guards155.txt:ro", IMG, "Rscript", "--vanilla", "-e", code], capture_output=True, text=True)
rows = [l.split("\t")[1:5] for l in r.stdout.splitlines() if l.startswith("@@")]
assert len(rows) == len(q), r.stderr[-400:]
v = [{"script": a, "guards": int(g), "with_else": int(e), "examplesIf": int(o)} for a, g, e, o in rows]
s = {"scripts": len(v), "guarded": sum(x["guards"] > 0 for x in v), "with_else": sum(x["with_else"] > 0 for x in v), "examplesIf": sum(x["examplesIf"] > 0 for x in v), "packages": len({x["script"].split("::")[0] for x in v}),
     "packages_with_else": sorted({x["script"].split("::")[0] for x in v if x["with_else"]}), "unguarded": [x["script"] for x in v if not x["guards"]]}
(RES / "guards155.json").write_text(json.dumps({**s, "rows": v}, indent=1))
print({k: x for k, x in s.items()})

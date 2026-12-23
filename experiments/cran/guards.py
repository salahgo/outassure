"""How many altered scripts without a notice contain an explicit guard for missing packages? (D144, post hoc)  -> results/cran/guards.json"""
import collections
import json
import subprocess

from study import IMG, RES, W, user

q = [(o["package"], o["topic"]) for d in ("", "skip400/", "skip800/", "skip1200/") for o in json.loads((RES / f"{d}notices.json").read_text()) if not o["notice"]]
code = r'''for (a in commandArgs(TRUE)) {
  x <- strsplit(a, "::")[[1]]; db <- tools::Rd_db(x[1], lib.loc = "/tk/all"); t <- tempfile(); r <- db[[paste0(x[2], ".Rd")]]
  if (is.null(r)) { cat("@@", a, "NA\n"); next }
  tools::Rd2ex(r, t); s <- paste(readLines(t), collapse = "\n")
  cat("@@", a, grepl("if *\\(.*(requireNamespace|require|installed|is_installed|_available|getenv)", s), "\n") }'''
r = subprocess.run(["docker", "run", "--rm", "-u", user(), "-v", f"{W}/lib:/tk/all:ro", IMG, "Rscript", "--vanilla", "-e", code, *["::".join(x) for x in q]], capture_output=True, text=True)
c, p = collections.Counter(), collections.defaultdict(set)
for l in r.stdout.splitlines():
    if l.startswith("@@"):
        _, a, b = l.split()[:3]
        c[b] += 1
        p[b].add(a.split("::")[0])
print(len(q), c, {k: len(v) for k, v in p.items()}, sorted(p["FALSE"]))
(RES / "guards.json").write_text(json.dumps({"scripts": len(q), "guarded": c["TRUE"], "packages_unguarded": sorted(p["FALSE"])}))

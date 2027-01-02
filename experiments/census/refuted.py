"""Why did the second program refute findings of the census?  For every refuted unit that persisted against six controls: is the optional package looked up while the package under test is loaded (in the library without it)?  Was it already loaded before the expression (in the complete library)?  -> results/census/refuted.json"""
import collections
import json
import re
import subprocess

import analyse as a
import absent as B  # noqa: E402

F = [x for x in json.loads((a.RES / "final.json").read_text()) if x["final"] == "refuted" and x["persists"] and x["purpose"] == "result"]
code = r'''a <- commandArgs(TRUE); f <- tempfile(fileext = ".R"); db <- tools::Rd_db(a[1], lib.loc = "/tk/all"); tools::Rd2ex(db[[paste0(a[2], ".Rd")]], f, commentDonttest = FALSE); ex <- parse(f, keep.source = FALSE)
suppressWarnings(suppressMessages(library(a[1], character.only = TRUE))); at <- a[4] %in% loadedNamespaces(); setwd(dirname(tempfile())); grDevices::pdf(NULL); set.seed(1)
sink(tempfile()); for (i in seq_len(as.integer(a[3]) - 1L)) try(suppressWarnings(suppressMessages({ w <- withVisible(eval(ex[[i]], globalenv())); if (w$visible) print(w$value) })), silent = TRUE); sink()
cat(sprintf("\nLOADED\t%s\t%s\n", at, a[4] %in% loadedNamespaces()))'''
out = []
for x in F:
    p = subprocess.run(["docker", "run", "--rm", "--network", "none", "-u", B.cran.user(), "--memory", "8g", "--tmpfs", "/tmp:exec", "-e", "HOME=/tmp", "-e", "R_LIBS=/tk/all", "-v", f"{B.W}/lib:/tk/all:ro", B.cran.IMG, "timeout", "200", "Rscript", "--vanilla", "-e", code, x["package"], x["topic"], str(x["i"]), x["optional"]], capture_output=True, text=True, errors="replace")
    r = next((q.split("\t")[1:] for q in p.stdout.splitlines() if q.startswith("LOADED")), ["?", "?"])
    v = B.view(x["optional"])
    q = subprocess.run(["docker", "run", "--rm", "--network", "none", "--cap-drop", "ALL", "-u", B.cran.user(), "--tmpfs", "/tmp:exec", "-e", "HOME=/tmp", "-e", "R_LIBS=/tk/view", "-v", f"{B.W}/lib:/tk/all:ro", "-v", f"{v}:/tk/view:ro", B.cran.IMG, "strace", "-f", "-qq", "-e", "trace=%file", "Rscript", "--vanilla", "-e",
                        f'suppressMessages(library({x["package"]}))'], capture_output=True, text=True, errors="replace")
    r.append(str(f'"/tk/view/{x["optional"]}/' in q.stderr or f'"/tk/view/{x["optional"]}"' in q.stderr))
    out.append({k: x[k] for k in ("package", "function", "optional", "topic", "i", "repetition", "content", "detail")} | {"loaded_with_package": r[0], "loaded_before_expression": r[1], "asked_while_loading": r[2]})
    out[-1]["reason"] = "clock" if x["content"] == "clock" or re.search(r"\b20\d{12}\b", x["detail"]) else "elsewhere" if not x["own_value"] else "asked while loading" if r[2] == "True" else "loaded before" if "TRUE" in r[:2] else "attribute" if x["repetition"] == "dress" else "tolerance" if x["kind"] == "number" else "other"  # all.equal() compares a mean difference with the size of the whole vector
    print(x["package"], x["function"], x["optional"], x["repetition"], r, x["detail"][:60].replace("\n", " "), flush=True)
(a.RES / "refuted.json").write_text(json.dumps(out, indent=0))
print(collections.Counter(x["reason"] for x in out))

# Did both programs see the same change?  (D173, M0)  usage: Rscript match.R DIR OUT.jsonl      DIR/CELL/{full1,full2,absent}.rds, cell.json
# The objects that the second program stored are compared with the comparator of the first program.  One line per cell, expression and level (function or `value`).
a <- commandArgs(TRUE); here <- dirname(sub("--file=", "", grep("--file=", commandArgs(FALSE), value = TRUE))); cmp <- new.env(parent = baseenv()); sys.source(file.path(here, "compare.R"), cmp)
js <- function(x) jsonlite::toJSON(x, auto_unbox = TRUE, na = "null", null = "null", digits = 8)
con <- file(a[2], "w")
for (k in list.dirs(a[1], recursive = FALSE)) {
  f <- file.path(k, c("full1.rds", "full2.rds", "absent.rds")); if (!all(file.exists(f))) next
  x <- tryCatch(suppressWarnings(suppressMessages(lapply(f, readRDS))), error = function(e) NULL); if (is.null(x)) next
  c0 <- jsonlite::fromJSON(file.path(k, "cell.json"))
  for (i in setdiff(names(x[[1]]), "stopped")) {
    p <- x[[1]][[i]]; q <- x[[2]][[i]]; r <- x[[3]][[i]]; if (is.null(r) || !is.null(p$error) || !is.null(r$error)) next
    for (n in c("value", union(names(p$ret), names(r$ret)))) {
      g <- if (n == "value") function(z) z$value else function(z) z$ret[[n]]
      d <- tryCatch(suppressWarnings(cmp$compare(g(p), g(r), g(q))), error = function(e) list(class = "failed", path = "", detail = conditionMessage(e), rel = NA))
      v <- tryCatch(suppressWarnings(cmp$compare(g(p), g(q))), error = function(e) list(class = "failed", path = ""))  # do two complete runs differ, and where?
      cat(js(list(varies = if (v$class == "same") NULL else paste(v$class, v$path), cell = basename(k), i = as.integer(i), level = n, class = d$class, path = d$path, detail = d$detail, rel = d$rel, returns = c(length(p$ret[[n]]), length(r$ret[[n]])))), "\n", sep = "", file = con)
    }
  }
}
close(con)

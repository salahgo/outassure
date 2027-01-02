# Differences of the values that crossed.R stored (D174).  usage: Rscript crossed_judge.R ABSENT_DIRS... DIR OUT.jsonl
a <- commandArgs(TRUE); n <- length(a); here <- dirname(sub("--file=", "", grep("--file=", commandArgs(FALSE), value = TRUE))); cmp <- new.env(parent = baseenv()); sys.source(file.path(here, "compare.R"), cmp)
rd <- function(f) tryCatch(suppressWarnings(suppressMessages(readRDS(f))), error = function(e) NULL)
con <- file(a[n], "w")
for (k in list.dirs(a[n - 1], recursive = FALSE)) { c0 <- jsonlite::fromJSON(file.path(k, "cell.json")); old <- Filter(dir.exists, file.path(a[seq_len(n - 2)], basename(k)))[1]
  for (i in c0$steps) { x <- lapply(c("full1", "full2", "absent"), function(m) rd(file.path(k, paste0(m, "_", i, ".rds")))); o <- lapply(c("full1", "full2"), function(m) rd(file.path(old, paste0(m, ".rds")))[[as.character(i)]])
    for (f in c0$functions) { g <- function(z) z$ret[[f]]; d <- function(u, v, w = u) tryCatch(suppressWarnings(cmp$compare(u, v, w))[c("class", "path", "detail")], error = function(e) list(class = "failed", path = "", detail = conditionMessage(e)))
      ok <- !any(vapply(x, is.null, NA)); r <- list(cell = basename(k), i = i, level = f, ran = ok)
      if (ok) r <- c(r, list(errors = lapply(x, function(z) if (is.null(z$error)) "" else z$error), returns = vapply(x, function(z) length(g(z)), 1L), restored = d(g(o[[1]]), g(x[[1]]), g(o[[2]])), change = d(g(x[[1]]), g(x[[3]]), g(x[[2]])), cond = setdiff(x[[3]]$cond, x[[1]]$cond)))
      cat(jsonlite::toJSON(r, auto_unbox = TRUE, null = "null", na = "null"), "\n", sep = "", file = con) } } }
close(con)

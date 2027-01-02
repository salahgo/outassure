# Compares the runs of absent.R with functions of base R only: identical() and all.equal().  usage: Rscript judge.R DIR      DIR/*/{full1,full2,absent}.rds -> DIR/judged.tsv
# verdict per level: same (equal up to 1e-6), dress (equal without attributes), content, unstable (two complete runs differ), error, stopped, none
d <- commandArgs(TRUE)[1]; con <- file(file.path(d, "judged.tsv"), "w")
plain <- function() { m <- get(".__S3MethodsTable__.", baseenv()); rm(list = setdiff(ls(m, pattern = "^all[.]equal[.]"), ls(baseenv())), envir = m) }  # packages of the objects just read register methods that ignore parts (D165 A6)
eq <- function(x, y, attr = TRUE) isTRUE(tryCatch(all.equal(x, y, tolerance = 1e-6, check.attributes = attr, check.environment = FALSE), error = function(e) identical(x, y)))
slots <- function(x, d = 0) isS4(x) || (is.list(x) && d < 3 && any(vapply(unclass(x), slots, NA, d + 1)))  # a slot is content, although R stores it as an attribute
verdict <- function(a, b, c) if (!eq(a, b)) "unstable" else if (is.null(a) != is.null(c)) "content" else if (eq(a, c)) "same" else if (eq(a, c, FALSE) && !is.character(a) && !slots(a)) "dress" else "content"
for (k in list.dirs(d, recursive = FALSE)) {
  f <- file.path(k, c("full1.rds", "full2.rds", "absent.rds")); if (!all(file.exists(f[1:2]))) { cat(basename(k), 0, "run", "no complete run", "\n", sep = "\t", file = con); next }
  x <- tryCatch(lapply(f[1:2], readRDS), error = function(e) NULL); y <- tryCatch(readRDS(f[3]), error = function(e) NULL); if (is.null(x)) next
  plain()
  for (i in setdiff(names(x[[1]]), "stopped")) {
    a <- x[[1]][[i]]; b <- x[[2]][[i]]; c <- y[[i]]; say <- function(level, v, note = "") cat(basename(k), i, level, v, gsub("[\t\n]", " ", substr(note, 1, 300)), "\n", sep = "\t", file = con)
    if (is.null(y) || is.null(c)) { say("run", if (is.null(y)) "crash" else "stopped"); next }
    if (!is.null(a$error)) { say("run", "error in the complete run"); next }
    if (!is.null(c$error)) { say("run", "error", c$error); next }
    new <- setdiff(c$cond, a$cond); say("cond", if (length(new)) "new" else "none", paste(new, collapse = " // "))
    say("value", verdict(a$value, b$value, c$value)); say("output", verdict(a$out, b$out, c$out), paste(utils::head(setdiff(c$out, a$out), 2), collapse = " // "))
    for (n in union(names(a$ret), names(c$ret))) say(n, verdict(a$ret[[n]], b$ret[[n]], c$ret[[n]]))
  }
}
close(con)

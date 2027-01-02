# Component-wise judgement (D165 A2) with all.equal() of base R: components that differ between two complete runs are left out.  usage: Rscript judge2.R DIR   -> DIR/judged2.tsv (cell, expression, number of components, the first four, functions whose returned value differs)
d <- commandArgs(TRUE)[1]; con <- file(file.path(d, "judged2.tsv"), "w")
plain <- function() { m <- get(".__S3MethodsTable__.", baseenv()); rm(list = setdiff(ls(m, pattern = "^all[.]equal[.]"), ls(baseenv())), envir = m) }  # packages of the objects just read register methods that ignore parts (D165 A6)
eq <- function(x, y) isTRUE(tryCatch(all.equal(x, y, tolerance = 1e-6, check.environment = FALSE), error = function(e) identical(x, y)))
parts <- function(x) tryCatch(parts_(x), error = function(e) NULL)  # an object whose pointers did not survive saving has no parts
parts_ <- function(x) if (isS4(x) && !is.list(x)) { n <- methods::slotNames(x); setNames(lapply(n, function(s) attr(x, s, TRUE)), n) } else if (is.list(x) && length(x)) { u <- unclass(x); attributes(u) <- list(names = names(u)); if (is.null(names(u))) names(u) <- seq_along(u); u } else NULL
walk <- function(a, b, c, path = "", depth = 0) {  # paths of stable components that differ
  if (!eq(a, b)) {
    p <- parts(a); q <- parts(b); r <- parts(c)
    if (is.null(p) || is.null(q) || depth > 6) return(character())
    if (is.null(r)) return(if (is.null(c)) paste0(path, " (gone)") else character())
    out <- character(); for (n in unique(intersect(names(p), names(q)))) out <- c(out, if (!n %in% names(r)) paste0(path, "$", n, " (gone)") else walk(p[[n]], q[[n]], r[[n]], paste0(path, "$", n), depth + 1))
    return(out)
  }
  if (is.environment(a) || is.function(a) || eq(a, c)) character() else if (is.null(c)) paste0(path, " (gone)") else if (!is.character(a) && !isS4(a) && isTRUE(tryCatch(all.equal(a, c, tolerance = 1e-6, check.attributes = FALSE), error = function(e) FALSE)) && !is.list(a)) character() else path
}
for (k in list.dirs(d, recursive = FALSE)) {
  x <- tryCatch(suppressWarnings(lapply(file.path(k, c("full1.rds", "full2.rds", "absent.rds")), readRDS)), error = function(e) NULL); if (is.null(x)) next
  plain()
  for (i in setdiff(names(x[[1]]), "stopped")) {
    a <- x[[1]][[i]]; b <- x[[2]][[i]]; c <- x[[3]][[i]]; if (is.null(c) || !is.null(a$error) || !is.null(c$error)) next
    of <- lapply(setNames(names(a$ret), names(a$ret)), function(n) tryCatch(walk(a$ret[[n]], b$ret[[n]], c$ret[[n]], n), error = function(e) character()))  # returned values, per function
    w <- c(tryCatch(walk(a$value, b$value, c$value, "value"), error = function(e) character()), unlist(of))
    cat(basename(k), i, length(w), gsub("[\t\n]", " ", substr(paste(utils::head(w, 4), collapse = " ; "), 1, 300)), paste(names(of)[lengths(of) > 0], collapse = "|"), "\n", sep = "\t", file = con)  # the last column names the functions whose returned value differs (D168)
  }
}
close(con)

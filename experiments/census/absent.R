# Second implementation of the experiment (D165): the optional package is really absent, nothing of R is modified.  Shares no code with ablate.R and compare.R.
# usage: Rscript absent.R PACKAGE TOPIC "I1,I2" "pkg::fn|pkg::fn" OUT.rds      runs the example up to the last expression and keeps, for the expressions I, value, printed text, conditions and what the functions returned
a <- commandArgs(TRUE); wanted <- as.integer(strsplit(a[3], ",")[[1]]); fns <- strsplit(a[4], "|", fixed = TRUE)[[1]]
keep <- new.env(); keep$ret <- list(); keep$res <- list(); keep$now <- FALSE
f <- tempfile(fileext = ".R"); db <- tools::Rd_db(a[1], lib.loc = Sys.getenv("FULL")); tools::Rd2ex(db[[paste0(a[2], ".Rd")]], f, commentDonttest = FALSE); ex <- parse(f, keep.source = FALSE)
options(warn = 1, device.ask.default = FALSE, width = 80, cli.num_colors = 1L, crayon.enabled = FALSE, browser = "false", timeout = 5)
suppressWarnings(suppressMessages(library(a[1], character.only = TRUE)))
setwd(dirname(tempfile())); dir.create("w"); setwd("w"); grDevices::pdf(NULL)
options(keep_absent = keep)
for (x in fns) { p <- strsplit(x, "::", fixed = TRUE)[[1]]
  code <- bquote({ k <- getOption("keep_absent"); if (k$now && length(k$ret[[.(x)]]) < 4) k$ret[[.(x)]] <- c(k$ret[[.(x)]], list(list(returnValue()))) })
  # the namespace holds one copy, the attached package another; examples call the second (D165 A5)
  for (w in list(asNamespace(p[1]), if (paste0("package:", p[1]) %in% search()) as.environment(paste0("package:", p[1])))) if (!is.null(w) && exists(p[2], envir = w, inherits = FALSE))
    try(suppressMessages(trace(p[2], exit = code, print = FALSE, where = w)), silent = TRUE) }
rm(list = setdiff(ls(all.names = TRUE), c("ex", "wanted", "keep", "a"))); .M <- list(ex = ex, wanted = wanted, keep = keep, out = a[5]); rm(ex, wanted, keep, a)
set.seed(1)
(function(M) {
  for (i in seq_len(max(M$wanted))) {
    cond <- character(); M$keep$ret <- list(); M$keep$now <- i %in% M$wanted; o <- NULL
    r <- tryCatch(withCallingHandlers({ o <- utils::capture.output(v <- { w <- withVisible(eval(M$ex[[i]], globalenv())); if (w$visible) { if (isS4(w$value)) methods::show(w$value) else print(w$value) }; w$value }); list(value = v) },
      warning = function(w) { cond <<- c(cond, conditionMessage(w)); invokeRestart("muffleWarning") }, message = function(w) { cond <<- c(cond, conditionMessage(w)); invokeRestart("muffleMessage") }), error = function(e) list(error = conditionMessage(e)))
    M$keep$now <- FALSE
    if (i %in% M$wanted) M$keep$res[[as.character(i)]] <- c(r, list(out = o, cond = cond, ret = lapply(M$keep$ret, function(l) lapply(l, `[[`, 1))))
    if (!is.null(r$error)) { M$keep$res$stopped <- i; break }
  }
  saveRDS(M$keep$res, M$out)
})(get(".M", globalenv()))

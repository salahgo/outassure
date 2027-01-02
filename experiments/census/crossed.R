# Same saved state before the expression, package really absent (D174).  Arguments that the expression computes, private state of packages and clocks are not fixed.
# usage: Rscript crossed.R store PACKAGE TOPIC "I1,I2" DIR             runs the example in the complete library and stores the state before each expression I
#        Rscript crossed.R call PACKAGE I "pkg::fn|pkg::fn" DIR OUT.rds   restores the state in a new process, runs expression I, keeps the returned values
a <- commandArgs(TRUE)
if (a[1] == "store") {
  f <- tempfile(fileext = ".R"); db <- tools::Rd_db(a[2], lib.loc = Sys.getenv("FULL")); tools::Rd2ex(db[[paste0(a[3], ".Rd")]], f, commentDonttest = FALSE); ex <- parse(f, keep.source = FALSE); want <- as.integer(strsplit(a[4], ",")[[1]]); dir <- a[5]
  options(warn = 1, device.ask.default = FALSE, width = 80, cli.num_colors = 1L, crayon.enabled = FALSE, browser = "false", timeout = 5)
  base <- search(); suppressWarnings(suppressMessages(library(a[2], character.only = TRUE)))
  dir.create("/tmp/w"); setwd("/tmp/w"); grDevices::pdf(NULL)
  .M <- list(ex = ex, want = want, dir = dir, base = base); rm(list = setdiff(ls(), c())); set.seed(1)
  (function(M) for (i in seq_len(max(M$want))) {
    if (i %in% M$want) saveRDS(list(code = M$ex[[i]], vars = mget(setdiff(ls(globalenv(), all.names = TRUE), c(".M", ".Random.seed")), globalenv()), seed = get(".Random.seed", globalenv()), kind = RNGkind(), attached = rev(sub("package:", "", grep("^package:", setdiff(search(), M$base), value = TRUE)))), file.path(M$dir, paste0("state", i, ".rds")))
    if (i < max(M$want)) suppressWarnings(suppressMessages(utils::capture.output({ w <- withVisible(eval(M$ex[[i]], globalenv())); if (w$visible) if (isS4(w$value)) methods::show(w$value) else print(w$value) })))
  })(get(".M", globalenv()))
} else {
  options(warn = 1, device.ask.default = FALSE, width = 80, cli.num_colors = 1L, crayon.enabled = FALSE, browser = "false", timeout = 5)
  keep <- new.env(); keep$ret <- list(); keep$now <- FALSE; options(keep_absent = keep)
  suppressWarnings(suppressMessages(library(a[2], character.only = TRUE)))
  S <- readRDS(file.path(a[5], paste0("state", a[3], ".rds")))
  for (p in setdiff(S$attached, sub("package:", "", search()))) suppressWarnings(suppressMessages(library(p, character.only = TRUE)))
  for (x in strsplit(a[4], "|", fixed = TRUE)[[1]]) { p <- strsplit(x, "::", fixed = TRUE)[[1]]
    code <- bquote({ k <- getOption("keep_absent"); if (k$now && length(k$ret[[.(x)]]) < 4) k$ret[[.(x)]] <- c(k$ret[[.(x)]], list(list(returnValue()))) })
    for (w in list(asNamespace(p[1]), if (paste0("package:", p[1]) %in% search()) as.environment(paste0("package:", p[1])))) if (!is.null(w) && exists(p[2], envir = w, inherits = FALSE)) try(suppressMessages(trace(p[2], exit = code, print = FALSE, where = w)), silent = TRUE) }
  if (!dir.exists("/tmp/w")) dir.create("/tmp/w"); setwd("/tmp/w"); grDevices::pdf(NULL)
  out <- a[6]; .M <- list(S = S, keep = keep, out = out); rm(list = ls())
  list2env(.M$S$vars, globalenv()); suppressWarnings(do.call(RNGkind, as.list(.M$S$kind))); assign(".Random.seed", .M$S$seed, globalenv())
  (function(M) { cond <- character(); M$keep$now <- TRUE
    r <- tryCatch(withCallingHandlers({ utils::capture.output({ w <- withVisible(eval(M$S$code, globalenv())); if (w$visible) if (isS4(w$value)) methods::show(w$value) else print(w$value) }); NULL },
      warning = function(w) { cond <<- c(cond, conditionMessage(w)); invokeRestart("muffleWarning") }, message = function(w) { cond <<- c(cond, conditionMessage(w)); invokeRestart("muffleMessage") }), error = function(e) conditionMessage(e))
    M$keep$now <- FALSE
    saveRDS(list(error = r, cond = cond, ret = lapply(M$keep$ret, function(l) lapply(l, `[[`, 1))), M$out) })(get(".M", globalenv()))
}

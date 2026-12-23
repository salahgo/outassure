# Run an R script expression by expression and describe each step for the taint analysis in islands.py.
# usage: Rscript --vanilla runner.R SCRIPT OUTDIR       (base R only; OUTDIR/steps.txt has one block per step)
.tk <- new.env(parent = baseenv())
local({
  a <- commandArgs(TRUE)
  dir <- a[2]
  ex <- parse(a[1], keep.source = FALSE)
  con <- file(file.path(dir, "steps.txt"), "wb")
  g <- globalenv()
  put <- function(k, v) if (length(v)) writeLines(paste0(k, "\t", gsub("[\n\t]", " ", v)), con)
  reflective <- c("get", "get0", "mget", "eval", "evalq", "parse", "ls", "exists", "source", "sys.source", "globalenv", ".GlobalEnv", "as.environment", "attach",
                  "sys.function", "parent.frame", "assign", "load", "rm", "options", "Sys.setenv", "Sys.setlocale", "setwd", "sink", "makeActiveBinding", "delayedAssign",
                  "local", "with", "within", "environment", "environment<-", "<<-", "on.exit", "trace", "setMethod", "setClass", "setGeneric", "setRefClass", "registerS3method")
  # "local", "with", "within", "<<-" are read precisely enough by name; they are listed for exposed steps only
  hard <- setdiff(reflective, c("local", "with", "within", "<<-", "on.exit", "eval", "evalq", "options", "environment"))
  root <- function(e) { while (is.call(e) && length(e) > 1) e <- e[[2]]; if (is.symbol(e) || is.character(e)) as.character(e)[1] else NULL }
  assigned <- function(e) {                       # every variable that any branch of the expression assigns by name
    out <- character()
    walk <- function(e) {
      if (is.call(e)) {
        f <- if (is.symbol(e[[1]])) as.character(e[[1]]) else ""
        if (f %in% c("<-", "=", "<<-") && length(e) > 1) out <<- c(out, root(e[[2]]))
        if (f == "for") out <<- c(out, as.character(e[[2]]))
        if (f == "data") for (x in as.list(e)[-1]) if (is.symbol(x) || is.character(x)) out <<- c(out, as.character(x))
        for (x in as.list(e)) if (!missing(x)) walk(x)
      } else if (is.pairlist(e)) for (x in as.list(e)) if (!missing(x)) walk(x)
    }
    walk(e); unique(out)
  }
  names_in <- function(e) {                       # names an expression mentions, through the global functions it mentions
    seen <- character(); todo <- all.names(e, unique = TRUE)
    while (length(todo)) {
      seen <- c(seen, todo); nx <- character()
      for (n in todo) if (exists(n, envir = g, inherits = FALSE)) {
        v <- get(n, envir = g)
        if (is.function(v) && !is.primitive(v)) nx <- c(nx, all.names(body(v)), unlist(lapply(as.list(formals(v)), all.names)))
      }
      todo <- setdiff(unique(nx), seen)
    }
    seen
  }
  strings <- function(e) { out <- character(); w <- function(e) if (is.character(e)) out <<- c(out, e) else if (is.call(e) || is.pairlist(e)) for (x in as.list(e)) if (!missing(x)) w(x); w(e); out }
  byref <- function(v, d = 0) is.environment(v) || typeof(v) %in% c("externalptr", "S4") || inherits(v, "data.table") ||
    (is.list(v) && d < 3 && any(vapply(unclass(v), byref, NA, d = d + 1))) || (is.function(v) && !identical(environment(v), g) && !isNamespace(environment(v)) && !is.primitive(v))
  seed <- function() if (exists(".Random.seed", envir = g, inherits = FALSE)) paste(get(".Random.seed", envir = g), collapse = " ") else ""
  classes <- function(v, d = 0) unique(c(class(v), if (is.list(v) && d < 2) unlist(lapply(unclass(v), classes, d = d + 1))))
  for (i in seq_along(ex)) {
    e <- ex[[i]]
    nm <- tryCatch(names_in(e), error = function(z) "get"); nm <- unique(c(nm, strings(e)))
    have <- ls(g, all.names = TRUE); used <- intersect(nm, have)
    cl <- unique(unlist(lapply(used, function(n) classes(get(n, envir = g)))))
    ref <- used[vapply(used, function(n) byref(get(n, envir = g)), NA)]
    s0 <- seed(); err <- ""
    file.exists(sprintf("/tk/mark/%d", i))        # orders this step against refused reads in the system-call trace
    out <- character(); tc <- textConnection("out", "w", local = TRUE); sink(tc)
    v <- tryCatch(withVisible(eval(e, g)), error = function(z) { err <<- conditionMessage(z); NULL })
    vc <- if (!is.null(v) && v$visible) classes(v$value) else NULL
    if (!is.null(v) && v$visible) tryCatch(if (isS4(v$value)) methods::show(v$value) else print(v$value), error = function(z) err <<- conditionMessage(z))
    while (sink.number() > 0) sink()
    close(tc)
    file.exists("/tk/mark/0")
    now <- ls(g, all.names = TRUE)
    put("step", i); put("names", nm); put("assigned", unique(c(assigned(e), setdiff(now, have), setdiff(have, now)))); put("byref", ref); put("classes", unique(c(cl, vc)))
    f <- if (is.call(e) && is.symbol(e[[1]])) as.character(e[[1]]) else ""
    if (f %in% c("<-", "=") && is.symbol(e[[2]]) && err == "") put("clean", as.character(e[[2]]))
    if (f == "set.seed" && err == "") put("clean", ".Random.seed")
    if (!identical(s0, seed())) put("rng", "1")
    if (length(intersect(nm, hard))) put("reflective", "1")
    if (length(intersect(nm, reflective))) put("wide", intersect(nm, reflective))
    put("error", if (nzchar(err)) err else NULL)
    if (length(out)) writeLines(paste0("out\t", out), con)
    writeLines("end", con); flush(con)
  }
  close(con)
})

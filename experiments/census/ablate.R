# Counterfactual execution of the examples of one package without one optional package at a time (D165).
# usage: Rscript ablate.R PACKAGE OUTFILE MAXTOPICS [SELF-TEST SCRIPT]       environment: LIBROOT (library), META (hard.rds: package -> required packages), HERE (this directory)
#
# For every top-level expression of an example that asks for an optional package O while it runs, the process is forked: F and C run it unchanged, H runs it without O.  All start from the same state
# (variables, random numbers, loaded packages).  A difference between F and H counts if F and C agree at the same place.  The answer to every question of R about O is the one of an installation without it:
# O and the packages that require it leave the registry of namespaces, the methods that they registered are removed, and find.package() does not find them.
.E <- new.env(parent = baseenv()); .E$args <- commandArgs(TRUE)
local({
  P <- args[1]; OUT <- args[2]; MAXT <- as.integer(args[3])
  LIB <- Sys.getenv("LIBROOT", "/tk/all"); HERE <- Sys.getenv("HERE", "/tk/census")
  LIMIT <- 60; NRET <- 4L; NCALL <- 5L; NCTL <- as.integer(Sys.getenv("CONTROLS", "1"))  # seconds per run; returned values compared per function and expression; expressions tested per function, guard and optional package
  .libPaths(LIB)
  HARD <- readRDS(Sys.getenv("META", "/tk/meta/hard.rds"))
  BASE <- rownames(utils::installed.packages(lib.loc = .Library, priority = c("base", "recommended")))
  CORE <- c("base", "utils", "methods", "tools", "stats", "graphics", "grDevices", "compiler", "parallel", "grid", "splines", "stats4", "tcltk")                    # not the package that asks
  HELPERS <- c("rlang", "vctrs", "lifecycle", "xfun", "insight", "pkgload", "withr", "cli", "glue", "R6", "scales", "memoise", "S7", "purrr")  # ask on behalf of others
  requireNamespace("parallel", quietly = TRUE)
  cmp <- new.env(parent = baseenv()); sys.source(file.path(HERE, "compare.R"), cmp)
  INJECT <- Sys.getenv("INJECT"); if (nzchar(INJECT)) { inj <- new.env(parent = baseenv()); sys.source(file.path(HERE, "inject.R"), inj) }  # validation with planted faults
  closure <- function(p) { out <- character(); todo <- p; while (length(todo)) { q <- todo[1]; todo <- todo[-1]; if (!q %in% out) { out <- c(out, q); todo <- c(todo, HARD[[q]]) } }; out }
  REQ <- c(closure(P), BASE)
  memo <- new.env()
  needs <- function(q, o) { if (is.null(memo[[q]])) memo[[q]] <- closure(q); o %in% memo[[q]] }
  present <- function(p) file.exists(file.path(LIB, p, "DESCRIPTION"))
  json <- function(x) {
    q <- function(s) { s <- gsub("[\001-\010\013\014\016-\037]", " ", enc2utf8(iconv(s, "", "UTF-8", sub = "?")), perl = TRUE); for (z in list(c("\\", "\\\\"), c("\"", "\\\""), c("\n", "\\n"), c("\r", "\\r"), c("\t", "\\t"))) s <- gsub(z[1], z[2], s, fixed = TRUE); paste0("\"", s, "\"") }
    if (is.null(x)) "null" else if (is.list(x)) { if (is.null(names(x))) paste0("[", paste(vapply(x, json, ""), collapse = ","), "]") else paste0("{", paste(q(names(x)), vapply(x, json, ""), sep = ":", collapse = ","), "}") }
    else if (length(x) != 1) paste0("[", paste(vapply(as.list(x), json, ""), collapse = ","), "]")
    else if (is.na(x)) "null" else if (is.logical(x)) tolower(as.character(x)) else if (is.numeric(x)) if (is.finite(x)) format(x, digits = 6) else "1e999" else q(as.character(x))
  }
  emit <- function(x) cat(json(x), "\n", file = OUT, append = TRUE, sep = "")

  # ---- questions about packages ---------------------------------------------------------------------------------------------
  A <- new.env(); A$on <- FALSE; A$log <- list(); A$gone <- NULL; A$cache <- list(); A$returns <- list(); A$wrap <- character(); A$phase <- "load"; A$note <- function(k) A$planted <- c(A$planted, k)
  nsname <- function(f) { e <- environment(f); if (is.null(e)) return("base"); e <- topenv(e); if (isNamespace(e)) unname(getNamespaceName(e)) else "" }
  binding <- function(f, ns, call) {  # the name under which a namespace holds this function
    h <- call[[1]]; n <- if (is.name(h)) as.character(h) else if (is.call(h) && length(h) == 3) as.character(h[[3]]) else ""
    e <- asNamespace(ns); same <- function(k) { g <- get0(k, envir = e, inherits = FALSE); is.function(g) && identical(g, f) }
    if (nzchar(n) && same(n)) return(n)
    k <- ls(e, all.names = TRUE); k <- if (nzchar(n)) k[startsWith(k, paste0(n, "."))] else character()
    for (x in k) if (same(x)) return(x)
    NA_character_
  }
  A$ask <- function(p, how) {
    if (!A$on) return(invisible())
    A$on <- FALSE; on.exit(A$on <- TRUE)
    p <- tryCatch(as.character(p), error = function(e) character()); p <- unique(p[!is.na(p) & nzchar(p)])
    p <- p[!p %in% REQ]
    if (!length(p) || length(p) > 5) return(invisible())
    p <- p[vapply(p, present, NA)]
    if (!length(p)) return(invisible())
    n <- sys.nframe()
    for (k in seq_len(n)) if (identical(attr(sys.function(k), "ablate"), "loadNamespace")) {  # what a package asks while it is loaded belongs to the package that asked for it
      x <- tryCatch(get("package", envir = sys.frame(k), inherits = FALSE), error = function(e) NULL); x <- if (is.list(x)) x[[1]] else x
      if (is.character(x) && length(x)) p <- p[p == x[1]]
    }
    if (!length(p)) return(invisible())
    fr <- vapply(seq_len(n), function(k) nsname(sys.function(k)), "")
    out <- which(!fr %in% c(CORE, "")); inn <- out[!fr[out] %in% HELPERS]
    entry <- asker <- guard <- NA_character_  # no such function on the stack: the example asks itself, directly or through a helper
    if (length(inn)) {
      j <- inn[1]; g <- inn[length(inn)]
      b <- binding(sys.function(j), fr[j], sys.call(j)); entry <- paste0(fr[j], "::", if (is.na(b)) "?" else b)
      b <- binding(sys.function(g), fr[g], sys.call(g)); asker <- fr[g]; guard <- if (is.na(b)) paste(deparse(sys.call(g)[[1]])[1]) else b
    }
    for (q in p) { k <- paste(q, entry, asker, guard); if (is.null(A$log[[k]]) && length(A$log) < 200) A$log[[k]] <- list(o = q, entry = entry, asker = asker, guard = substr(guard, 1, 60), how = how) }
  }
  put_in <- function(e) do.call(substitute, list(e, list(.ablate = A)))  # the environment itself stands in the code, since nothing can be added to base
  hook <- function(name, pre, ns = "base") {
    e <- asNamespace(ns); f <- get(name, e); body(f) <- call("{", put_in(pre), body(f)); attr(f, "ablate") <- name; unlockBinding(name, e); assign(name, f, e)
    a <- paste0("package:", ns); if (ns != "base" && a %in% search()) { a <- as.environment(a); unlockBinding(name, a); assign(name, f, a) }
  }
  for (n in c("requireNamespace", "find.package", "system.file")) hook(n, bquote(.ablate$ask(package, .(n))))
  hook("isNamespaceLoaded", quote(.ablate$ask(name, "isNamespaceLoaded")))
  hook("require", quote(.ablate$ask(if (character.only) package else as.character(substitute(package)), "require")))
  hook("library", quote(if (!missing(package)) .ablate$ask(if (character.only) package else as.character(substitute(package)), "library")))
  hook("loadNamespace", quote({  # a namespace that the recorder has put aside comes back without being loaded again
    if (!is.list(package) && is.character(package) && length(package) == 1L) { .ablate$ask(package, "loadNamespace")
      if (!is.null(.ablate$cache[[package]]) && is.null(.Internal(getRegisteredNamespace(package)))) { .Internal(registerNamespace(package, .ablate$cache[[package]])); return(.ablate$cache[[package]]) } } }))
  hook("find.package", quote(if (!is.null(.ablate$gone) && length(package)) {
    .h <- vapply(package, .ablate$gone, NA); if (length(package) == 1L) { if (.h) lib.loc <- "/nonexistent" } else package <- package[!.h] }))
  hook("packageDescription", quote({ .ablate$ask(pkg, "packageDescription"); if (!is.null(.ablate$gone) && is.character(pkg) && length(pkg) == 1L && .ablate$gone(pkg)) lib.loc <- "/nonexistent" }), "utils")  # it looks for the directory itself, not through find.package (D165 A7)
  hook("packageVersion", quote(.ablate$ask(pkg, "packageVersion")), "utils")
  ip <- get("installed.packages", asNamespace("utils"))
  f <- function(...) { r <- ip(...); if (!is.null(A$gone)) r <- r[!vapply(rownames(r), A$gone, NA), , drop = FALSE]; r }
  unlockBinding("installed.packages", asNamespace("utils")); assign("installed.packages", f, asNamespace("utils"))
  if ("package:utils" %in% search()) { unlockBinding("installed.packages", as.environment("package:utils")); assign("installed.packages", f, as.environment("package:utils")) }

  aside <- function(keep) for (q in setdiff(loadedNamespaces(), keep)) if (!q %in% REQ) { A$cache[[q]] <- asNamespace(q); .Internal(unregisterNamespace(q)) }
  environment(aside) <- list2env(list(A = A, REQ = REQ), parent = baseenv())
  hide <- function(o) {
    gone <- function(q) identical(q, o) || (q != P && !q %in% BASE && needs(q, o))
    L <- loadedNamespaces(); S <- L[vapply(L, gone, NA)]
    nse <- lapply(S, asNamespace)
    for (q in L) {
      t <- get0(".__S3MethodsTable__.", envir = asNamespace(q), inherits = FALSE); if (is.null(t)) next
      for (m in ls(t, all.names = TRUE)) { e <- tryCatch(environment(get(m, envir = t, inherits = FALSE)), error = function(e) NULL); if (!is.null(e)) { e <- topenv(e); for (z in nse) if (identical(e, z)) { rm(list = m, envir = t); break } } }
    }
    for (q in S) unreg(q)
    A$cache <- list(); A$gone <- gone
  }
  unreg <- function(q) .Internal(unregisterNamespace(q)); environment(unreg) <- baseenv()

  # ---- values that functions return -----------------------------------------------------------------------------------------
  NOVAL <- structure(list(), class = "ablate_no_value")
  A$ret <- function(name, v) { if (!inherits(v, "ablate_no_value") && length(A$returns[[name]]) < NRET) A$returns[[name]] <- c(A$returns[[name]], list(list(v))) ; invisible() }
  A$noval <- NOVAL
  capture <- function(entry) {  # the function reports its value when it returns
    x <- strsplit(entry, "::", fixed = TRUE)[[1]]; ns <- asNamespace(x[1]); f <- get0(x[2], envir = ns, inherits = FALSE)
    if (!is.function(f) || is.primitive(f) || is.null(body(f))) return(FALSE)
    cap <- put_in(bquote(.ablate$ret(.(entry), returnValue(.ablate$noval))))
    walk <- function(e) {  # an on.exit() without add would remove ours
      if (!is.call(e) || identical(e[[1]], as.name("function"))) return(e)
      if (identical(e[[1]], as.name("on.exit"))) { if (length(e) < 2 || (length(e) >= 3 && !identical(names(e)[3], "after"))) return(e); e[[2]] <- call("{", e[[2]], cap); return(e) }
      for (i in seq_along(e)) if (is.call(e[[i]])) e[[i]] <- walk(e[[i]])
      e
    }
    g <- f; body(g) <- call("{", call("on.exit", cap, add = TRUE), walk(body(f)))
    put <- function(e) { r <- FALSE; h <- get0(x[2], envir = e, inherits = FALSE); if (is.function(h) && identical(h, f)) { k <- bindingIsLocked(x[2], e); if (k) unlockBinding(x[2], e); assign(x[2], g, e); if (k) lockBinding(x[2], e); r <- TRUE }; r }
    a <- paste0("package:", x[1]); if (a %in% search()) put(as.environment(a))
    for (q in loadedNamespaces()) { t <- get0(".__S3MethodsTable__.", envir = asNamespace(q), inherits = FALSE); if (!is.null(t)) put(t) }
    put(ns)
  }

  # ---- one expression --------------------------------------------------------------------------------------------------------
  run <- function(expr, print = TRUE) {
    o <- tempfile(); m <- tempfile(); co <- file(o, "w"); cm <- file(m, "w"); sink(co); sink(cm, type = "message")
    conds <- character(); before <- as.list(globalenv(), all.names = FALSE); A$returns <- list(); A$planted <- NULL
    say <- function(k, c) conds <<- c(conds, paste0(k, ": ", conditionMessage(c)))
    v <- tryCatch(withCallingHandlers({
      r <- withVisible(eval(expr, globalenv()))
      if (print && r$visible) if (isS4(r$value)) methods::show(r$value) else print(r$value)
      list(value = r$value)
    }, warning = function(w) { say("warning", w); invokeRestart("muffleWarning") }, message = function(w) { say("message", w); invokeRestart("muffleMessage") }),
    error = function(e) list(error = conditionMessage(e), class = class(e)))
    while (sink.number() > 0) sink(); sink(type = "message"); close(co); close(cm)
    after <- as.list(globalenv(), all.names = FALSE)
    ch <- names(after)[vapply(names(after), function(n) is.null(before[[n]]) || !identical(before[[n]], after[[n]]), NA)]
    rd <- function(f) { x <- readLines(f, warn = FALSE); unlink(f); utils::head(x, 5000) }
    c(v, list(vars = after[ch], returns = A$returns, out = rd(o), err = rd(m), conds = conds, planted = A$planted, seed = get0(".Random.seed", globalenv())))
  }
  child <- function(f, limit) {  # f() in a fork; NULL if it takes too long, breaks down or gives more than 200 MB
    p <- parallel::mcparallel(f(), mc.set.seed = FALSE)
    r <- suppressWarnings(parallel::mccollect(p, wait = FALSE, timeout = limit))
    if (is.null(r)) { tools::pskill(-p$pid, tools::SIGKILL); tools::pskill(p$pid, tools::SIGKILL); suppressWarnings(parallel::mccollect(p, wait = FALSE, timeout = 1)); return(structure(list("time limit"), class = "ablate_lost")) }
    r <- r[[1]]; suppressWarnings(parallel::mccollect(p, wait = FALSE, timeout = 1))
    if (is.null(r) || inherits(r, "try-error")) structure(list(if (is.null(r)) "broken" else substr(as.character(r), 1, 200)), class = "ablate_lost") else r
  }
  lost <- function(x) inherits(x, "ablate_lost")
  levels_of <- function(a, b, ctl = NULL) {  # the levels at which two runs of an expression are compared; ctl is a second unchanged run
    if (!is.null(a$error) || !is.null(b$error)) return(list(error = if (identical(a$error, b$error)) cmp$.res() else cmp$.res(if (is.null(a$error)) "missing" else "extra", "", paste(b$error, collapse = " "))))
    safe <- function(e) tryCatch(e, error = function(c) cmp$.res("opaque", "", paste("comparison failed:", conditionMessage(c))))
    none <- cmp$.NOCTL; un <- function(x) lapply(x, `[[`, 1); srt <- function(v) if (length(v)) v[sort(names(v))] else list()
    r <- list(); for (n in union(names(a$returns), names(b$returns))) r[[n]] <- safe(cmp$compare(un(a$returns[[n]]), un(b$returns[[n]]), if (is.null(ctl)) none else un(ctl$returns[[n]])))
    list(returned = r, value = safe(cmp$compare(a$value, b$value, if (is.null(ctl)) none else ctl$value)), variables = safe(cmp$compare(srt(a$vars), srt(b$vars), if (is.null(ctl)) none else srt(ctl$vars))),
         output = safe(if (is.null(ctl)) cmp$compare_text(a$out, b$out) else cmp$compare_text(a$out, b$out, ctl$out)))
  }
  about <- function(l, o) {  # what the purpose of a value is judged by: its class, whether it is one logical value, whether it holds the name of the optional package
    if (!length(l)) return(NULL); v <- l[[1]][[1]]
    w <- tryCatch(utils::head(as.character(unlist(rapply(if (is.list(v)) unclass(v) else list(v), function(x) as.character(x), classes = c("character", "factor"), how = "unlist"), use.names = FALSE)), 5000), error = function(e) character())
    list(class = class(v)[1], flag = is.logical(v) && length(v) == 1, holds_name = o %in% w || o %in% tryCatch(c(names(v), rownames(v)), error = function(e) character()))
  }
  flat <- function(x) c(x$returned, x[setdiff(names(x), "returned")])
  study <- function(expr, i, topic, L) {
    os <- unique(vapply(L, `[[`, "", "o"))
    ent <- unique(vapply(L, `[[`, "", "entry")); ent <- ent[!is.na(ent) & !endsWith(ent, "::?")]
    go <- function(o = NULL) child(function() { setwd(tempfile2()); for (e in ent) try(capture(e), silent = TRUE); if (!is.null(o)) hide(o); run(expr) }, LIMIT)
    f <- go(); c0 <- go(); more <- lapply(seq_len(NCTL - 1L), function(k) go()); more <- Filter(Negate(lost), more)
    if (lost(f) || lost(c0)) return(emit(list(kind = "lost", package = P, topic = topic, i = i, why = unlist(c(f[lost(f)], c0[lost(c0)]))[1])))
    base <- flat(levels_of(f, c0))
    for (o in os) {
      h <- go(o)
      q <- Filter(function(l) l$o == o, L)
      row <- list(kind = "ablation", package = P, topic = topic, i = i, optional = o, asked = unname(q), code = substr(paste(deparse(expr), collapse = " "), 1, 300), factual_error = f$error, controls = length(more) + 1L)
      if (lost(h)) { emit(c(row, list(lost = unlist(h)[1]))); next }
      lv <- flat(levels_of(f, h, c0))
      for (c1 in more) { l1 <- flat(levels_of(f, h, c1)); for (n in names(lv)) if (!is.null(l1[[n]]) && match(l1[[n]]$class, cmp$CLASSES) < match(lv[[n]]$class, cmp$CLASSES)) lv[[n]] <- l1[[n]] }  # it must persist against every control
      for (n in names(lv)) { z <- base[[n]]; lv[[n]]$control <- if (is.null(z)) "same" else z$class; if (!is.null(f$returns[[n]])) lv[[n]]$about <- about(f$returns[[n]], o) }
      lv$value$about <- about(list(list(f$value)), o)
      new <- function(a, b) as.list(substr(utils::head(b[!b %in% a], 6), 1, 400))
      emit(c(row, list(levels = lv, hidden_error = h$error, hidden_error_class = h$class[1], new_conditions = new(f$conds, h$conds), lost_conditions = new(h$conds, f$conds), new_stderr = new(f$err, h$err), new_output = new(f$out, h$out),
                       lost_output = new(h$out, f$out), seed_differs = !identical(f$seed, h$seed), planted = h$planted)))
    }
  }
  tempfile2 <- function() { d <- tempfile("wd"); dir.create(d); d }

  # ---- one example -----------------------------------------------------------------------------------------------------------
  example_of <- function(rd) { t <- tempfile(fileext = ".R"); ok <- tryCatch({ tools::Rd2ex(rd, t, commentDonttest = FALSE); file.exists(t) }, error = function(e) FALSE); if (ok) tryCatch(as.list(parse(t, keep.source = FALSE)), error = function(e) list()) else list() }
  fresh <- function() { setwd(tempfile2()); set.seed(1); grDevices::pdf(NULL) }
  record <- function(ex, topic) {  # which expressions ask for which optional package
    fresh(); if (nzchar(INJECT)) inj$plant(P, ex, topic, INJECT, A$note); keep <- loadedNamespaces(); res <- list(); A$phase <- "example"
    for (i in seq_along(ex)) {
      aside(keep); A$log <- list(); A$on <- TRUE; r <- run(ex[[i]]); A$on <- FALSE
      res[[i]] <- unname(A$log)
      if (!is.null(r$error)) return(list(log = res, error = r$error, at = i))
    }
    list(log = res)
  }
  done <- list()
  main <- function(topic, ex) {
    t0 <- proc.time()[[3]]
    r <- child(function() record(ex, topic), LIMIT)
    if (lost(r)) return(emit(list(kind = "example", package = P, topic = topic, expressions = length(ex), status = unlist(r)[1])))
    script <- unlist(lapply(r$log, function(l) unique(vapply(Filter(function(x) is.na(x$entry), l), `[[`, "", "o"))))  # asked for by the example itself
    mine <- function(x) !is.na(x$entry) && !any(vapply(script, function(q) needs(q, x$o), NA)) && !needs(sub("::.*", "", x$entry), x$o) && !needs(x$asker, x$o)  # a package that the example itself requires cannot be absent
    log <- lapply(r$log, function(l) Filter(mine, l))
    log <- lapply(log, function(l) Filter(function(x) { k <- paste(x$o, x$entry, x$guard); done[[k]] <<- c(done[[k]], 1L); length(done[[k]]) <= NCALL }, l))
    flagged <- which(lengths(log) > 0)
    emit(list(kind = "example", package = P, topic = topic, expressions = length(ex), status = if (is.null(r$error)) "ok" else "error", error = r$error, at = r$at, script_asks = unique(as.character(script)), flagged = length(flagged), s = round(proc.time()[[3]] - t0, 1)))
    if (!length(flagged)) return()
    z <- child(function() { fresh(); if (nzchar(INJECT)) inj$plant(P, ex, topic, INJECT, A$note, emit); for (i in seq_len(max(flagged))) { if (i %in% flagged) study(ex[[i]], i, topic, log[[i]]); e <- run(ex[[i]]); if (!is.null(e$error)) break }; TRUE }, LIMIT * 8)
    if (lost(z)) emit(list(kind = "lost", package = P, topic = topic, why = unlist(z)[1]))
  }

  options(warn = 1, device.ask.default = FALSE, width = 80, cli.num_colors = 1L, crayon.enabled = FALSE, browser = "false", timeout = 5)
  A$on <- TRUE
  ok <- tryCatch({ suppressWarnings(suppressMessages(library(P, character.only = TRUE))); TRUE }, error = function(e) conditionMessage(e))
  A$on <- FALSE
  load <- unname(A$log); A$log <- list()
  if (!isTRUE(ok)) { emit(list(kind = "package", package = P, status = "not loadable", error = ok)); quit(status = 0) }
  if (length(args) > 3) { ex <- as.list(parse(args[4], keep.source = FALSE)); emit(list(kind = "package", package = P, status = "ok", at_load = load)); main(basename(args[4]), ex) } else {
    db <- tools::Rd_db(P, lib.loc = LIB); topics <- sort(names(db)); ex <- lapply(db[topics], example_of); k <- lengths(ex) > 0
    pick <- readLines(Sys.getenv("TOPICS", "/dev/null")); topics <- topics[k]; ex <- ex[k]
    if (length(pick)) { j <- match(pick, sub("[.]Rd$", "", topics)); j <- j[!is.na(j)]; topics <- topics[j]; ex <- ex[j] }
    n <- length(topics); topics <- utils::head(topics, MAXT); emit(list(kind = "package", package = P, status = "ok", topics = n, at_load = load))
    for (j in seq_along(topics)) main(sub("[.]Rd$", "", topics[j]), ex[[j]])
  }
  emit(list(kind = "end", package = P))
}, envir = .E)

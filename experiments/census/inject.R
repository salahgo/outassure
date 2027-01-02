# Planted faults of known kind (D165): an exported function that the example calls asks for a package that is installed but not used, and changes its value in a known way if the package is absent.
# plant(P, ex, topic, seed): replaces one function for this example.  The kind, the place and the announcement follow from a hash of package, topic and seed, so that both passes plant the same fault.
OPT <- "praise"  # small package without dependencies; nothing in the examples asks for it
KINDS <- c("same", "class", "attribute", "style", "tiny", "number", "logical", "word", "component", "null", "na", "shorter", "extra")
TRUTH <- c(same = "same", class = "cosmetic", attribute = "cosmetic", style = "cosmetic", tiny = "negligible", number = "value", logical = "value", word = "value", component = "missing", null = "missing", na = "missing", shorter = "missing", extra = "extra")
SAYS <- c("silent", "names", "vague")

hash <- function(...) { x <- utf8ToInt(paste(..., sep = "|")); h <- 5381; for (k in x) h <- (h * 33 + k) %% 2147483647; h }
leaves <- function(v, ok, path = list(), depth = 0) {  # places inside lists where ok() holds
  if (depth > 4 || is.null(v)) return(list())
  if (is.list(v) && !is.environment(v)) { u <- unclass(v); r <- list(); for (i in seq_len(min(length(u), 40))) r <- c(r, leaves(u[[i]], ok, c(path, i), depth + 1)); return(r) }
  if (is.atomic(v) && !isS4(v) && ok(v)) list(path) else list()
}
edit <- function(v, path, f) {  # change one place, keep all attributes
  if (!length(path)) return(f(v))
  a <- attributes(v); u <- unclass(v); attributes(u) <- NULL; u[[path[[1]]]] <- edit(u[[path[[1]]]], path[-1], f); attributes(u) <- a; u
}
put <- function(x, i, y) { a <- attributes(x); x <- unclass(x); attributes(x) <- NULL; x[[i]] <- y; attributes(x) <- a; x }
mutate <- function(v, kind, h) {  # list(value, done)
  no <- list(value = v, done = FALSE); pick <- function(l) l[[h %% length(l) + 1]]
  at <- function(ok, f) { l <- leaves(v, ok); if (!length(l)) no else { w <- edit(v, pick(l), f); if (identical(w, v)) no else list(value = w, done = TRUE) } }
  big <- function(x) which(is.finite(x) & abs(x) > 1e-3 & abs(x) < 1e8)
  dbl <- function(x) is.double(x) && !is.object(x) && length(big(x)) > 0
  switch(kind,
    same = list(value = v, done = TRUE),
    class = if (is.null(attr(v, "class")) || isS4(v) || is.environment(v) || is.function(v) || is.factor(v)) no else { w <- v; class(w) <- c("planted", class(v)); list(value = w, done = TRUE) },
    attribute = if (is.null(v) || is.environment(v) || is.function(v) || is.symbol(v)) no else { w <- v; attr(w, "note") <- "planted"; list(value = w, done = TRUE) },
    style = at(function(x) is.character(x) && !is.object(x) && any(grepl("[a-z]", x)), function(x) { i <- grep("[a-z]", x)[1]; put(x, i, paste0("* ", toupper(x[[i]]), " !")) }),
    tiny = at(dbl, function(x) { i <- big(x)[1]; put(x, i, x[[i]] * (1 + 1e-9)) }),
    number = at(dbl, function(x) { i <- big(x)[1]; put(x, i, x[[i]] * 1.01) }),
    logical = at(function(x) is.logical(x) && !is.object(x) && any(!is.na(x)), function(x) { i <- which(!is.na(x))[1]; put(x, i, !x[[i]]) }),
    word = at(function(x) is.character(x) && !is.object(x) && any(grepl("[A-Za-z]", x)), function(x) { i <- grep("[A-Za-z]", x)[1]; put(x, i, "planted word") }),
    component = if (!is.list(v) || is.null(names(v)) || length(v) < 2 || anyDuplicated(names(v)) || any(!nzchar(names(v))) || inherits(v, "POSIXlt")) no else { a <- attributes(v); u <- unclass(v); attributes(u) <- NULL; k <- h %% length(u) + 1; if (is.null(u[[k]])) no else { u <- u[-k]; a$names <- a$names[-k]; attributes(u) <- a; list(value = u, done = TRUE) } },
    null = if (is.null(v)) no else list(value = NULL, done = TRUE),
    na = at(dbl, function(x) { i <- big(x)[1]; put(x, i, NA_real_) }),
    shorter = if (is.atomic(v) && !is.null(v) && is.null(dim(v)) && !is.object(v) && length(v) > 1) list(value = v[-length(v)], done = TRUE) else no,
    extra = if (!is.list(v) || is.null(names(v)) || is.data.frame(v) || !length(v) || any(!nzchar(names(v))) || inherits(v, "POSIXlt")) no else { a <- attributes(v); u <- unclass(v); attributes(u) <- NULL; u <- c(u, list(1)); a$names <- c(a$names, "planted"); attributes(u) <- a; list(value = u, done = TRUE) })
}
plant <- function(P, ex, topic, seed, note, emit = NULL) {
  ns <- asNamespace(P); called <- unique(unlist(lapply(ex, function(e) all.names(e)))); f <- intersect(called, getNamespaceExports(P))
  f <- f[vapply(f, function(n) { g <- get0(n, envir = ns, inherits = FALSE); is.function(g) && !is.primitive(g) && !isS4(g) && !any(c("UseMethod", "standardGeneric", "match.call", "sys.call", "parent.frame", "missing", "substitute", "enquo", "sys.function") %in% all.names(body(g))) }, NA)]
  if (!length(f)) return(invisible())
  h <- hash(P, topic, seed); n <- sort(f)[h %% length(f) + 1]; h <- h %/% 7
  g <- get(n, ns); order <- KINDS[(seq_along(KINDS) + h) %% length(KINDS) + 1]; say <- SAYS[h %/% 13 %% 3 + 1]
  w <- function(...) {
    mc <- sys.call(); mc[[1]] <- ORIG; r <- withVisible(eval(mc, parent.frame()))
    if (!requireNamespace(OPT, quietly = TRUE)) {
      for (k in ORDER) { m <- MUTATE(r$value, k, H); if (m$done) break }; NOTE(k)
      switch(SAY, names = message("package '", OPT, "' is not available, a simpler result is returned"), vague = warning("a simpler result is returned"))
      r$value <- m$value
    }
    if (r$visible) r$value else invisible(r$value)
  }
  body(w) <- do.call(substitute, list(body(w), list(ORIG = g, OPT = OPT, ORDER = order, MUTATE = mutate, H = h, SAY = say, NOTE = note)))
  environment(w) <- ns
  for (e in list(ns, if (paste0("package:", P) %in% search()) as.environment(paste0("package:", P)))) if (!is.null(e) && exists(n, envir = e, inherits = FALSE)) { unlockBinding(n, e); assign(n, w, e) }
  if (!is.null(emit)) emit(list(kind = "planted", package = P, topic = topic, fn = n, order = order, says = say))
}

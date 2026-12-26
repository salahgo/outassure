# Packages that R files name, and the files that they source.  usage: Rscript scan.R ROOT LIST      (LIST: one path per line, relative to ROOT)
a <- commandArgs(TRUE)
LOAD <- c("library", "require", "requireNamespace", "loadNamespace", "attachNamespace")
strs <- function(x) if (is.character(x)) x else if (is.call(x) || is.pairlist(x)) unlist(lapply(as.list(x), function(y) if (missing(y)) NULL else strs(y))) else NULL
for (f in readLines(a[2])) {
  put <- function(k, v) for (s in unique(v)) cat(k, f, s, sep = "\t", "\n")
  ex <- tryCatch(suppressWarnings(parse(file.path(a[1], f), keep.source = FALSE)), error = function(e) NULL)
  if (is.null(ex)) { cat("UNPARSED", f, "", sep = "\t", "\n"); next }
  cat("PARSED", f, length(ex), sep = "\t", "\n")
  vars <- list()                                            # variables that hold only strings, e.g. pkgs <- c("a", "b")
  only <- function(x) is.character(x) || (is.call(x) && is.symbol(x[[1]]) && as.character(x[[1]]) %in% c("c", "list", "unique", "sort") && all(vapply(as.list(x)[-1], only, NA)))
  first <- function(x) { for (i in seq_along(x)[-1]) if (is.null(names(x)) || names(x)[i] %in% c("", "package")) return(x[[i]]); NULL }
  walk <- function(x, top) {
    if (is.call(x)) {
      g <- if (is.symbol(x[[1]])) as.character(x[[1]]) else if (is.call(x[[1]]) && is.symbol(x[[1]][[1]]) && as.character(x[[1]][[1]]) %in% c("::", ":::")) as.character(x[[1]][[3]]) else ""
      if (g %in% c("<-", "=") && length(x) == 3 && is.symbol(x[[2]]) && only(x[[3]])) vars[[as.character(x[[2]])]] <<- strs(x[[3]])
      if (g %in% c("::", ":::")) put("NAMED", as.character(x[[2]]))
      if (g %in% LOAD && length(x) > 1) {
        p <- first(x)
        if (is.character(p)) put("NAMED", p) else if (is.symbol(p)) { if (isTRUE(x$character.only)) indirect(top) else put("NAMED", as.character(p)) } else if (!is.null(p)) indirect(top)
      }
      if (g %in% c("install.packages", "p_load")) put("NAMED", c(strs(x), vapply(Filter(function(y) !missing(y) && is.symbol(y), as.list(x)[-1]), as.character, ""), unlist(vars[all.names(x)])))
      if (g == "source" && length(strs(x))) put("SOURCED", basename(strs(x)))
      if (any(vapply(as.list(x)[-1], function(y) !missing(y) && is.symbol(y) && as.character(y) %in% LOAD, NA))) indirect(x)   # lapply(pkgs, library, character.only = TRUE)
      for (y in as.list(x)) if (!missing(y)) walk(y, top)
    } else if (is.pairlist(x)) for (y in as.list(x)) if (!missing(y)) walk(y, top)
  }
  indirect <- function(e) put("NAMED", c(strs(e), unlist(vars[intersect(all.names(e), names(vars))])))
  for (e in as.list(ex)) walk(e, e)
}

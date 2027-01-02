# Deterministic comparison of two R values (D165).  The first is the factual value, the second the one without the optional package.
# compare(a, b, ctl) -> list(class, detail, path, rel): the most severe difference found, by the order of CLASSES.
# ctl is the value of a second unchanged execution.  Where it differs from a (times, addresses), the place is not compared; the rest of the value is.
#
# same        no difference that the rules see
# opaque      only parts that cannot be compared (environments, functions, pointers) differ
# negligible  numbers differ by at most TOL_NUM (relative)
# cosmetic    same numbers and words; other class, attribute, name order of attributes, colour, spacing, punctuation, letter case or type of storage
# extra       something is there only without the package
# type        another kind of object with other content
# value       numbers, logicals or words differ
# missing     a component, row, column or value is there only with the package (NULL, NA, empty, shorter)
CLASSES <- c("same", "opaque", "negligible", "cosmetic", "extra", "type", "value", "missing")
TOL_SAME <- 1e-12; TOL_NUM <- 1e-6
MAXN <- 2000L  # differences inspected per value

.res <- function(class = "same", path = "", detail = "", rel = NA_real_) list(class = class, path = path, detail = substr(detail, 1, 200), rel = rel)
.worse <- function(x, y) if (match(y$class, CLASSES) > match(x$class, CLASSES)) y else if (identical(x$class, y$class) && isTRUE(y$rel > x$rel)) y else x
.words <- function(x) {  # the content of a string without its dress
  x <- enc2utf8(as.character(x))
  x <- gsub("\033\\[[0-9;]*[A-Za-z]|\033\\]8;[^\a]*(\a|\033\\\\)", "", x, perl = TRUE)
  x <- iconv(x, "UTF-8", "ASCII//TRANSLIT", sub = "")
  tolower(gsub("[^A-Za-z0-9.+-]+", " ", gsub("(?<![0-9])[.+-]+(?![0-9])", " ", x, perl = TRUE)))
}
.trim <- function(x) gsub("^ +| +$", "", gsub(" +", " ", x))
.short <- function(x) paste(utils::head(format(x, digits = 6), 4), collapse = " ")

PLOTS <- c("ggplot", "gg", "ggplot_built", "Layer", "ggproto", "Scale", "grob", "gTree", "gList", "gtable", "trellis", "plotly", "htmlwidget", "recordedplot", "shiny.tag", "shiny.tag.list")
.plot <- function(x) !is.null(attr(x, "class")) && any(class(x) %in% PLOTS)  # places inside a plot are marked in the path
.NOCTL <- structure(list(), class = "ablate_no_control")
.is_ctl <- function(x) !inherits(x, "ablate_no_control")
.part <- function(ctl, get) if (.is_ctl(ctl)) tryCatch(get(ctl), error = function(e) NULL) else ctl  # the same component of the control

.atomic <- function(a, b, path, ctl = .NOCTL) {
  if (.is_ctl(ctl) && !identical(as.vector(a), as.vector(ctl))) {  # unstable positions are left out; an unstable length or type leaves nothing to compare
    if (is.factor(a)) a <- as.character(a)
    if (is.factor(b)) b <- as.character(b)
    if (is.factor(ctl)) ctl <- as.character(ctl)
    a <- as.vector(unclass(a)); b <- as.vector(unclass(b)); ctl <- as.vector(unclass(ctl))
    if (!is.atomic(ctl) || length(ctl) != length(a) || typeof(ctl) != typeof(a) || !is.atomic(b)) return(.res())
    k <- if (is.double(a)) (is.na(a) & is.na(ctl)) | (!is.na(a) & !is.na(ctl) & (a == ctl | abs(a - ctl) <= TOL_NUM * pmax(abs(a), abs(ctl)))) else (is.na(a) & is.na(ctl)) | (!is.na(a) & !is.na(ctl) & a == ctl)
    if (is.double(a)) {  # times and the like agree at some positions by chance: of an unstable vector of numbers only new NAs count
      if (is.numeric(b) && length(b) == length(a)) { n <- is.na(b) & !is.na(a) & !is.na(ctl); return(if (any(n)) .res("missing", path, sprintf("%d of %d values become NA", sum(n), length(a))) else .res()) }
      return(if (length(b) == 0) .res("missing", path, "empty instead of unstable values") else .res())
    }
    if (length(b) == length(a)) { if (!any(k)) return(.res()); a <- a[k]; b <- b[k] } else if (!any(k)) return(if (length(b) == 0) .res("missing", path, "empty instead of unstable values") else .res())
  }
  if (is.factor(a)) a <- as.character(a)
  if (is.factor(b)) b <- as.character(b)
  a <- as.vector(unclass(a)); b <- as.vector(unclass(b)); attributes(a) <- attributes(b) <- NULL
  num <- function(x) is.numeric(x) || is.logical(x) || is.complex(x)
  if (length(a) == 0 && length(b) == 0) return(.res())
  if (length(b) == 0) return(.res("missing", path, paste("empty instead of", length(a), "values:", .short(a))))
  if (length(a) == 0) return(.res("extra", path, paste(length(b), "values:", .short(b))))
  if (num(a) && num(b)) {
    if (length(a) != length(b)) return(.res(if (length(b) < length(a)) "missing" else "extra", path, sprintf("length %d -> %d", length(a), length(b))))
    na <- is.na(a); nb <- is.na(b)
    if (any(nb & !na)) return(.res("missing", path, sprintf("%d of %d values become NA, first: %s", sum(nb & !na), length(a), .short(a[nb & !na][1]))))
    r <- .res()
    if (any(na & !nb)) r <- .res("extra", path, sprintf("%d NA replaced, first by %s", sum(na & !nb), .short(b[na & !nb][1])))
    k <- !na & !nb
    x <- a[k]; y <- b[k]
    d <- x != y
    if (!any(d)) return(r)
    if (is.logical(a) && is.logical(b)) return(.worse(r, .res("value", path, sprintf("%d of %d logical values flip, first %s -> %s", sum(d), length(a), x[d][1], y[d][1]), Inf)))
    x <- x[d]; y <- y[d]
    rel <- ifelse(is.finite(x) & is.finite(y), Mod(x - y) / pmax(Mod(x), Mod(y), .Machine$double.xmin), Inf)
    if (length(a) > 1 && is.double(a)) {  # rounding of values that are zero up to noise, on the scale of the vector
      s <- max(Mod(a[is.finite(Mod(a))]), 0)
      rel <- pmin(rel, ifelse(is.finite(Mod(x - y)) & Mod(x - y) <= 1e-10 * s, 0, Inf))
    }
    m <- max(rel); i <- which.max(rel)
    return(.worse(r, .res(if (m <= TOL_SAME) "same" else if (m <= TOL_NUM) "negligible" else "value", path, sprintf("%d of %d numbers differ, most %s -> %s", sum(d), length(a), .short(x[i]), .short(y[i])), m)))
  }
  if (is.raw(a) || is.raw(b)) return(if (identical(a, b)) .res() else .res("value", path, "bytes differ", Inf))
  ta <- as.character(a); tb <- as.character(b)
  if (identical(ta, tb)) return(.res("cosmetic", path, paste(typeof(a), "->", typeof(b))))
  xa <- .trim(paste(.words(ta), collapse = " ")); xb <- .trim(paste(.words(tb), collapse = " "))
  if (identical(xa, xb)) return(.res("cosmetic", path, paste("text:", .short(ta[!ta %in% tb][1]), "->", .short(tb[!tb %in% ta][1]))))
  if (length(ta) == length(tb)) {
    if (any(is.na(tb) & !is.na(ta))) return(.res("missing", path, sprintf("%d of %d strings become NA", sum(is.na(tb) & !is.na(ta)), length(ta))))
    d <- which(is.na(ta) != is.na(tb) | (!is.na(ta) & !is.na(tb) & ta != tb))
    if (all(!nzchar(.trim(.words(tb[d]))) & nzchar(.trim(.words(ta[d]))))) return(.res("missing", path, paste("text becomes empty:", .short(ta[d][1]))))
    return(.res("value", path, paste(length(d), "strings differ:", .short(ta[d][1]), "->", .short(tb[d][1])), Inf))
  }
  if (length(tb) < length(ta) && all(.words(tb) %in% .words(ta))) return(.res("missing", path, sprintf("%d of %d strings are absent, first: %s", length(ta) - length(tb), length(ta), .short(ta[!ta %in% tb][1]))))
  if (length(tb) > length(ta) && all(.words(ta) %in% .words(tb))) return(.res("extra", path, sprintf("%d strings more, first: %s", length(tb) - length(ta), .short(tb[!tb %in% ta][1]))))
  .res("value", path, paste("strings differ:", .short(ta[!ta %in% tb][1]), "->", .short(tb[!tb %in% ta][1])), Inf)
}

compare <- function(a, b, ctl = .NOCTL, path = "", depth = 0, st = NULL) {
  if (is.null(st)) { st <- new.env(); st$n <- 0L }
  st$n <- st$n + 1L
  if (st$n > MAXN * 25L || depth > 40) return(.res())
  if (identical(a, b, ignore.bytecode = TRUE, ignore.environment = TRUE, ignore.srcref = TRUE)) return(.res())
  op <- function(x) is.function(x) || is.environment(x) || typeof(x) %in% c("externalptr", "weakref", "promise", "bytecode")
  if ((.plot(a) || .plot(b)) && !grepl("<plot>", path, fixed = TRUE)) path <- paste0(path, "<plot>")
  if (is.null(b)) return(if (is.null(ctl)) .res() else .res("missing", path, paste("NULL instead of", class(a)[1])))
  if (is.null(a)) return(if (.is_ctl(ctl) && !is.null(ctl)) .res() else .res("extra", path, paste(class(b)[1], "instead of NULL")))
  if (is.null(ctl) || (.is_ctl(ctl) && !identical(class(a), class(ctl)))) return(.res())  # the unchanged execution is unstable here
  if (op(a) || op(b)) {
    if (is.environment(a) && is.environment(b) && !identical(a, globalenv()) && depth < 12 && !isNamespace(a) && !isNamespace(b)) {
      f <- function(e) { n <- sort(ls(e, all.names = FALSE)); n <- n[!vapply(n, function(k) bindingIsActive(k, e), NA)]; n <- utils::head(n, 60); mget(n, envir = e, ifnotfound = list(NULL)) }
      if (any(vapply(st$seen, identical, NA, a))) return(.res())
      st$seen <- c(st$seen, a)
      r <- tryCatch(compare(f(a), f(b), .part(ctl, f), paste0(path, "<env>"), depth + 1, st), error = function(e) .res("opaque", path, "environment"))
      return(if (r$class == "same") .res() else r)
    }
    if (is.function(a) && is.function(b)) return(if (identical(deparse(args(a)), deparse(args(b))) && identical(deparse(body(a)), deparse(body(b)))) .res() else .res("opaque", path, "function"))
    if (typeof(a) == typeof(b)) return(.res("opaque", path, typeof(a)))
    return(.res("type", path, paste(class(a)[1], "->", class(b)[1])))
  }
  if (is.language(a) || is.language(b)) return(if (identical(deparse(a), deparse(b))) .res() else .res("opaque", path, paste("code", substr(deparse(a)[1], 1, 60), "->", substr(deparse(b)[1], 1, 60))))
  r <- .res()
  dress <- function(d) .res("cosmetic", path, d)
  if (isS4(a) && isS4(b) && !is.list(a) && !is.atomic(a)) {
    sa <- methods::slotNames(a); sb <- methods::slotNames(b)
    if (!identical(class(a), class(b))) r <- dress(paste("class", class(a)[1], "->", class(b)[1]))
    for (s in setdiff(sa, sb)) r <- .worse(r, .res("missing", paste0(path, "@", s), "slot"))
    for (s in setdiff(sb, sa)) r <- .worse(r, .res("extra", paste0(path, "@", s), "slot"))
    for (s in intersect(sa, sb)) r <- .worse(r, compare(attr(a, s, TRUE), attr(b, s, TRUE), .part(ctl, function(z) attr(z, s, TRUE)), paste0(path, "@", s), depth + 1, st))
    return(r)
  }
  if (!identical(class(a), class(b))) r <- dress(paste("class", paste(class(a), collapse = "/"), "->", paste(class(b), collapse = "/")))
  la <- is.list(a); lb <- is.list(b)
  if (la && lb) {
    na <- names(a); nb <- names(b); x <- unclass(a); y <- unclass(b); z <- if (.is_ctl(ctl)) unclass(ctl) else ctl; nz <- if (.is_ctl(ctl)) names(ctl) else na
    named <- !is.null(na) && !is.null(nb) && all(nzchar(na)) && all(nzchar(nb)) && !anyDuplicated(na) && !anyDuplicated(nb)
    if (named) {
      for (s in utils::head(intersect(setdiff(na, nb), nz), 5)) r <- .worse(r, .res("missing", paste0(path, "$", s), paste(class(x[[s]])[1], "component", if (is.atomic(x[[s]])) .short(x[[s]]) else "")))
      for (s in utils::head(setdiff(setdiff(nb, na), if (.is_ctl(ctl)) nz), 5)) r <- .worse(r, .res("extra", paste0(path, "$", s), "component"))
      k <- intersect(na, nb)
      if (!identical(k, intersect(nb, na))) r <- .worse(r, dress("order of components"))
      for (s in utils::head(k, MAXN)) r <- .worse(r, compare(x[[s]], y[[s]], .part(z, function(u) u[[s]]), paste0(path, "$", s), depth + 1, st))
    } else {
      if (.is_ctl(ctl) && length(z) != length(x)) return(r)
      if (length(x) != length(y)) r <- .worse(r, .res(if (length(y) < length(x)) "missing" else "extra", path, sprintf("list of %d -> %d", length(x), length(y))))
      else if (!identical(na, nb)) r <- .worse(r, .res("cosmetic", path, "names"))
      for (i in seq_len(min(length(x), length(y), MAXN))) r <- .worse(r, compare(x[[i]], y[[i]], .part(z, function(u) u[[i]]), paste0(path, "[[", i, "]]"), depth + 1, st))
    }
  } else if (is.atomic(a) && is.atomic(b)) {
    da <- dim(a); db <- dim(b)
    if (.is_ctl(ctl) && !identical(da, dim(ctl))) return(r)
    if (!is.null(da) && !is.null(db) && !identical(da, db)) return(.worse(r, .res(if (prod(db) < prod(da)) "missing" else "extra", path, paste("dimensions", paste(da, collapse = "x"), "->", paste(db, collapse = "x")))))
    r <- .worse(r, .atomic(a, b, path, ctl))
  } else {  # a list against a vector: the same content in another container is dress
    f <- function(x) tryCatch(unlist(x, use.names = FALSE), error = function(e) NULL)
    u <- f(a); v <- f(b)
    s <- if (is.atomic(u) && is.atomic(v) && !is.null(u) && !is.null(v)) .atomic(u, v, path, if (.is_ctl(ctl)) f(ctl) else ctl) else .res("type", path, "")
    return(.worse(r, if (s$class %in% c("same", "negligible", "cosmetic")) .res("cosmetic", path, paste(class(a)[1], "->", class(b)[1])) else .res("type", path, paste(class(a)[1], "->", class(b)[1]))))
  }
  ea <- attributes(a); eb <- attributes(b); skip <- c("names", "class", "dim", "srcref", "wholeSrcref", "srcfile", ".Environment", "row.names", "comment")
  ka <- setdiff(names(ea), skip); kb <- setdiff(names(eb), skip)
  for (s in union(ka, kb)) {
    q <- compare(ea[[s]], eb[[s]], .part(ctl, function(u) attr(u, s, TRUE)), paste0(path, "@", s), depth + 1, st)
    if (!q$class %in% c("same", "opaque", "negligible")) {  # names of rows and columns are content; other attributes are dress unless they hold numbers or tables
      if (s %in% c("levels", "tsp", "tzone", "units", "dimnames") || (q$class %in% c("value", "missing") && (is.numeric(ea[[s]]) || is.data.frame(ea[[s]]) || is.matrix(ea[[s]])))) r <- .worse(r, q)
      else r <- .worse(r, .res("cosmetic", paste0(path, "@", s), paste("attribute;", q$class, q$detail)))
    }
  }
  if (is.data.frame(a) && is.data.frame(b) && !identical(attr(a, "row.names"), attr(b, "row.names")) && (is.character(attr(a, "row.names")) || is.character(attr(b, "row.names"))))
    r <- .worse(r, if (is.character(attr(a, "row.names")) && is.character(attr(b, "row.names"))) .atomic(attr(a, "row.names"), attr(b, "row.names"), paste0(path, "@row.names")) else dress("row names"))
  r
}

compare_text <- function(a, b, ctl = a) {  # printed output: lines
  if (identical(a, b)) return(.res())
  if (!identical(a, ctl)) {  # lines that two unchanged executions print differently
    if (length(ctl) == length(a) && length(b) == length(a)) { k <- a == ctl; a <- a[k]; b <- b[k] }
    else { n <- .trim(gsub("[0-9]+", "#", .words(setdiff(c(a, ctl), intersect(a, ctl))))); drop <- function(x, y) x[x %in% y | !.trim(gsub("[0-9]+", "#", .words(x))) %in% n]; b <- drop(b, a); a <- a[a %in% ctl] }
    if (identical(a, b)) return(.res())
  }
  wa <- .trim(.words(a)); wb <- .trim(.words(b)); wa <- wa[nzchar(wa)]; wb <- wb[nzchar(wb)]
  if (identical(paste(wa, collapse = " "), paste(wb, collapse = " "))) return(.res("cosmetic", "output", "spacing, colour or punctuation"))
  lost <- wa[!wa %in% wb]; new <- wb[!wb %in% wa]
  if (!length(new) && !length(lost)) return(.res("cosmetic", "output", "order or repetition of lines"))
  if (!length(new)) return(.res("missing", "output", paste(length(lost), "lines, first:", lost[1])))
  if (!length(lost)) return(.res("extra", "output", paste(length(new), "lines, first:", new[1])))
  n <- function(x) gsub("[-+]?[0-9.]+(e[-+]?[0-9]+)?", "#", x)
  .res("value", "output", paste(if (identical(n(lost), n(new))) "numbers:" else "text:", lost[1], "->", new[1]), Inf)
}

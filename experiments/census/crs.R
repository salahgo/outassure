# Do two notations of a coordinate reference system mean the same?  (D173)  usage: Rscript crs.R DIR... OUT.tsv < cells.tsv      cell<TAB>function
# A last row per value, `rest`, gives the class of what still differs once the text of every reference system is made equal in both values (compare.R).
# Walks the returned values of the complete and the reduced library in parallel and compares every reference system at the same place by GDAL (sf::st_crs).
a <- commandArgs(TRUE); dirs <- head(a, -1); q <- read.delim(file("stdin"), header = FALSE, stringsAsFactors = FALSE); con <- file(tail(a, 1), "w")
wkt <- function(z) { k <- tryCatch(comment(z), error = function(e) NULL); if (is.character(k) && length(k) == 1 && nzchar(k)) k }  # sp keeps the full description in a comment
txt <- function(x) is.character(x) && length(x) == 1
here <- dirname(sub("--file=", "", grep("--file=", commandArgs(FALSE), value = TRUE))); cmp <- new.env(parent = baseenv()); sys.source(file.path(here, "compare.R"), cmp)
level <- function(x, d = 0) { # the same value with every text of a reference system replaced by a constant
  if (d > 12) return(x)
  if (isS4(x)) { if (inherits(x, "CRS")) { attr(x, "projargs") <- "C"; attr(x, "comment") <- NULL; return(x) }
    for (s in methods::slotNames(x)) { u <- attr(x, s, TRUE); if (is.null(u)) next; attr(x, s) <- if (s %in% c("srs", "projargs", "crs") && is.character(u)) "C" else level(u, d + 1) }; return(x) }
  if (!is.null(attr(x, "crs"))) attr(x, "crs") <- "C"
  if (is.list(x) && !is.environment(x)) { if (inherits(x, "crs")) return("C"); at <- attributes(x); x <- lapply(unclass(x), level, d + 1); attributes(x) <- at }
  else if (is.character(x) && length(x) && any(i <- !is.na(x) & grepl("proj=|CRS\\[|^EPSG:|init=", x))) x[i] <- "C"
  x
}
found <- list()
walk <- function(x, y, path, d = 0) {
  if (d > 9 || length(found) > 60) return(invisible())
  if (isS4(x)) for (s in methods::slotNames(x)) { u <- attr(x, s, TRUE); v <- tryCatch(attr(y, s, TRUE), error = function(e) NULL); p <- paste0(path, "@", s)
    if (s %in% c("srs", "projargs", "proj4string", "crs") && (txt(u) || is.character(u))) { found[[length(found) + 1]] <<- list(path = p, a = c(wkt(x), u, NA)[1], b = if (is.character(v)) c(wkt(y), v, NA)[1] else NA) } else walk(u, v, p, d + 1) }
  else if (is.list(x)) for (i in seq_along(unclass(x))) walk(unclass(x)[[i]], tryCatch(unclass(y)[[i]], error = function(e) NULL), paste0(path, "$", if (is.null(names(x))) i else names(x)[i]), d + 1)
  else if (is.character(x) && length(x) == 1 && !is.na(x) && grepl("proj=|CRS\\[|^EPSG:", x)) found[[length(found) + 1]] <<- list(path = path, a = x, b = if (is.character(y)) c(y, NA)[1] else NA)
  if (!isS4(x) && !is.null(attr(x, "crs"))) { u <- attr(x, "crs"); v <- attr(y, "crs"); g <- function(z) if (is.list(z)) c(z$wkt, NA)[1] else c(as.character(z), NA)[1]; found[[length(found) + 1]] <<- list(path = paste0(path, "%crs"), a = g(u), b = g(v)) }
}
sys <- function(s) tryCatch(suppressWarnings(sf::st_crs(s)), error = function(e) sf::NA_crs_)
meaning <- function(x, y) { e <- function(s) is.na(s) || !nzchar(s); if (e(x) && e(y)) return("none"); if (e(y)) return("lost"); if (e(x)) return("added"); if (identical(x, y)) return("equal text"); u <- sys(x); v <- sys(y); if (is.na(u) || is.na(v)) return("not readable"); if (isTRUE(u == v)) return("same system"); "other system" }
for (r in seq_len(nrow(q))) { k <- Filter(file.exists, file.path(dirs, q[r, 1])); if (!length(k)) next
  x <- tryCatch(suppressWarnings(suppressMessages(lapply(file.path(k[1], c("full1.rds", "absent.rds", "full2.rds")), readRDS))), error = function(e) NULL); if (is.null(x)) next
  for (i in setdiff(names(x[[1]]), "stopped")) { u <- x[[1]][[i]]$ret[[q[r, 2]]]; v <- x[[2]][[i]]$ret[[q[r, 2]]]; if (is.null(u)) next; found <- list(); walk(u, v, "")
    for (z in found) cat(q[r, 1], i, q[r, 2], meaning(z$a, z$b), z$path, gsub("[\t\n ]+", " ", substr(z$a, 1, 400)), gsub("[\t\n ]+", " ", substr(z$b, 1, 400)), "\n", sep = "\t", file = con)
    w <- tryCatch(suppressWarnings(cmp$compare(level(u), level(v), level(x[[3]][[i]]$ret[[q[r, 2]]]))), error = function(e) list(class = "failed", path = "", detail = conditionMessage(e)))
    o <- tryCatch(suppressWarnings(cmp$compare(level(u), level(x[[3]][[i]]$ret[[q[r, 2]]]))), error = function(e) list(path = NA))  # two complete runs differ at this place: it varies by itself
    if (w$class != "same" && identical(o$path, w$path)) w$class <- "varies"
    cat(q[r, 1], i, q[r, 2], paste("rest:", w$class), w$path, gsub("[\t\n ]+", " ", substr(w$detail, 1, 300)), "", "\n", sep = "\t", file = con) } }
close(con)

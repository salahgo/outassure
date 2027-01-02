# Messages, warnings and lines on standard error about an absent package when the package under test is loaded or at the expressions up to LAST (D165 A2).  usage: Rscript elsewhere.R PACKAGE TOPIC LAST OPTIONAL
# The state of this script is local: an example may use any variable (D168).
(function(a) {
  say <- character(); at <- 0L; note <- function(where, m) say <<- c(say, paste0(where, "\t", m))
  f <- tempfile(fileext = ".R"); db <- tools::Rd_db(a[1], lib.loc = Sys.getenv("FULL")); tools::Rd2ex(db[[paste0(a[2], ".Rd")]], f, commentDonttest = FALSE); ex <- parse(f, keep.source = FALSE)
  options(warn = 1, device.ask.default = FALSE, timeout = 5); log <- tempfile(); con <- file(log, "w"); sink(con, type = "message")
  lines <- function(where) { base::flush(con); x <- base::readLines(log, warn = FALSE); if (length(x) > at) { for (l in x[(at + 1):length(x)]) note(where, l); at <<- length(x) } }
  watch <- function(expr, where) withCallingHandlers(expr, message = function(m) { note(where, conditionMessage(m)); invokeRestart("muffleMessage") }, warning = function(m) { note(where, conditionMessage(m)); invokeRestart("muffleWarning") })
  watch(library(a[1], character.only = TRUE), "load"); lines("load")
  setwd(dirname(tempfile())); grDevices::pdf(NULL); set.seed(1)
  for (i in seq_len(as.integer(a[3]))) {
    ok <- tryCatch(watch({ utils::capture.output({ w <- withVisible(eval(ex[[i]], globalenv())); if (w$visible) print(w$value) }); TRUE }, i), error = function(e) FALSE)
    if (sink.number(type = "message") == 2L) { at <- length(base::readLines(log, warn = FALSE)); sink(con, type = "message") }  # the example took the message stream away
    lines(i); if (!ok) break
  }
  while (sink.number() > 0) sink(); sink(type = "message")
  hit <- grep(paste0("(?<![A-Za-z0-9.])", gsub(".", "[.]", a[4], fixed = TRUE), "(?![A-Za-z0-9.])"), say, perl = TRUE, value = TRUE)
  cat(sprintf("\nELSEWHERE\t%d\t%s\n", length(hit), gsub("\n", " ", substr(paste(iconv(hit, "", "UTF-8", sub = "?"), collapse = " // "), 1, 400))))
})(commandArgs(TRUE))

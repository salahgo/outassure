# The loop of runner.R without any inspection of variables (D152): evaluates, prints, records errors, sets the same markers.
.tk <- new.env(parent = baseenv())
local({
  a <- commandArgs(TRUE)
  ex <- parse(a[1], keep.source = FALSE)
  con <- file(file.path(a[2], "steps.txt"), "wb")
  g <- globalenv()
  put <- function(k, v) if (length(v)) writeLines(paste0(k, "\t", gsub("[\n\t]", " ", v)), con)
  for (i in seq_along(ex)) {
    e <- ex[[i]]; err <- ""
    file.exists(sprintf("/tk/mark/%d", i))
    out <- character(); tc <- textConnection("out", "w", local = TRUE); sink(tc)
    v <- tryCatch(withVisible(eval(e, g)), error = function(z) { err <<- conditionMessage(z); NULL })
    if (!is.null(v) && v$visible) tryCatch(if (isS4(v$value)) methods::show(v$value) else print(v$value), error = function(z) err <<- conditionMessage(z))
    while (sink.number() > 0) sink()
    close(tc)
    file.exists("/tk/mark/0")
    put("step", i); put("error", if (nzchar(err)) err else NULL)
    if (length(out)) writeLines(paste0("out\t", out), con)
    writeLines("end", con); flush(con)
  }
  close(con)
})

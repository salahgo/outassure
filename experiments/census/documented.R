# Does the help page of a function name the optional package?  stdin: package<TAB>function<TAB>optional      usage: Rscript documented.R LIBRARY
lib <- commandArgs(TRUE)[1]; d <- read.delim(file("stdin"), header = FALSE, stringsAsFactors = FALSE); memo <- new.env()
for (k in seq_len(nrow(d))) { p <- d[k, 1]
  if (is.null(memo[[p]])) memo[[p]] <- tryCatch(tools::Rd_db(p, lib.loc = lib), error = function(e) list())
  hit <- Filter(function(r) { a <- unlist(lapply(r, function(x) if (identical(attr(x, "Rd_tag"), "\\alias")) paste(unlist(x), collapse = ""))); d[k, 2] %in% trimws(a) }, memo[[p]])
  t <- if (length(hit)) paste(unlist(hit[[1]]), collapse = " ") else NA
  w <- paste0("(?<![A-Za-z0-9.])", gsub(".", "[.]", d[k, 3], fixed = TRUE), "(?![A-Za-z0-9.])")
  cat(p, d[k, 2], d[k, 3], if (is.na(t)) "no page" else if (grepl(w, t, perl = TRUE)) "named" else "not named", "\n", sep = "\t") }

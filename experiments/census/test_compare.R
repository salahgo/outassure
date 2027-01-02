# Rules of the comparator at its edges (D173).  usage: Rscript test_compare.R   (in the directory of compare.R)
e <- new.env(parent = baseenv()); sys.source("compare.R", e)
is <- function(what, a, b, class, control = a) { r <- e$compare(a, b, control)$class; if (!identical(r, class)) stop(what, ": ", r, " instead of ", class); cat("ok  ", what, "->", class, "\n") }
x <- as.numeric(1:1e5); y <- x; y[5] <- 5.05
is("one of 100,000 numbers changes by one per cent", x, y, "value")
is("a number beside one that is 1e12 times larger", c(1e12, 1), c(1e12, 2), "same")
is("a number beside one that is 1e9 times larger", c(1e9, 1), c(1e9, 2), "value")
is("zero becomes 1e-20", 0, 1e-20, "value"); is("relative difference 5e-7", 1, 1 + 5e-7, "negligible"); is("relative difference 2e-6", 1, 1 + 2e-6, "value"); is("relative difference 1e-13", 1, 1 + 1e-13, "same")
is("NA becomes a number", NA_real_, 1, "extra"); is("a number becomes NA", 1, NA_real_, "missing"); is("NaN becomes NA", NaN, NA_real_, "same"); is("a number becomes infinite", 1, Inf, "value")
is("a truth value flips", TRUE, FALSE, "value"); is("integer becomes double", 1L, 1, "cosmetic"); is("case and spaces", "Abc d", "abc  D", "cosmetic"); is("accent", "é", "e", "cosmetic")
is("a varying number", 1, 3, "same", 2); is("a varying vector, one value becomes NA", c(1, 5), c(NA, 5), "missing", c(2, 5)); is("a varying vector, a stable number changes", c(1, 5), c(1.5, 9), "same", c(2, 5))

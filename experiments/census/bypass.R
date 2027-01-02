# Functions of all packages that ask by packageDescription(), packageVersion() or that look into libraries themselves (D165 A7).  usage: Rscript bypass.R PACKAGES.txt OUT.tsv      library: /tk/all
a <- commandArgs(TRUE); P <- readLines(a[1]); con <- file(a[2], "w")
W <- c("packageDescription", "packageVersion", ".packages", ".libPaths", "packageDate", "maintainer", "citation", "read.dcf", "available.packages")
for (p in P) { b <- file.path("/tk/all", p, "R", p); if (!file.exists(paste0(b, ".rdx"))) next
  e <- new.env(parent = globalenv()); r <- tryCatch({ lazyLoad(b, e); TRUE }, error = function(e) FALSE); if (!r) next
  for (n in ls(e, all.names = TRUE)) { f <- tryCatch(suppressWarnings(get(n, e)), error = function(e) NULL); if (!is.function(f) || is.primitive(f)) next
    st <- list(body(f)); while (length(st)) { x <- st[[length(st)]]; st[[length(st)]] <- NULL
      if (is.call(x)) { h <- x[[1]]; h <- if (is.symbol(h)) as.character(h) else if (is.call(h) && length(h) == 3) as.character(h[[3]])[1] else ""
        if (h %in% W) cat(p, n, h, substr(paste(deparse(x, 200), collapse = " "), 1, 140), "\n", sep = "\t", file = con)
        L <- as.list(x); for (i in seq_along(L)) if (!identical(L[[i]], quote(expr=)) && (is.call(L[[i]]))) st[[length(st) + 1]] <- L[[i]] } } } }
close(con)

# Static finder of guards (D165, upper bound for what the census can reach): branches of functions that depend on whether a package that is only suggested is installed, and whether the branch without it stops, says something or is silent.
# usage: Rscript static.R LIBRARY PACKAGES.txt OUT.tsv      A syntactic label: custom functions that signal are not recognised, and a silent branch need not change a result.
args <- commandArgs(TRUE); lib <- args[1]; pk <- readLines(args[2]); out <- args[3]
AV <- c("requireNamespace","require","is_installed","is_pkg_available","is.installed","pkg_available","check_if_installed","loadNamespace","find.package","is_available","has_package","package_installed","is_package_installed","isInstalled","pkg_is_installed","system.file","library")
ERR <- c("stop","abort","rlang_abort","cli_abort","check_installed","check_if_installed","stopifnot","assert_that","assertthat","stop_glue","ui_stop","error","Stop","stopf","halt","cancel","skip","need","validate","on_missing")
MSG <- c("warning","message","cat","print","warn","inform","packageStartupMessage","cli_warn","cli_inform","cli_alert_warning","cli_alert_info","cli_alert_danger","cli_text","ui_info","ui_warn","warning_glue","message_glue","messagef","warningf","alert_warning","signalCondition","install.packages","install_github","showNotification","menu","askYesNo","readline","tkmessageBox","gmessage","format_warning","ui_oops","ui_todo")
fn <- function(e) { if (!is.call(e)) return(""); f <- e[[1]]; if (is.symbol(f)) as.character(f) else if (is.call(f) && length(f)==3 && is.symbol(f[[1]]) && as.character(f[[1]]) %in% c("::",":::")) as.character(f[[3]]) else "" }
kids <- function(e) if (is.call(e)||is.expression(e)||is.pairlist(e)) as.list(e) else if (is.function(e)) list(body(e)) else list()
miss <- function(x) identical(x, quote(expr=))
K <- function(x) { L <- as.list(x); L[!vapply(seq_along(L), function(i) is.null(L[[i]]) || identical(L[[i]], quote(expr=)), NA)] }
calls <- function(e) { r <- character(); st <- list(e); while(length(st)) { x <- st[[length(st)]]; st[[length(st)]] <- NULL; if (is.call(x)) { r <- c(r, fn(x)); st <- c(st, K(x)) } else if (is.pairlist(x)) st <- c(st, K(x)) }; r }
strs <- function(e) { r <- character(); st <- list(e); while(length(st)) { x <- st[[length(st)]]; st[[length(st)]] <- NULL; if (is.character(x)) r <- c(r,x) else if (is.call(x)) { if (fn(x) %in% c("require","library") && length(x)>1 && !identical(x[[2]],quote(expr=)) && is.symbol(x[[2]])) r <- c(r, as.character(x[[2]])); st <- c(st, K(x)) } }; r }
avail <- function(e, opt) { # availability call on an optional package inside e -> package name(s)
  r <- character(); st <- list(e)
  while(length(st)) { x <- st[[length(st)]]; st[[length(st)]] <- NULL
    if (is.call(x)) { if (fn(x) %in% AV) { s <- intersect(strs(x), opt); r <- c(r, s) }
      if (fn(x) %in% c("%in%","is.element") ) { a <- calls(x); if (any(c("installed.packages",".packages","loadedNamespaces","rownames") %in% a)) r <- c(r, intersect(strs(x),opt)) }
      st <- c(st, K(x)) } }
  unique(r) }
sgn <- function(e, opt, vars) { # polarity: TRUE if cond true when available; FALSE if true when missing; NA mixed/unknown
  if (is.call(e)) { f <- fn(e); if (f=="(") return(sgn(e[[2]],opt,vars)); if (f=="!") return(!sgn(e[[2]],opt,vars))
    if (f %in% c("&&","&","||","|")) { for (i in 2:3) if (length(avail(e[[i]],opt)) || any(all.vars(e[[i]]) %in% vars)) return(sgn(e[[i]],opt,vars)) }
    if (f=="inherits") return(FALSE)
    if (f=="==" ) { if (identical(e[[3]],"") || identical(e[[3]],FALSE)) return(FALSE); return(TRUE) }
    if (f=="is.null") return(FALSE); return(TRUE) }
  TRUE }
kind <- function(b) { if (is.null(b) || miss(b)) return("silent"); a <- calls(b); if (any(a %in% ERR)) "error" else if (any(a %in% MSG)) "message" else "silent" }
short <- function(e,n=220) substr(paste(deparse(e, width.cutoff=120L), collapse=" "),1,n)
con <- file(out,"w"); 
for (p in pk) { d <- file.path(lib,p); if (!file.exists(file.path(d,"R",paste0(p,".rdx")))) { cat("NOLIB",p,"\n",sep="\t",file=con); next }
  des <- read.dcf(file.path(d,"DESCRIPTION")); g <- function(k) if (k %in% colnames(des)) gsub("[ \n(].*","",trimws(strsplit(des[1,k],",")[[1]])) else character()
  opt <- setdiff(c(g("Suggests"),g("Enhances")), c(g("Depends"),g("Imports"),"testthat"))
  ns <- tryCatch(parseNamespaceFile(p, lib), error=function(e) NULL)
  env <- new.env(); ok <- tryCatch({ lazyLoad(file.path(d,"R",p), envir=env); TRUE }, error=function(e) FALSE)
  nm <- if (ok) ls(env, all.names=TRUE) else character(); nf <- 0
  exps <- if (!is.null(ns)) { x <- ns$exports; if (length(ns$exportPatterns)) x <- unique(c(x, unlist(lapply(ns$exportPatterns, function(q) grep(q,nm,value=TRUE))))); x } else character()
  s3 <- if (!is.null(ns) && length(ns$S3methods)) paste(ns$S3methods[,1],ns$S3methods[,2],sep=".") else character()
  for (n in nm) { f <- tryCatch(get(n, envir=env, inherits=FALSE), error=function(e) NULL); if (!is.function(f) || is.primitive(f)) next; nf <- nf+1
    bd <- body(f); if (is.null(bd)) next; a <- calls(bd); if (!any(a %in% c(AV,"installed.packages","tryCatch","try"))) next
    vars <- character()
    walk <- function(e) { if (is.call(e)) { if (fn(e) %in% c("<-","=","<<-") && length(e)==3 && is.symbol(e[[2]]) && length(avail(e[[3]],opt)) && !(fn(e[[3]]) %in% c("if","function"))) vars <<- c(vars, as.character(e[[2]])); for (k in K(e)) walk(k) } }
    walk(bd)
    rec <- function(e, rest) { if (!is.call(e)) return(invisible())
      if (fn(e)=="if" ) { c1 <- e[[2]]; P <- avail(c1,opt); byvar <- length(vars) && any(all.vars(c1) %in% vars)
        if (length(P) || byvar) { s <- isTRUE(sgn(c1,opt,vars)); mb <- if (s) (if (length(e)>3) e[[4]] else NULL) else e[[3]]
          other <- if (s) e[[3]] else (if (length(e)>3) e[[4]] else NULL)
          k <- kind(mb); sh <- if (is.null(mb)) "skip" else if (kind(mb)!="silent") "-" else { m <- calls(mb); if (is.null(other)) "early" else "alternative" }
          # code after a guard that returns: positive guard with return() and later stop()/warning
          later <- if (s && is.null(mb) && any(calls(other) %in% c("return"))) { kk <- kind(rest); kk } else ""
          vis <- if (n %in% exps) "exported" else if (n %in% s3) "s3" else if (n %in% c(".onLoad",".onAttach",".onUnload")) "hook" else "internal"
          cat("G",p,n,vis,paste(P,collapse="|"),k,sh,later,if(s)"pos" else "neg",gsub("[\t\n]"," ",short(c1,120)),gsub("[\t\n]"," ",short(mb)),gsub("[\t\n]"," ",short(other)),"\n",sep="\t",file=con) } }
      L <- K(e); for (i in seq_along(L)) { rec(L[[i]], if (fn(e)=="{" && i<length(L)) as.call(c(list(as.name("{")),L[(i+1):length(L)])) else rest) } }
    tryCatch(rec(bd,NULL), error=function(e) cat("ERRF",p,n,conditionMessage(e),"\n",sep="\t",file=con)) }
  cat("P",p,nf,length(opt),length(nm),"\n",sep="\t",file=con) }
close(con)

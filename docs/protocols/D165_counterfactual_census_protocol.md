# Protocol: what functions return when an optional package is missing (D165)

Written on 2026-12-30 after development on 400 packages (the last of the order below) and before any other package was run. The development packages enter no result. Known beforehand from earlier parts of the study or from a pilot: `tmle` (development set), `datawizard`, `mldr`, `microbenchmark`, `TaxicabCA`, `raster`, `move2`, `datamods`, `wsyn`, `ncvreg`, `optimx`, `sjlabelled`, `LambertW`, `estimatr`, `SpaDES.tools`, `rust`, `mosaicCore`. Results are also given without them.

## Questions
- **C1.** In how many packages of CRAN does a function return something else, without saying so, if an optional package is absent? What kind of difference is it?
- **C2.** How often does such a difference reach users through *another* package, which does not name the optional package among its requirements?
- **C3.** How well does the procedure recognise differences of known kind, and do its findings hold if the package is really absent?

## Population
All packages of the CRAN snapshot of 15 October 2024 with a binary build (20,804), without the base and recommended packages of R. Order: SHA-256 of "D165" and the name. The last 400 are the development set. The census covers the other 20,404. If it is not complete after 36 hours, the completed part of the order is the sample.
Scripts: the examples of the help pages with the code marked `\donttest` and without `\dontrun`, at most 20 help pages per package in alphabetical order, one at a time in a fresh fork, seed 1, without network, 60 seconds per run.

## Procedure (`experiments/census/ablate.R`)
1. Record. Each expression runs once while every question of R about an installed package is recorded (`requireNamespace`, `loadNamespace`, `require`, `library`, `find.package`, `system.file`, `isNamespaceLoaded`, `packageVersion`, `::`). A question counts if a function of a package asks it at call time, not while a package is loaded, about a package O that the tested package P does not require directly or indirectly. O is left out if the example itself asks for it or for a package that requires it, and if the asking or the called function belongs to a package that requires O.
2. Test. Up to five expressions per combination of O, called function and asking function. Before the expression runs, the process is forked: F and C run it unchanged, H runs it in a state in which O and all packages that require it are absent for R. All start from the same variables, random numbers and files.
3. Compare. F and H are compared at the value that the called function returns, the value of the expression, the variables that it changed and the printed text. Places where F and C differ are left out.

## Classes (rules in `compare.R`, fixed)
same, opaque (only environments, code or pointers), negligible (numbers within 1e-6), cosmetic (same numbers and words, other class, attribute, spacing or colour), extra, type, value, missing (component, rows, NA or NULL). *Content* = extra, type, value or missing. An error of H alone is *loud*.
- **Level.** A unit has a content difference if the returned value, the value of the expression or a variable has one. If only the printed text has one (another class can print differently, and a print method can compute), the unit is *printed only* and is counted separately, not in the primary shares.
- **Message.** *names*: a new condition or a new line on standard error or output names O in a sentence of at least two more words; *vague*: another new condition or line on standard error; *silent*: neither. New printed lines without the name of O are output, not a message.
- **Purpose.** *availability*: the called function returns a single logical value that flips, or the only difference consists of names or versions of packages, or of a column or component of logical values in an object that lists packages (contains the name of O). *graphic*: the value or the place of the difference belongs to a plot object (ggplot, grob, gtable, trellis, plotly, htmlwidget, recordedplot). *random stream*: numbers differ and the state of the generator after the call differs. *result*: everything else.
- **Severity of a result**: lost (missing), other number (greatest relative difference), other words, other kind or additional content.
- **Documented.** The help page of the called function names O.

## Units and estimates
- Unit: called function and O. A unit is *silently different* if some tested call has a content difference, no error and no message. The strongest class counts.
- *First-party*: the asking function belongs to P. *Inherited*: it belongs to another package.
- Primary: (a) share of packages with at least one first-party unit of purpose *result* that is silently different, among all packages of the population with at least one example that ran; (b) the same for inherited units, among all these packages; (c) distribution of outcomes over first-party units: loud, announced, silent cosmetic, silent content by purpose, no difference.
- Exact 95 % intervals describe the uncertainty for packages like these; the census itself is complete up to the losses, which are reported (not loadable, no example, time limit, broken fork).
- Secondary: by number of suggestions and of reverse dependencies; units that the help page documents; units without the packages known beforehand.

## Validation without a second person
- **Planted faults** (`inject.R`): in the first 3,000 packages of the order one exported function per help page asks for a package that nothing else uses and changes its value in one of 12 known ways or not at all, with a naming message, a vague one or none. Kind, place and message follow from a hash. Reported: detection of content faults, false alarms on unchanged and cosmetic values, agreement of classes and of messages. Only expressions in which the planted function is the called one count.
- **Really absent** (`absent.R`, `judge.R`, no shared code): all units with a silent content difference, at most three expressions each, and a random sample of 300 units without a difference and 150 units with an announced difference (seed 165) are repeated in a library that lacks O and everything that requires it, from the start of the example. `all.equal()` of R decides. Reported: share confirmed, refuted, not decidable, with every reason. A unit that is refuted leaves the primary count; undecidable units are counted separately.
- **Repetition.** The first 1,000 packages run twice; agreement of units is reported.
- **Sensitivity.** Tolerance 1e-3 and 1e-9 instead of 1e-6; without units whose control run was unstable anywhere; only the value that the called function returns.
- These checks are automatic. They show whether the procedure finds what its rules define and whether findings are real differences. They cannot show whether a difference matters to a user, and they do not replace a human rating of importance.

## Not covered
Functions that no example calls; questions asked while a package is loaded; a test whether a directory exists that does not go through the functions above; effects that show only in files or plots; several optional packages absent at once.

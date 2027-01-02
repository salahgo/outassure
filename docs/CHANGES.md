# Changes after protocols had been fixed

The protocols in `docs/protocols/` were written before the data they govern were collected. This file lists every later change, in order, with its reason and effect. Entries are numbered from D140 to D175; missing numbers concern only the text of the article or the documentation of this package; the article refers to D143 A3. *A1, A2, ...* are amendments.
Terms of these notes: *shadow* = placeholder; *flag* = missing-dependency event; *guarded* = monitored incomplete environment; *island* = step certified by the dependency-aware level only; *round* = stage of the study.
The dates come from the development repository, whose history is not part of this package.

## D140 (2026-12-22) Refocus on research takeover; protocol before held-out runs

- **What.** Takeover packages: partial copies that are faithful under edits or flag themselves
  (`src/outassure/`, `proofs/OutputAssurance/Model.lean`). Protocol:
  `docs/protocols/D140_takeover_protocol.md`.
- **Development so far** (louvain partly, vader started, 40 generated programs with seed 1). One design change came from it: both trace
  packages now ship every file opened *or probed* plus bytecode of shipped modules, so that they differ only in the shadows.

## D140 A1 (2026-12-22) Hidden input found by isolation: wagner
- The isolated complete run of `wagner` failed: its harness reads MNIST from an absolute path of this workspace that no
  specification declared. The path is now declared as a data root for this case (`HIDDEN` in `experiments/kit.py`).
- The failed records are kept in `results/failed/wagner_undeclared.jsonl`. TK1 reports the case as repaired, not
  as reconstructed automatically.

## D140 A2 (2026-12-22) Completion loop
- Added after development, descriptive only: a flagged extension run asks the original for the named files and repeats until it is
  served (`complete` stage). Not a hypothesis test.

## D140 A3 (2026-12-22) Stability of outputs: two complete runs are not enough
- **Observation (post hoc, outcome-dependent).** On `airbench` (GPU training) unflagged runs of all three package kinds differ
  from the complete run in outputs that two complete runs agreed on: rows shadow 4, bare 6, pinned 7 of 35. By the wording of
  H1 this is a counterexample. Complete runs of other versions with identical seeds disagree among themselves in the same
  two outputs (6 of 16 versions agree, the others do not), so the outputs are not a function of the state.
- **Test of the explanation.** Six more complete runs of each affected version (`h-74e145d`, `h-a017c41`, `h-1b8f794`).
  If they always return the same value, the explanation is wrong and H1 is refuted.
- **Changed rule, all cases and package kinds.** An output of an experiment is compared only if no two complete runs with
  the same seed disagree in it at *any* version of the case (before: at the version in question).
- **Reporting.** The paper gives the counts under the original rule next to the amended ones.

## D140 A4 (2026-12-22) wagner dropped for compute, before any package result
- One complete run of `wagner` took 82 minutes; the design needs at least 12. Only one complete run finished; no package of
  this case was run. It is excluded from TK1-TK8 and reported as an exclusion for compute. Its hidden input (A1) is still reported.

## D140 A5 (2026-12-22) Monitor defect found by a held-out case; all shadow runs repeated
- **Finding.** In `causality` (held out), 93 extension runs of shadow packages failed without a flag although the complete run reads
  dropped files. The harness reaches the data through a symbolic link that it creates in `/tmp`; the kernel refused the read, but
  the monitor counted only refusals whose path string lies below the package. H2 was refuted as implemented. The
  same gap could have hidden a swallowed refusal, which would violate H1; none was observed.
- **Repair.** Every refused access is a flag unless its path lies in the read-only base image or a device directory.
- **Tests.** Regression test; the generator gets an eleventh operation (read through a temporary link, error swallowed).
- **Reruns.** All shadow runs of all cases (records of the first monitor stay in `runs/`, marked by the absence of
  `"monitor": 2`); stage files of the first monitor are moved to `results/monitor1/`; the generated programs are repeated with a
  new seed, 140002. Complete, bare and pinned runs do not use the monitor and are kept.
- The paper reports the defect, how it was found, and both sets of numbers for generated programs.

## D140 A6 (2026-12-22) Baseline defect: pinned packages pruned nothing
- **Finding.** Package sizes showed pinned = complete. Libraries that read entry points open the metadata of *every* installed
  distribution, so the rule "a distribution is in use if one of its files was read" kept all of them. The 100 % service of the
  pinned baseline so far is therefore the complete project's, not the baseline's.
- **Repair.** Reads of `*.dist-info`/`*.egg-info` do not count as use. The intended definition ("pin what is imported") is unchanged.
- **Reruns.** All pinned runs of all cases. Earlier pinned records stay in `runs/`; stage files are regenerated. This favours
  neither method knowingly: it can only lower the baseline's service, so both states are kept in the record.

## D140 A7 (2026-12-22) Post hoc variant: shadows on the pinned file set
- After seeing that pinned packages serve more edits than traced ones but give no guarantee, a fourth package `guarded` is added: the
  pinned file set plus the metadata of all installed distributions, with shadows for everything else. By Theorem 1 it is
  safe; its service is an empirical question. Exploratory: designed after held-out results, no hypothesis attached. Same stages and rules.

## D140 A8 (2026-12-22) casco: archived and container results differ because of directory order
- 41 of 199 outputs of `avg10` differ from the archive (39 by rounding, 2 materially). Test: same inputs and container, temporary directory on
  tmpfs or ext4 (`experiments/listing_order.py`, `results/listing_order.json`). Each file system reproduces one result. The
  published notebook averages in `os.listdir` order. Listing order is added to the metadata assumption of the paper.

## D141 (2026-12-22) Second round: fresh R corpus, unshippable files, function-level inheritance, completion theorem
- Protocol `docs/protocols/D141_second_corpus_protocol.md`, committed before the first held-out article.
- Corrects a statement of round 1 ("ship everything" suffices in all 14 cases): four repositories have no licence.
- Pilot (`v087i09`) exposed two harness faults: a copy of the package pulled in by a dependency, and a race in the dependency table. Both fixed; pilot rows regenerated.

## D141 A1 (2026-12-22) Network failures are not exclusions
- After about 90 articles the journal's site refused connections; 209 articles were logged with a connection error. They are not exclusions under the
  protocol and are processed again, one request at a time (list: `results/jss/network_failures.json`). No article had been run beyond enrolment.

## D141 A2 (2026-12-22) Naming files behind links
- TK10, `camara/analysis`: the loop stopped after one of 46 files because a refused path below a temporary link was matched to a file by its name's ending, which was
  ambiguous. The trace now records the symbolic links a program creates, and a flag names the file behind the link. Which runs are flagged does not change. TK10 is repeated for all cases.

## D142 (2026-12-22) Third round: certified prefix, optimality, CRAN-wide study
- Protocol `docs/protocols/D142_certified_prefix_and_cran_protocol.md`, committed before the CRAN sample is installed.
- The pilot's first attempt ran on an empty library after an aborted installation; its rows were deleted and the pilot repeated.

## D142 A1 (2026-12-22) Line-buffered output, before the CRAN sample is run
- First TK13 run: 0 wrong lines in 308 flagged runs, but only 1 % of the lines certified. R buffers standard output in blocks when it writes to a pipe, so lines printed before a refusal
  reach the system call after it. Runs now use `stdbuf -oL`. The first result is reported. The CRAN runs had not started.

## D142 A2 (2026-12-22) Certified bytes: wrong stream measured
- The explanation in A1 was wrong. The parser took the first pipe any process wrote to as standard output; for R that is a pipeline of its start-up script. Now the stream is the one the traced process
  itself has as descriptor 1. Error direction: too few bytes certified, never too many. TK13 is repeated; the CRAN runs had not started. `stdbuf` is kept, since block buffering would also delay lines.

## D142 A3 (2026-12-22) "Silent" needs a second condition
- The pre-specified definition (normal exit, different stable output) counts 67 examples in 18 packages. Reading them shows that some print a notice that a package is missing. The primary
  estimate is reported as specified under the name *incomplete without error*; a post hoc, mechanical count of those **without any notice** is added (`experiments/cran/notices.py`) and only that is called silent.

## D143 (2026-12-22) Fourth round: certified islands
- Protocol `docs/protocols/D143_certified_islands_protocol.md`; code frozen in this commit, before packages 401-800 are installed.

## D143 A1 (2026-12-22) H10 refuted by the first test; repaired; new test sample
- **Result of the frozen version** on packages 401-800: 8 of 181 scripts with output, in 2 of 48 packages (`packager` 7, `terra` 1), had a wrong certified step. H10 is refuted for that version
  (`results/islands/test_v1.jsonl`). It certified 26.7 % of the lines (prefix 10.7 %).
- **Cause.** Files written by an exposed step to the temporary directory; only reads in the working directory were tracked, and only opens.
- **Repair.** Every access to files a script can write counts, with four named exceptions (see `islands.locate`). On both used samples: 0 wrong of 474 scripts, 21 % and 37 % certified.
- **New test.** Packages 801-1200 of the same order, untouched; code frozen in this commit; same hypothesis H10 and measures. Both tests are reported.
- Also noted: one control example of the second sample counts as different because of a printed run time (`bmstdr`); it stays in the count and is mentioned.

## D143 A2 (2026-12-22) Second test also refutes H10; last repair and last test
- **Result** of the version frozen in A1 on packages 801-1200: 4 of 212 scripts, in 2 of 63 packages (`crossmap` 3, `wcde` 1), had a wrong certified step (`test2_v2.jsonl`); certified 38.0 %, prefix 17.8 %.
- **Causes.** (1) An absent package registers methods for a generic that a shipped package calls internally. (2) `library(tidyverse)` attaches packages by code, which its declared dependencies do not say.
- **Repair.** Both are derived from shipped metadata: what shipped packages export is tainted if they can reach a generic for which an absent package has methods; attaching a package counts as attaching its imports.
- **Final test.** Packages 1201-1600, untouched, code frozen in this commit. No further repair will be followed by another test in this study: the paper reports the three tests as they are.

## D143 A3 (2026-12-22) Change before the final test has data
- While packages 1201-1600 were being downloaded and before any of them was run, one rule was sharpened: the absent packages an exposed step tried to load are read off the trace (R opens their shipped
  namespace metadata first) instead of assuming all absent packages. On the three used samples: 0 wrong of 686 scripts; 27 / 19 / 28 % certified (A2 rule: 23 / 13 / 20 %; prefix 15 / 11 / 18 %).
- This commit is the frozen version for the final test. A2's statement stands: no further test follows.

## D144 (2026-12-23) Audit, post hoc analyses
- Of 1,811 runs with a refusal, 931 had an empty certified prefix; only the 880 informative runs count as evidence for the observational level.
- Coverage is a mean over packages; the value pooled over lines is reported as well.
- Post hoc analyses: frame variants (`islands/ablation.py`), steps of test 3 (`islands/audit.py`), cost (`islands/cost.py`), guards in scripts without a notice (`cran/guards.py`). The strict frame variant is not presented as a corrected method.
- The bootstrap for `prefix_share` in `cran/analyse.py` iterated over a set, so its interval changed in the third digit from run to run. It is now sorted. Older files: `results/cran/preD144/`.

## D145 (2026-12-23) Boundary of the guarantee; second denominator
- Placeholders keep name, kind, size and modification time, not permission bits. A program that prints a permission bit of a missing file differs without a refusal. The article states this condition, and a test documents it.
- Incorrect certificates are also reported relative to scripts and packages that received certificates beyond the prefix: 8 of 53 (2 of 11 packages), 4 of 100 (2 of 18), 1 of 70 (1 of 16). Post hoc, from unchanged records.

## D146 (2026-12-23) Release
- Work directory from one variable; containers run as the calling user; new `cran/check.py`, which repeats six recorded packages from the download on. In records, names of images, modules and local directories were replaced by the public ones; nothing else was changed.
- `verify.py` compares every figure file and fails on a difference; an earlier version compared some figures only and did not fail. Dependencies are pinned completely.

## D149 (2026-12-23) Re-analysis for version 1.1.0 (retrospective; no earlier record changed)
- **Causes corrected.** The frozen analyses were repeated on the recorded runs. In 12 of 13 scripts with a false certificate the frame contained the changed location and the analysis missed a read; only `wcde` lacked a change in the frame. The earlier explanation, that all failures violated the frame assumption, was wrong.
- **Prefixes.** `example()` echoes source code. Of 880 nonempty certified prefixes only 156 contain other output. 50 of the 926 step scripts contain code that `example()` skips.
- **Selection.** The default installation was run for the 12,347 eligible scripts that had not been selected: no error, three differences, none due to a missing package.
- **Yield.** Correct and false lines are reported separately; an unchanged step is a benchmark for correct coverage, not a limit for a method that errs.
- **Proofs.** `Transcript.lean`: optimality for whole transcripts, any environments without the true answer, and adaptive choice; permanent abstention.
- **Behaviour documented.** The analysis abstains for good after an unbounded effect; overwriting does not restore a tainted variable; the runner evaluates delayed values. 18 controlled scripts record this, including two known false certificates.

## D150 (2026-12-23) Second pass (retrospective; no earlier record changed)
- Five more controlled scripts. Two of them receive a false certificate, as expected from reading the code: a mutable object that is changed under one name and read under another, and a step that ends the interpreter in the reference execution only. The implementation detects neither; such scripts are outside its supported use.
- Kinds of altered output (`islands/audit150.py`): 139 scripts print a part of the reference output, 3 differ in numbers only, 33 in other text, 1 in a running time. A first rule had taken the unit "secs" that `move2` loses for a running time; it was corrected.
- Results without the exclusion of unstable lines, overlap of dependencies between samples, accounting of all monitored runs.

## D152 (2026-12-24) Runner check and scoring sensitivity for version 1.2.0 (retrospective; no earlier record changed)
- Rules written before the runs. The results of the three tests, their records and criteria stay as they are.
- **Runner.** The step runner looks up variables and so forces delayed values. Of 925 scripts that can be paired, 918 agree with a runner without inspection in output, errors and refused steps, in both environments. The other seven print dates, clock or running times, addresses or names of temporary files. The uninspected runs were made one or two days later;
  with step-runner executions of the same day, a comparison added after the first evaluation, 916 agree, and one further script has a simulation that varies between identical runs. Ordinary `Rscript` runs print the same lines in 910 scripts. A constructed script does change under inspection.
- **Accounting.** Certified lines without a stable reference had been counted as correct: 2, 0 and 12 lines in tests 1 to 3. If a step is credited only when all its lines are comparable and equal, the final test has a coverage of 24.6 % and a gain of 14.1 points (7.2-21.6). With eight reference executions for every script the numbers of scripts with a false certificate are the same.
- **Rules on sample D.** Strict print rule: 15.9 %, gain in 4 packages, no false certificate; analysis of test 3: 26.6 %, 16 packages, one false certificate.
- **Defect of the recorder, all versions.** File calls with a relative path that the trace does not annotate with the working directory (`unlink`, `rename`, `mkdir`, ...) were dropped. Found in `HH`, `latex.array`: `file.remove("tmp3.tex")` was certified directly after an affected step that writes this file. With file calls that have a relative path recorded, this is the only step in 926 scripts whose status changes; its output was equal.
- **Records.** Of a printed line with a carriage return only the part before it had been compared. Comparing whole lines changes no verdict.

## D153 (2026-12-24) Origin of the gain, scripts written against the rules, comparison with flowR, for version 1.2.0 (retrospective; no earlier record changed)
- The results were known from trial runs when the definitions were written down; the analyses were then repeated with these definitions.
- **Origin of the gain.** In the final test, 12.1 of the 15.3 points lie in scripts whose output is unaltered in a default installation, 3.0 in scripts that fail there and 0.2 in scripts with altered output. In 58 of the 70 scripts with a gain, missing content is read only while the package under test is attached.
- **What a user can conclude.** Of 443 scripts of the three tests that end normally by default, 106 (24 %) have altered output. Of the 197 in which every line that the monitored run prints is certified, 11 do (5.6 %); in 10 of them the printed lines are right and the complete run prints further lines in a step on which the analysis abstains. A first count (2 of 187) had used the output of the complete run, which a user does not have; it is not used.
- **Scripts written against the rules.** 20 of 22 receive a false certificate, among them ordinary R code. The script of Fig. 1 with `sessionInfo()` as last line does too.
- **flowR as bound on reads.** Coverage 18.4, 27.3 and 23.2 % on samples B to D, false certificates for 12, 12 and 2 scripts; the frozen versions had 26.7, 38.0 and 26.6 % and 8, 4 and 1. In no single test is the difference in coverage significant. Of the 22 scripts written against our rules, 7 receive a false certificate.
- **Monitor corrected.** Refusals below any path that begins with `/lib` were ignored, also for a project in `/library`. Only the library directories of the image are ignored now. No recorded result is affected.
- **Text corrected.** The reference environment lacks at least one suggested or required package for 51 of 1,478 packages. Exports of a missing package are part of the frame only if the step names the package together with `library` or `require`. Methods are S3 methods.

## D154 (2026-12-24) Partial recovery, lines a user receives, incomplete environments, for version 1.3.0 (retrospective; no earlier record changed)
- The definitions were written down before the computations. All numbers come from the recorded runs; they were recomputed with separate code.
- **Partial recovery.** The groups of D153 use the default run, whereas certificates compare the monitored with the complete run. The monitored output differs in 120, 82 and 84 scripts of tests 1 to 3. In 6, 9 and 20 of them some output from the first refused step on is unchanged (1.1, 3.2 and 5.3 points of coverage). The frozen versions certify part of it in 3, 4 and 5 scripts, the strict rule in 0, 1 and 2, the flowR-based rule in 3, 3 and 5. Of the 3, 3 and 7 scripts that end normally by default, 1, 2 and 0 gained.
- **Lines a user receives.** Coverage counts lines of the complete run. In the final test the monitored runs print 13,179 lines; 4,756 lie in certified steps, and 3,363 of these in the one step with a false certificate, which prints 15 lines in the complete run. Mean over packages: 48 % certified, 0.2 % falsely.
- **Falsely certified steps of tests 1 and 2.** 32 of 36 stop with an error in the monitored run only and print nothing; the complete run prints in 26 of them. The other 4, in 4 scripts of test 1, show no error, like the one of test 3.
- **Incomplete environments.** 16 of the 51 packages are among the 327 with requesting scripts, 8 have altered output, 5 without a message; 1, 5 and 3 are in tests 1 to 3. Without them altered output occurs in 4.1 % and without a message in 2.2 % of the packages, and the final test has a coverage of 25.0 % and a gain of 14.6 points (7.4-22.8). The numbers of false certificates do not change.
- **Interval corrected.** The interval for the 11 altered among 197 scripts treated scripts as independent. With resampled packages it is 2.1-11.2 %.
- **Statement of the article corrected.** The slices of flowR cover only some of the mechanisms of D153: the flowR-based rule fails on 7 of the 20 scripts on which the rules of the study fail.
- **`make cran-check`.** If a download fails, the command now stops with a message. Before, it went on with an incomplete library and reported differences that come from the missing packages. No recorded result is affected.

## D155 (2026-12-25) Study of replication scripts of published articles, kinds of silent changes, for version 1.4.0
- **Why.** Prevalence and certificates had been measured on documentation examples only. The protocol was written before any run: all 301 articles of the *Journal of Statistical Software*, volumes 88 to 112, at most three R scripts each, the same environments, comparison and outcomes as for CRAN, and the step analysis of test 3 without any change as a fourth test, to be reported whatever its result.
- *A1, before any run.* Packages that a script installs, or loads through a variable, count as named; a container gets four processors and 8 GB; the whole private copy of the material counts as working directory in the step analysis.
- *A2, before any result was looked at.* Fourteen parallel jobs overloaded the machine, because some scripts start one process per processor. The study went on with eight jobs. A later run that reached the limit was to be repeated once; none did. Some of the 53 articles lost to the limit in the first reference execution might have finished on an idle machine.
- *A3, retrospective.* The 110 altered CRAN scripts without a message were classified by R's parser and, for 19 scripts, by hand: 73 scripts of 12 packages are examples that roxygen2 skips (`@examplesIf`), 20 of 15 packages have another guard that skips code, one (`wsyn`) computes something else, 15 of 8 packages contain no guard and a function of the package behaves differently, and one prints a running time. The article no longer presents its opening example as typical.
- **Replication scripts, results.** 272 articles have an R script; 103 articles with 124 scripts are eligible (61 need a package that the snapshot does not serve, 55 stop with an error in the reference environment, 53 reach the time limit). 39 articles request optional content. In 9 (8.7 %) the default run stops with an error, which always names the missing package. In 8 (7.8 %) it ends normally with altered output, in 7 without a message; 2 cannot be assessed. All 84 scripts without a request print the same by default. A refusal was recorded for all 40 scripts with a request.
- *A4, retrospective, after the altered outputs had been read.* In four of the eight articles only the list of loaded packages of `sessionInfo()` differs, in one the width of a table of running times. In three (`stringi`, `calculus`, `oem`) `microbenchmark` leaves out the column `cld`, which it computes with the suggested package `multcomp`.
- *A5, retrospective, written before the count.* Tables printed by `microbenchmark` occur in the PDF files of these three articles only (300 of 301 files searched). Those of `oem` have the column, those of `stringi` and `calculus` do not. The reason is not observed.
- **Fourth test.** 38 of the 40 scripts with a request print something. Certified share of lines 21.0 % for the completed steps before the first refusal and 37.9 % for all certified steps, a gain of 16.9 points (9.9-24.5). The hypothesis is refuted again: 4 scripts have a false certificate, each for the last step `sessionInfo()`. The analysis has no location for the list of loaded packages; the scripts of D153, written before this test, had shown this. The flowR-based rule covers 53.5 %, 15.6 points more (5.6-26.2), and fails on 6 scripts in the same way; the strict rule covers 21.6 % without a false certificate.
- 10.1 of the 16.9 points come from scripts that fail or change by default, unlike on CRAN. In 16 of 17 scripts with changed output some later output is unchanged; part of it was certified in 9.
- *A6, retrospective.* If a step is credited only when all its lines are stable and equal in eight reference executions, as in D152, the share is 31.9 % against 20.2 %; 47 of 3,636 certified lines cannot be assessed.
- The analysis was not changed after this test.

## D156 (2026-12-26) Counts, excluded articles and sensitivity of the fourth test, for version 1.4.1 (retrospective; no earlier record changed)
- **Altered CRAN packages.** The planned count is 67 of 1,478 (4.5 %; scripts with a request and controls). Without the control `bmstdr`, which differs only in a running time, it is 66 (4.5 %), 35 of them without a message. All recorded default runs, with the 12,347 of D149, give 70 (4.7 %); the three more are running times (`peakRAM`, `idem`) and a random forest that varies by itself (`PPforest`).
- **Excluded articles.** The classes 61, 53 and 55 (named package not served, time limit, error) are assigned in this order and are not observed causes. In 59 excluded articles some script reached the time limit; in 3 of the 61 all did. Names found by the parser may include strings that are no package; 15 eligible articles name an unavailable one, too.
- **Fourth test on parts of its population.** Without the articles of D141: 31 scripts, coverage 41.1 % against 22.5 %, gain 18.6 points (10.3-27.9), 4 false certificates. Without articles that lack a suggested package: 23 scripts, 35.8 % against 19.1 %, gain 16.6 (8.1-27.1), 1 false certificate. Without the steps that call `sessionInfo()`: 36.6 % against 21.3 %, gain 15.3 (8.4-22.9), none. The last is a diagnosis, not a result of a corrected analysis; the four false certificates stay in the main result.

## D157 (2026-12-26) Causes, isolation, cost, a missing primary estimate, for version 1.5.0 (protocol written before the runs; no earlier record changed)
- **Errors corrected.** (1) The protocol of the CRAN study names two primary estimates; only the share of packages had been reported. The share of altered examples, averaged over packages, is 1.1 % (0.7-1.5), 0.6 % (0.3-0.9) without a message. It equals the expected share of packages with a change if one example is run; with 3, 5 and 10 examples it is 2.0, 2.7 and 3.6 %, with up to 20 the published 4.5 %. (2) Directories of placeholders had other modification times than the originals. `package.build` restores them now. (3) The cost had been measured with the complete installation, so it was the cost of tracing alone.
- **Causes.** All 175 altered CRAN scripts with a request change again when repeated, and restoring packages brings the reference output back in all of them: one suggested package suffices in 140, several are needed in 35. The same holds for seven of the eight articles; `multcomp` alone restores the lost column. The change of `TRES` (v099i12), a table of running times, came and went by chance.
- **Isolation.** The full library had been visible in the containers under another path. Repeated without it, and with the original times of directories, all 1,503 requesting CRAN scripts and 39 of 40 replication scripts have the same outcome and refusals (exception: v099i12).
- **Cost.** 39 scripts, relative to an ordinary run in the default installation: tracing 1.14, placeholders 1.01, both 1.18, step by step 1.21 (medians).
- **Two rules together.** Certifying only what both the analysis and the flowR-based rule certify removes the false certificates of test 3, but seven of eight in test 1 and all four on the replication scripts remain.
- Four requesting scripts that end normally by default end with an error when a placeholder refuses to be read.

## D158 (2026-12-27) Harmed scripts, restoration by category, for version 1.5.0 (retrospective; no earlier record changed)
- **Harmed scripts** (failing or altered by default, comparable) that gain certified output without a detected false certificate: 5 of 123, 6 of 90 and 7 of 83 in tests 1 to 3, 8 of 17 among the replication scripts. In test 3 none of the 34 scripts with altered output and a normal exit is among them.
- **Restoration.** Of the 175 scripts, exactly one single package restores the output in 123, each of several does in 16, one script was compared with a reference of the same day (amendment A1 of D157), and 35 need several packages together. No smallest set was searched, and a package that suffices need not be the only cause.
- **Checks for errors miss most changes.** In 52 of the 67 packages with altered output no example ends with an error; in 25 of the 36 without a message.
- Added: protocol of D157, `environment.json`, `columns.json` with the column `cld` in all four articles, among them v091i04, whose whole output cannot be compared.

## D160–D161 (2026-12-27) Reporting and record checks for version 1.5.0

- Use the recorded difference flags for the retrospective benchmark across all held-out tests. Retain the exact-text benchmark separately. This reduces the estimated fraction of the available coverage gain recovered in the last CRAN test. Frozen decisions are unchanged.
- Check selected estimates independently against the individual records, including paired addition and removal of dependencies. Regenerate the overview from step decisions and distinguish the two benchmarks in the figure documentation.

## D163 (2026-12-29) Checks from raw outputs and repairs before version 1.5.0 (no record or estimate changed)
- **Recomputed from the raw outputs, with separate code.** The status and the number of requests of 14,855 CRAN runs, 2,153 default and monitored comparisons, the 12,347 later default runs of D149 and the step verdicts of the 926 CRAN scripts. No difference from the records.
- **Repaired.** `jss/enrol.py` could not start in an empty work directory, which also stopped the study of replication scripts. `islands/island_study.py` ended with an error if no script requested missing content. The runs of the CRAN sample and of the replication scripts do not start after a failed download; before, a lost package made scripts fail. The library of the study was complete: the 77 packages that it lacks are served as source code only.
- **Added.** The package versions of the Python environments (`experiments/projects/environments/`).
- **Removed.** A figure that the article does not use (`fig_outcomes`), and references to notes that are not part of this package.

## D164 (2026-12-29) Corrections after an independent evaluation, for version 2.0.0
- **Errors in version 1.5.0.** (1) `optimx::optimx` was counted as announced because a row of its table of results has the name of the missing package; 37 packages, not 36, have altered output without a message. A line that only names the package must now contain two more words; no other verdict changes. (2) `move2::mt_stack` was in the wrong class of silent changes. (3) `ncvreg::local_mfdr` differs only in numbers, too. (4) 23 runs with placeholders, not 12, would have counted as wrong under the first comparison rule. (5) The 95th percentiles of the cost were order statistics; interpolated they are 1.72 and 1.73. (6) `wagner` had been dropped without a word in the article. Older files: `results/cran/preD164/`.
- **Monitor, version 2.** Two ways to read a placeholder without a recorded refusal were found: `chmod` on a placeholder in a writable project, and a link in a system directory that everyone can write to, such as `/dev/shm`. Both now count as refusals. An empty trace certifies nothing. `experiments/attack164.py` holds 43 programs that try to evade the monitor; none receives a false certificate. Four attributes that placeholders do not reproduce remain (`KNOWN`).
- **No earlier result changes.** All 2,153 monitored CRAN runs, 40 monitored runs of replication scripts and 714 monitored runs of 20 R projects were repeated with version 2. Status and refusals are those recorded. The output of 82 runs of R projects differs; all come from scripts whose complete runs differ among themselves as well. One run first stopped with an error on a busy machine and succeeded when repeated (`results/audit164/projects/v102i05_first_attempt.jsonl`). The stored traces of 2,826 runs of R projects, 13,904 runs of Python projects and 11,766 step runs contain no refusal that version 1 ignored by mistake.

## D165 (2026-12-30) Census of functions, for version 2.0.0 (protocol before the runs)
- Counterfactual execution of the examples of 20,404 packages; protocol `D165_counterfactual_census_protocol.md`. Development on 400 other packages.
- *A1, after the silent results of the first 10,179 packages had been read, before the others.* The analysis did not follow the protocol for functions that report whether a package is installed; calls that the example skipped had counted as changed; colour codes count as graphic; a change of sign is a kind of its own; packages with a silent difference ran again with six controls. Results by the protocol as written, by the amended rules and for the unread half are in `results/census/halves.json` and `summary_main.json`.
- *A2, after the repetition with the package really absent.* A finding counts only if that repetition confirms it. Objects that are unstable in one part are judged by component. Packages that announce the absence elsewhere do not count as silent.
- *A3, after the confirmed units had been read.* A strict count leaves out measured times and differences that lie only in the expression of the example. Both counts are reported.
- *A4.* An independent count found 23 units that were attributed to a dependency although the package under test asks as well. Corrected; the numbers of confirmed results do not change.
- *A5, when the cause of each refutation was examined.* The second program (`absent.R`) had traced functions in their namespace only and so missed what they return when the example calls them directly. All 1,483 cells were repeated. Where the value of the function was not captured, "same" now counts as undecided. First verdicts: `results/census/preA5/`.
- *A6.* The second program compared with `all.equal()`, for which packages register methods of their own; the one of `ape` looks only at trees. These methods are now removed before comparing. Verdicts before: `results/census/preA6/`.
- *A7, when units without a difference were examined that the second program judged otherwise.* The first program did not hide a package from `packageVersion()` and `packageDescription()`. It could miss changes, not invent them. 793 packages that could be affected were repeated; records before: `results/census/preA7/`. Still not recorded: code that reads the library directory itself, and questions by `packageDescription()` that only a dependency asks. `attachment::find_remotes` now exceeds the time limit (72 units without a difference lost).
- *A8.* A truth value in a component named after the optional package, and a component that holds a version, report what is installed and are not results. Two packages less.
- *A9.* `popular.py`: how many packages remain affected for a user who has the most required packages. Added after the results were known.
- *Effect of A5 to A8 together, as of 30 December.* Confirmed silent results 79 units in 52 packages (before: 76 in 51) of their own, 129 in 64 (before: 128 in 64) inherited. Refuted: 16 of 227 decidable findings (before: 22 of 229). `experiments/census/test_absent.py` and `test_hide.py` fail with the old programs. D168 replaces these numbers.

## D166 (2026-12-30) Stable installations, for version 2.0.0 (protocol before the runs)
- Theorems `stable_output`, `open_prefix`, `open_tight`, `asked_mem`, `grow_least`, `grow_stops` and `least_output` (`proofs/OutputAssurance/Stable.lean`); algorithm and command `outassure.stable`.
- *A1, after 836 of 14,500 scripts.* Many scripts ask for packages that the package under test does not suggest. The complete installation is no reference for them, so the output is also compared after adding all suggested packages to the stable installation.

## D168 (2027-01-01) Review before the release of version 2.0.0
An independent review of the archive and the article found the following; all points were checked; those below were corrected before the release. Limits that remain are in the README and in the article. Former records: `results/census/preD168/`, `results/stable/preD168/`.
- **Command `outassure.stable`.** It had called a script stable if a package was looked up in only one of several libraries. Any failed lookup of a package that no library holds is now an open question. Lookups outside the libraries of the session, libraries that are listed, and runs that differ give no certificate. `experiments/census/test_stable.py` holds 16 scripts with known dependence.
- **Six controls.** The 46 packages that A7 had added to the run with six controls had run with one, because the number depended on the name of the run. All 227 packages with a silent difference were repeated with six; 3,002 of 3,003 comparisons of an expression and a package completed all six, the other counts as not tested. Each record has the number (`controls`).
- **Strict count.** It now needs evidence of the second program for the value that the named function returned; the evidence for the expression is not enough. 58 units in 45 packages (own) and 101 in 52 (inherited). Broad count: 78 in 52 and 129 in 64. Refuted: 14 of 224 decidable findings.
- **Search for earlier messages.** The program shared variables with the examples and broke in four cases. It now keeps its state local; all searches were repeated, none finds a further message.
- **Labels of content.** Lost names are text and not numbers; fitted models and tests have their own row; changed lengths of unknown type are "other object".
- **Scan of guards.** The 400 development packages are left out, and every observed guard counts as reached: 283 of 1,640 functions.
- **Stable installations.** 215 examples and 2 replication scripts that looked up only names outside the library of the study had counted as stable. They are given separately; none of them failed or changed.
- **Planned sensitivity analyses**, left out before, are in `results/census/secondary.json`.
- **Proofs.** `open_tight_all`: one program serves for all larger installations, as the article says.
- **Package.** Keys, addresses and home directories in recorded output are masked. `experiments/census/replay.py` runs all steps of the census in their order; the former check repeated only the first part.

## D169 (2027-01-01) Second review before the release of version 2.0.0
- **Command `outassure.stable`.** It compared paths as text, so a lookup through a symbolic link to a library went unnoticed. Libraries are now recognised by device and inode. Further gaps found by own tests: a directory opened without `O_DIRECTORY` (as by `tar`) did not count as listed; names that are not absolute paths could make the parser loop. `test_stable.py` runs 34 scripts with known dependence under two paths of the library, and shows one documented limit.
- **Alarm.** 594 of the 598 examples that failed or changed by default had looked up an absent name; the number 595 includes one that lists the library. Both are in `results/stable/summary.json`.
- **Denominator.** Shares of outcomes refer to units (package, function, optional package), not to calls.
- **Sensitivity.** A unit is left out if a control was unstable in any of its expressions (46 and 66 packages before confirmation, not 48 and 68). "Returned value only" counts as confirmed only if the second program saw the returned value change (52 inherited packages, not 54).
- **Repetition.** `STABLE_RESULTS` names another directory for the results of `stable.py` and `superset.py`; `make stable-check` repeats six packages. `replay.py` also compares purpose, content, place and the evidence for the returned value.

## D170 (2027-01-01) Third review before the release of version 2.0.0
- **Command `outassure.stable` rewritten.** An empty directory with the name of a package, or an existing link to a package that is not installed, still led to false certificates. The command had compared the text of paths. It now reconstructs after the run where every path led, counts only complete installations as packages, collects what the run did to links and directories before it judges, and abstains in doubt.
- **Random tests.** `fuzz_stable.py` (`make stable-fuzz`) draws libraries and lookups, installs the package and compares. In 14,468 of 32,000 cases the output changed; the new version certified none of them, the former one 8,421 (`results/stable/fuzz.json`).
- **Default runs judged again** with the new command (`results/stable/default_*.jsonl`): it agrees with the experiment for 11,081 of the 11,083 scripts that are stable by default, and gives no verdict for the other two. Two kinds of names had counted as open questions by mistake: `docopt`, which the R image holds in a second library (1 example), and `.renv-sandbox`, which no package can be called (19 examples). `stable_summary.py` leaves them out: 11,015 examples looked up no absent package.
- **`make stable-check`** tells exact agreement, known variation, variation seen now and unexplained differences apart, per comparison. The reason given before for a difference in `pkgcache::ppm_snapshots` was not established.
- **Public texts.** Units, cohorts and the limits of the command as in the article.

## D171 (2027-01-01) Fourth review before the release of version 2.0.0
- **Names left at the end.** 19 examples in which only `.renv-sandbox` was left had counted as open. 3,099 examples (before: 3,080) end without a question about an absent package, 156 with a name outside the library of the study.
- **Command.** Three more false certificates: a package with the name `translations`, which R itself looks for when it starts and which was exempt everywhere; a link that a script uses and then replaces; a damaged package in another library. Corrected, with permanent tests. Random tests now draw these cases, too; they found a fourth, a replaced link in the middle of a path. Reported run: seed 2028, `results/stable/fuzz.json`; the former command is in `history/command_before_D170/`.
- **Default runs judged again:** 11,080 of the 11,083 scripts that are stable by default have a certificate, 3 no verdict.
- **`make stable-check`** no longer excuses a difference of the default installation by a repetition of the final one.

## D173 (2027-01-02) Review of the article after version 2.0.0, for version 2.1.0
The records of the runs of version 2.0.0 are unchanged. New analyses of them, and new runs, led to a correction of the main number.
- **Error in the description of version 2.0.0.** The article and the README said that objects of 35 packages lose their coordinate reference system or carry another description of it if `sf` is missing for `sp`. The descriptions came from the first program, which hides a package from a running process after `sp` has been loaded with `sf` present. In a library without `sf` the reference system is there in most cases, in another notation. `match.R` and `match.py` now compare the values stored by the second program with the comparator of the first, place by place (`results/census/match.json`); `crs.R` and `crs.py` let GDAL decide whether two notations are the same system. 68 of the 159 strict units (32 packages) are another notation of the same system, 5 units (4 packages) lose it. (D174 settled the rule.)
- **Main number.** 91 units in 64 packages (own 56 in 44, inherited 35 in 22, two packages in both). The former number, 95 packages, stays in the records (`strict` in `match.json`). `variants.py` gives the number under other rules (`variants.json`).
- **Ordinary checks** (`ordinary.py`, `ordinary_summary.py`): the help page of every strict unit, of the unconfirmed ones and of the 300 units without a difference, in the complete and the reduced library; the tests of the packages with a strict unit.
- **All missing packages at once** (`batch.py`): the same final set as by the algorithm in 3,248 of 3,255 examples and all 44 replication scripts, with fewer runs.
- **Tracer** (`neutral.py`): 300 examples without the tracer, the same lines and exit status.
- **Records only** (`review.py`): stages by origin, keys, limits of pages and expressions, samples of the second program, scripts by what they look up.
- **Comparator.** `test_compare.R` states its rules at the edges. `all.equal` scales by the elements that differ and not by the whole vector, as the article had said.
- **Proof.** `grow_stops_outside`: names that cannot be installed are passed over, and the number of runs is at most one more than the number of packages that can be added.
- **Confidence intervals** of the census are no longer reported, since nothing was sampled.

## D174 (2027-01-02) Second round of the review, for version 2.1.0
- **Same saved state for every changed result** (see D175 for its limits)**.** In the run without the package the earlier expressions of an example also run without it, so the input of a call can differ. `crossed.R` and `crossed.py` store the state before the call in the complete library and restore it in new processes of both libraries. The rules were written down before the runs. 86 of 91 units show exactly the change of the first program; for 5 the state cannot be restored from a file (`results/census/crossed.json`), and these show the identical change in the run from the beginning.
- **The two units whose changes differed in place.** `colorist::map_single` receives a raster that has already lost its reference system. `PearsonDS::pearsonMSC` receives data that the example simulates with `gsl`; without it they differ by a relative 1e-10, which moves the parameters of a distribution with a nearly flat likelihood. From the same state both show the change of the first program. Without them 89 units in the same 64 packages would remain.
- **One rule for coordinate reference systems.** Two notations are the same system if and only if GDAL calls them equal. Where `sp` stores the full description beside the short text, this is compared. A second rule (equal parameters after removing some) was dropped before recomputing. `quadmesh::quadmesh` counts as changed for this reason: GDAL does not equate a null shift to WGS84 with the datum WGS84.
- **`make census-check`** now covers these steps for seven packages, from the download.

## D175 (2027-01-02) Review of version 2.1.0 before its release
No outcome of a unit changed.
- **Restored state, not fixed input.** `crossed.R` restores variables, random state and attached packages before the expression. Arguments that the expression computes, private state of packages and clocks are not fixed. A unit has one record per tested expression (140 for 91 units), and the best outcome counts. Of the five inconclusive units, four give another value in the complete library as well, and in one the call fails.
- **Help pages.** The detector counts new signs only. `ordinary_removed.jsonl` records lines that disappear: two of the 39 units without a new sign lose a notice.
- **Scripts by lookups.** The table of default runs used "lists the library in any round". It now uses the default run; one failing example moves to the row of absent names.
- **Paths.** `ordinary_summary.py` and `review.py` read results of stable installations from `STABLE_RESULTS`; the batch policy has its own summary, `batch_summary.py`.
- **Tracer.** `neutral.jsonl` holds the comparison per script: 300 of 300 without a difference in exit status or stable lines, 294 with six identical outputs.
- **Least extension** means the least one with no open query. It need not be the least one with constant output.

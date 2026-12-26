# Reproducing the study

All commands run from the root of this package. Downloads, libraries and raw traces go to `work/`; set `OUTASSURE_WORK=/some/large/disk` to put them elsewhere. Containers run without network unless they install packages.

## 1. Numbers, tables and figures
`make verify`. `experiments/verify.py` recomputes the summaries of the CRAN samples (`cran/analyse.py`, `cran/pool.py`), the study of projects (`analyse.py --skip-inherit`), the numbers (`macros.py`) and tables and figures (`figures.py`), and compares them with `paper/`. Figures are compared byte by byte.
Other versions of matplotlib, fonttools or pillow than those in `requirements.txt` can write other bytes for the same figure; `--data-only` leaves the figures out. The checked files are never changed. `make checksums` compares all files with `SHA256SUMS`.

`summary.json` also holds the results of `analyse.py` without `--skip-inherit`. This part reads the third-party projects, see 9.

## 2. Proofs
`make proofs` downloads Lean 4.35.0 and a compiled Mathlib (`v4.35.0`), builds the development and fails if a reported theorem depends on an axiom other than `propext`, `Classical.choice` and `Quot.sound`.

| Article | Lean |
|---|---|
| Theorem 1 | `Model.flagged_iff`, `Model.run_eq_of_agree`, `Model.faithful_or_flagged` |
| Theorem 2 | `Model.certified_prefix`, `Model.certified_all` (`Prefix.lean`) |
| Theorem 3, Corollary 1 | `Model.optimal_transcript`, `Model.claim_limit`, `Model.adaptive` (`Transcript.lean`); `Model.prefix_optimal`, `Model.clearing_needs_all` are weaker earlier forms |
| Theorem 4 | `Model.islands` (`Dependence.lean`), `Model.analysis_sound` (`Hierarchy.lean`) |
| Theorem 5 | `Model.mono`, `Model.prefix_always` (`Hierarchy.lean`), `Model.absorbing` (`Transcript.lean`); the recovery example is `Model.recovery` |
| Theorem 6, Theorem 7 | `Model.metadata_necessary`; `Model.firstRefused_eq`, `Model.complete_sound`, `Model.complete_total` |
| not in the article | `Model.universal_frame`, `Model.edit_shadow`, `Model.flag_unavoidable`, `Model.inheritance_sound` |

## 3. Method on generated programs
`make images` (once), then `make sample-check`. `make limits-check` runs small scripts that show where certificates fail. The article uses 500 programs: `python experiments/generated.py 500 140002 out.jsonl`.

## 4. Six CRAN packages from download to certificate
`make cran-check`. The packages come from all four samples. They include `wsyn` (Fig. 1 of the article) and `pkgcache` (the incorrect certificate of the final test). The script compares outcomes, refusals, altered lines and certified lines with the records. Totals of lines are not compared where complete runs differ among
themselves, for example because a package prints progress and times. Other sampled packages can be given: `python experiments/cran/check.py PACKAGE...`.

## 5. Complete CRAN samples and R projects
| Sample | Arguments | Records | Dependency-aware level |
|---|---|---|---|
| A | (none) | `results/cran/` | development; `results/islands/dev_v3.jsonl` |
| B | `--skip 400` | `results/cran/skip400/` | test 1: `test_v1.jsonl`, code `history/dependence_analysis_test1.py`; final version: `test_v3.jsonl` |
| C | `--skip 800` | `results/cran/skip800/` | test 2: `test2_v2.jsonl`, code `history/dependence_analysis_test2.py`; final version: `test2_v3.jsonl` |
| D | `--skip 1200` | `results/cran/skip1200/` | test 3: `test3.jsonl`, code `src/outassure/islands.py` |

Move the recorded files of a sample away first; the scripts continue existing files. Then
```bash
python experiments/cran/study.py frame   --skip 1200
python experiments/cran/study.py install --skip 1200     # about 8 GB for all four samples
python experiments/cran/study.py run     --skip 1200     # hours
python experiments/cran/analyse.py skip1200
python experiments/cran/notices.py skip1200
python experiments/islands/island_study.py results/cran/skip1200/rows.jsonl new.jsonl
```
The packages come from a dated snapshot of CRAN (15 October 2024), so the versions are fixed as long as the snapshot is served.

R projects (Journal of Statistical Software): `frame.py`, `enrol.py 20`, `run.py`, `analyse.py`, `salvage.py` in `experiments/jss/`, in this order. The journal's site limits request rates, so enrolment takes many hours.

## 6. Retrospective analyses of version 1.1.0
`results/audit149/` holds their records. They need the runs of all four samples in the work directory: `cran/unscreened.py` (default runs of scripts that had not been selected), `islands/prefix149.py`, `jss/prefix149.py` (prefixes without echo), `islands/audit149.py` (correct and false lines, alternative rules, frozen versions of tests 1 and 2), `islands/audit150.py` (kinds of altered output, unfiltered comparison, overlap), `islands/witness.py`
(causes of failures). `islands/boundary.py` (controlled scripts) needs only the R image.

## 7. Retrospective analyses of versions 1.2.0 and 1.3.0
`results/audit152/`, `results/audit153/` and, for version 1.3.0, `results/audit154/` hold their records. Most need the work directory of all four samples and the R image. Run in this order, in `experiments/islands/`:

| Script | What it does | Result |
|---|---|---|
| `runner_check.py` | runs the scripts without inspection of variables (`bare_runner.R`) and as ordinary `Rscript` runs, and completes eight reference executions of the step runner; 14,816 runs, about half an hour on 18 threads | work directory |
| `dropped152.py` | one monitored run per script in which file calls with a relative path are recorded too; compares both recorders | `dropped.json` |
| `runner152.py` | evaluates the runs: comparison of runners, accounting of certified lines, strict coverage, rules on the same scripts | `summary.json`, `rows.jsonl` |
| `delayed152.py` | a script whose output changes under inspection; needs only the image | `delayed.json` |
| `origin153.py` | per script: refused, certified, printing and differing steps, from the recorded runs; `macros.py` computes the origin of the gain and the numbers on covered scripts from it | `steps.jsonl` |
| `adversarial153.py --write` | scripts written against the rules; needs only the image, and the library of the study or of `make cran-check` for its last case | `adversarial.json` |
| `flowr153.py`, then `flowr153.py --against` | the static slices of flowR 2.17.23 as bound on reads, on the samples and on the scripts of `adversarial153.py`; uses the public image of flowR (0.7 GB), about ten minutes | `flowr.jsonl`, `flowr_against.json` |
| `strict154.py` | steps certified by the strict rule, and the falsely certified steps of the three tests with their errors, from the recorded runs | `strict.jsonl`, `false_steps.json` |
| `../recovery.py` | partial recovery, printed lines in certified steps, results without incomplete environments; needs only the records and is part of `make verify` | `summary.json` |
| `idioms153.py` | counts constructs in the R scripts of the screened JSS articles; needs the downloads of `experiments/jss/enrol.py` | `idioms.json` |

Dates printed by some scripts differ between runs of different days, so counts of agreeing scripts can differ slightly.

## 8. Replication scripts of published articles (version 1.4.0)
All articles of the *Journal of Statistical Software*, volumes 88 to 112. The replication material belongs to its authors and is not included; the scripts download it from the journal, at most one request every four seconds. In `experiments/articles/`, in this order:

| Command | What it does | Result in `results/articles/` |
|---|---|---|
| `python collect.py` | downloads and unpacks the material of the articles in `results/jss/frame.jsonl` | `collected.jsonl` |
| `python prepare.py` | selects the scripts and finds the packages they name with R's parser (`scan.R`) | `scripts.jsonl` |
| `python study155.py install` | library of these packages, what they suggest and what they require; about 10 GB | work directory |
| `python study155.py run --jobs 8` | reference, default and monitored runs; hours | `rows.jsonl` |
| `python study155.py steps --jobs 8` | the step analysis of test 3, unchanged, on the scripts that request optional content; hours | `steps.jsonl` |
| `python flowr155.py` | the flowR-based rule on the same scripts | `flowr.jsonl` |
| `python false155.py` | the false certificates, all steps that call `sessionInfo()`, and certified lines that can be assessed; needs the recorded step runs in the work directory | `false.json` |
| `python kinds155.py` | what differs in the altered outputs, and which package the errors name; needs the recorded outputs in the work directory | `kinds.json` |
| `python cld155.py` | downloads the PDF files of the articles and looks for tables printed by `microbenchmark` | `cld.json` |
| `python summary155.py` | all numbers of this study from the records; part of `make verify` | `summary.json` |

`experiments/cran/guards155.py` counts the guards in the altered CRAN scripts without a message; `results/cran/guards155_manual.json` holds the classification by hand of the scripts in which the parser finds none.

## 9. What cannot be repeated from this package
The runs of the Python projects (`run.py`, `restricted.py`, `fine_inherit.py`, `overhead.py`, `hazards.py`, `listing_order.py`, `reprozip_check.py`) need the projects at up to 40 versions each, their data and interpreters, and for some a graphics processor. They are not included, because several projects have no licence
that permits redistribution. The package contains the sources and commits (`experiments/projects/*/case.yaml`), the adapters, the scripts and the records of every run. These scripts are provided for inspection.

## What was tested
Steps 1 to 4 and `make limits-check` were run from a fresh copy of this package, step 1 also in a clean container. Of step 7, `origin153.py`, `strict154.py`, `adversarial153.py`, `flowr153.py` and `idioms153.py` were repeated from a copy with the work directory of the study. The rest of steps 5 to 7 was run for the study but not repeated for the release.

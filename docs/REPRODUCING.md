# Reproducing the study

All commands run from the root of this package. Downloads, libraries and raw traces go to `work/`; set `OUTASSURE_WORK=/some/large/disk` to put them elsewhere. Containers run without network unless they install packages.

## A. Census of functions and stable installations (version 2.1.0)
Three levels:

| Level | Command | What it shows |
|---|---|---|
| Records | `make verify` | the evaluation follows from the recorded runs |
| Replay of seven packages | `make census-check` | all steps from the download to the final verdict, with six controls, the package really absent, the same place of the change and the restored state, give the recorded units and verdicts |
| Complete census | `python experiments/census/replay.py --all` | everything again; results in the work directory, to be compared with `results/census/` |

`replay.py` is the recipe: it runs the commands of the study in their order, and `replay.py --list --all` prints them. Each can be run by hand from `experiments/census/` with `PYTHONPATH` set to `src`, `CENSUS_WORK` to a work directory and `CENSUS_RESULTS` to a directory for the results. The complete census needs 90 GB for the library, 20 GB for the rest and about 12 hours on 24 threads. We did not run `--all` as a whole;
the study ran the same commands one by one, and the repetitions A5, A7 and D168 of `CHANGES.md` in further arms (`amend7.py` merges A7). Results can differ in units whose examples depend on time, chance or the load of the machine; a second run of the first 1,000 packages agreed in 247 of 254 units.

`make stable-check` repeats the experiment on stable installations for six packages and compares with the records. To repeat all of it, make the reference runs of sections 5 and 8 below first. Finished scripts are skipped, and the package contains the finished records: **set `STABLE_RESULTS` to a new directory**, otherwise nothing runs. Runs are also kept in `OUTASSURE_WORK` and used again: for independent runs this has to be a new directory, too; with the old one only the evaluation is repeated. Then, in `experiments/census/`:

| Command | What it does | Time |
|---|---|---|
| `python stable.py cran` and `python stable.py articles` | least stable installations of all scripts | 3 hours |
| `python superset.py cran` and `python superset.py articles` | all suggested packages added | 1 hour |
| `python counter.py cran` and `python counter.py articles` | repeated runs of scripts that differ | 10 min |
| `python default_check.py cran` and `python default_check.py articles` | default runs judged by the command `stable` | 1 hour |
| `python stable_summary.py` | summary in `STABLE_RESULTS`, to be compared with `results/stable/summary.json` | 1 min |

The analyses of D173 to D175 need the library of the complete census. After `replay.py --all` the library is in `OUTASSURE_WORK/census-full` and the results are in `OUTASSURE_WORK/census-full/results`: set `CENSUS_WORK` and `CENSUS_RESULTS` to these two directories, and `STABLE_RESULTS` to the directory of your own runs of `stable.py`. All programs below read and write only there. Without these variables they use the records of this package, and finished runs are skipped. In `experiments/census/`, in this order:

| Command | What it does | Time |
|---|---|---|
| `python match.py run`, `python crs.py`, `python match.py store` | place of every change in both programs, meaning of reference systems | 5 min |
| `python crossed.py run` | every changed result from the same saved state, with the package really absent | 5 min |
| `python ordinary.py examples`, `python ordinary.py removed`, `python ordinary.py tests`, `python ordinary_summary.py` | help pages and tests of packages in both libraries | 1 hour |
| `python batch.py cran`, `python batch.py articles`, `python batch_summary.py` | all missing packages at once (needs the runs of `stable.py`) | 10 min |
| `python neutral.py` | examples without the tracer | 10 min |
| `python variants.py`, `python review.py` | the main number under other rules, further counts; from the records | 1 min |

The theorems of the article are `Model.stable_output` and `Model.open_prefix` (Theorem 1), `Model.open_tight_all` (Theorem 2), `Model.grow_least`, `Model.grow_stops_outside` and `Model.least_output` (Theorem 3) in `proofs/OutputAssurance/Stable.lean`.

The sections below belong to the earlier parts of the study. "The article" there means the manuscript of versions 1.4 and 1.5.

## 1. Numbers, tables and figures
`make verify`. `experiments/verify.py` recomputes the summaries of the CRAN samples (`cran/analyse.py`, `cran/pool.py`), the study of projects (`analyse.py --skip-inherit`), the numbers (`macros.py`) and tables and figures (`figures.py`), and compares them with `paper/`. Empirical plot files are compared byte by byte.
Other versions of matplotlib, fonttools or pillow than those in `requirements.txt` can write other bytes for the same figure; `--data-only` leaves the figures out. Run in a disposable copy. The verifier temporarily replaces generated files and restores them on normal exit. `make checksums` compares all files with `SHA256SUMS`.

The last command in `make verify`, `python experiments/check_estimates.py`, reads individual records without importing the primary analysis code. It checks prevalence, exact intervals, overlap with failures, coverage and error counts, paired restoration and removal, and timing summaries. It does not estimate a new error rate on unseen packages.

For the overview figure of versions 1.4 and 1.5 run `cd paper/printed_output && pdflatex -halt-on-error figure1.tex` in a disposable copy with TikZ, standalone and newtx installed. Compare `figure1.pdf` visually with `drawn/fig_overview.pdf`. Fig. 1 of the present article is `paper/figure1.tex`. Its values and step sequence come from `numbers.tex`. The binary PDF also depends on the TeX environment.

`summary.json` also holds the results of `analyse.py` without `--skip-inherit`. This part reads the third-party projects, see 10.

## 2. Proofs
`make proofs` downloads Lean 4.35.0 and a compiled Mathlib (`v4.35.0`), builds the development and fails if a reported theorem depends on an axiom other than `propext`, `Classical.choice` and `Quot.sound`. Mathlib and its dependencies come from GitHub; repeat the command if a download breaks off.

| Article | Lean |
|---|---|
| Theorem 1 | `Model.flagged_iff`, `Model.run_eq_of_agree`, `Model.faithful_or_flagged` |
| Theorem 2 | `Model.certified_prefix`, `Model.certified_all` (`Prefix.lean`) |
| Theorem 3, Corollary 1 | `Model.optimal_transcript`, `Model.claim_limit`, `Model.adaptive` (`Transcript.lean`); `Model.prefix_optimal`, `Model.clearing_needs_all` are weaker earlier forms |
| Theorem 4 | `Model.islands` (`Dependence.lean`), `Model.analysis_sound` (`Hierarchy.lean`) |
| Theorem 5 | `Model.mono`, `Model.prefix_always` (`Hierarchy.lean`), `Model.absorbing` (`Transcript.lean`); the recovery example is `Model.recovery` |
| Theorem 6 | `Model.metadata_necessary` |
| not in the article since version 1.5.0 | exact completion: `Model.firstRefused_eq`, `Model.complete_sound`, `Model.complete_total` |
| not in the article | `Model.universal_frame`, `Model.edit_shadow`, `Model.flag_unavoidable`, `Model.inheritance_sound` |

## 3. Method on generated programs
`make images` (once), then `make sample-check`. `make limits-check` runs small scripts that show where certificates fail. The article uses 500 programs: `python experiments/generated.py 500 140002 out.jsonl`.

## 4. Six CRAN packages from download to certificate
`make cran-check`. The packages come from all four samples. They include `wsyn` (Fig. 1 of the article) and `pkgcache` (the incorrect certificate of the final test). The script compares outcomes, refusals, altered lines and certified lines with the records. Totals of lines are not compared where complete runs differ among
themselves, for example because a package prints progress and times. `pkgcache::package_cache` prints random names of temporary files, and a shorter name changes the width of five header lines. If the number of differing lines is not that of the records, the check repeats the script six times and accepts the difference only if these runs differ among themselves. Other sampled packages can be given: `python experiments/cran/check.py PACKAGE...`.

## 5. Complete CRAN samples and R projects
| Sample | Arguments | Records | Dependency-aware level |
|---|---|---|---|
| A | (none) | `results/cran/` | development; `results/islands/dev_v3.jsonl` |
| B | `--skip 400` | `results/cran/skip400/` | test 1: `test_v1.jsonl`, code `history/dependence_analysis_test1.py`; final version: `test_v3.jsonl` |
| C | `--skip 800` | `results/cran/skip800/` | test 2: `test2_v2.jsonl`, code `history/dependence_analysis_test2.py`; final version: `test2_v3.jsonl` |
| D | `--skip 1200` | `results/cran/skip1200/` | test 3: `test3.jsonl`, code `src/outassure/islands.py` |

Move the recorded files of a sample away first; the scripts continue existing files. Repeat `install` until it reports no failed download; `run` refuses to start before. Then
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
All articles of the *Journal of Statistical Software*, volumes 88 to 112. The replication material belongs to its authors and is not included; the scripts download it from the journal, at most one request every four seconds. Repeat `collect.py` and `install` until they report no failure. Move the recorded files away first. In `experiments/articles/`, in this order:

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

## 9. Causes, isolation and cost (version 1.5.0)
Results in `results/audit157/`. The first three need the work directories of the CRAN samples and of the replication scripts.

| Command, in `experiments/` | What it does | Result |
|---|---|---|
| `python cran/cause157.py restore [--corpus articles]` | requesting scripts with altered or unassessable output, repeated default runs and additions and removals with dependencies | `restore*.jsonl` |
| `python cran/cause157.py isolated [--corpus articles]` | default and monitored runs of all requesting scripts in containers that mount nothing but their environment; directories of placeholders with their original times | `isolated*.jsonl` |
| `python cran/cause157.py seeds` | the example of Fig. 1 with seeds 1 to 10 | `seeds.json` |
| `python cran/cause157.py columns --corpus articles` | tables of `microbenchmark` with the column `cld` in the reference, by default, with `multcomp` restored and removed | `columns.json` |
| `python islands/cost157.py` | cost of tracing, placeholders and the step runner; needs an idle machine | `cost.json` |
| `python cran/budget157.py` | second primary estimate, estimates by number of examples, agreement of two rules; from the records, part of `make verify` | `records.json` |

The older `results/islands/cost.json` was measured with the complete installation. It is the cost of tracing only and is no longer used.

## 10. What cannot be repeated from this package
The runs of the Python projects (`run.py`, `restricted.py`, `fine_inherit.py`, `overhead.py`, `hazards.py`, `listing_order.py`, `reprozip_check.py`) need the projects at up to 40 versions each, their data and interpreters, and for some a graphics processor. They are not included, because several projects have no licence
that permits redistribution. The package contains the sources and commits (`experiments/projects/*/case.yaml`), the adapters, the scripts and the records of every run. These scripts are provided for inspection.

## 11. What was tested for version 2.1.0
On 2 January 2027, on Linux with Docker, from a copy of this package outside the development directory and with an empty work directory:

| Command | Result |
|---|---|
| `make checksums`, `make verify`, `pip install .`, `python -m outassure.stable --help` in a new `python:3.12-bookworm` container | pass; all recomputed files identical |
| `make census-check` | the three tests pass; from the download on, 40 of 40 recorded units and 11 of 11 final verdicts of seven packages are the same, as are place and meaning of the change in 11 of 11 units and the outcome from the restored state in 10 of 10. One unit is additional (`ghypernet::nrm_selection`, no difference): its example exceeded the time limit in the study |
| `make stable-check` | 58 scripts of six packages: order and choice of the packages equal the records; one script with known variation differs in the number of lines (`pkgcache::ppm_snapshots`) |
| `make stable-fuzz` | 6,600 random cases, no false certificate |
| `make proofs` | builds; 33 theorems use only standard axioms |

The images were those of the study. `make attack-check`, `sample-check`, `limits-check` and `cran-check` concern code that has not changed since version 2.0.0 and were last run for that version, see below. The complete census was not repeated from this copy.

## 12. What was tested for version 2.0.0
On 1 January 2027, on Linux with Docker, from a copy of this package outside the development directory and with an empty work directory:

| Command | Result |
|---|---|
| `make checksums`, `make verify`, `pip install .`, `python -m outassure.stable --help` in a new `python:3.12-bookworm` container | pass; all recomputed files identical |
| `make census-check` | the three tests pass; from the download on, 26 of 26 recorded units and 7 of 7 final verdicts of five packages are the same. One unit is additional (`ghypernet::nrm_selection`, no difference): its example exceeded the time limit in the study |
| `make stable-check` | 58 scripts of six packages: order and choice of the packages equal the records, and no difference in the number of differing lines is unexplained. numbers of differing lines can vary in two scripts of `pkgcache`; the check reports them separately |
| `make stable-fuzz` | 6,600 random cases, no false certificate. The 32,000 cases of the article: `python experiments/census/fuzz_stable.py --cases 30000 --r-cases 2000 --seed 2028`, for the former command with `--code history/command_before_D170` (this one must fail) |
| `make attack-check` | 43 programs, no false certificate; the 4 known limits behave as documented |
| `make sample-check`, `make limits-check`, `make cran-check` | pass |
| `make proofs` | builds; 32 theorems use only standard axioms |

The images were those of the study; `make images` was last run with cached layers. `replay.py --all`, the complete experiment on stable installations and the runs of earlier versions were not repeated from this copy.

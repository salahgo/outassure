# Records

JSON Lines files hold one object per line. Paths inside records refer to containers (`/tk/...`) or to replaced local directories (`/project`, `/data`).
An empty file means that a Python project has no run of this kind: `continue/` needs a later version, `complete/` a refused read in an experiment whose complete run takes at most 20 seconds.

| Path in `results/` | Content |
|---|---|
| `census/main.jsonl.gz` | census, one line per package: status, examples, `ablations` (see below), losses |
| `census/{planted,repeat,confirm,dev}.jsonl.gz` | the same for planted faults, the second run, the run with six controls, and the development packages (in no result). `controls`: completed control runs. A record keeps at most 4 returned values per function and 6 new lines per channel with 400 characters each |
| `census/units_main.json` | one record per called function and optional package: outcome before confirmation, most severe difference with place, `asker`, `guard`, example and expression |
| `census/final.json` | all units with a silent difference and their final verdict: `confirmed`, `refuted`, `undecided`, `announced elsewhere`; `purpose`, `content`, `own_value`, `declared`, `repetition` (verdict of the second program), `returned` (it saw the difference in the value that the named function returned) |
| `census/validation_*.json`, `census/documented.json`, `census/halves.json` | evaluations of the validation, help pages, halves of the census |
| `census/raw/` | verdicts of the second program (`cells.jsonl`, `judged.tsv`, `judged2.tsv`), syntactic scan (`static.tsv.gz`), order of the packages, declared dependencies, reverse dependencies, licences. A unit can have several cells |
| `census/match.json` | both programs compared place by place, for every unit with a silent difference of a result: what the first program saw (`screening`), what the library without the package shows (`replay`), meaning of reference systems (`system`) |
| `census/crossed.json`, `census/raw/crossed.jsonl` | every changed result from the same saved state before the expression, with the package really absent; one record per tested expression |
| `census/raw/match.jsonl.gz`, `census/raw/crs.tsv.gz` | output of `match.R` and `crs.R`, from which `match.json` is computed |
| `census/variants.json`, `census/review.json` | the main number under other rules; stages, samples, limits and scripts, from the records |
| `census/ordinary_examples.jsonl`, `census/ordinary_removed.jsonl`, `census/ordinary_tests.jsonl`, `census/ordinary.json` | help pages and tests of packages in both libraries |
| `stable/batch_*.jsonl`, `stable/batch.json` | all missing packages added at once |
| `stable/neutral.jsonl`, `stable/neutral.json`, `stable/ecdf.csv` | examples without the tracer; points of the plot |
| `census/popular.json` | strict units that remain if the N most required packages are installed |
| `census/secondary.json` | sensitivity of the rules; packages by number of suggestions and reverse dependencies |
| `census/refuted.json` | findings that the second program refuted, with the reason |
| `census/main7.jsonl.gz` | packages repeated by A7, merged into `main.jsonl.gz` |
| `census/preA5/`, `preA6/`, `preA7/`, `preD168/` | records before the corrections A5, A6, A7 and D168 (`CHANGES.md`) |
| `stable/{cran,articles}.jsonl` | stable installations, one line per script: packages looked up (`open`), `added`, `size` (default, stable, all suggested), `rounds`, `final_differs` (lines that differ from the complete installation), `outside_declared` |
| `stable/counter_*.jsonl`, verdict *varies by itself* | the difference did not persist in six to eight new runs of both installations; its cause was not examined |
| `stable/default_*.jsonl`, `stable/fuzz.json` | default runs judged by the command `stable`; random tests of the command and of its former version |
| `stable/superset_*.jsonl`, `stable/counter_*.jsonl`, `stable/summary.json` | output after adding all suggested packages, examination of apparent counterexamples, summary |
| `audit164/` | runs repeated with version 2 of the monitor, programs that try to evade it |
| `cran/[skipN/]sample.json` | snapshot, size of the frame, sampled packages in order |
| `cran/[skipN/]rows.jsonl` | one line per script: see below |
| `cran/[skipN/]notices.json` | scripts with altered output: lines lost, notices found |
| `cran/[skipN/]summary.json`, `cran/pooled.json` | analyses |
| `licences.csv` | licences of the sampled packages and R projects in the snapshot |
| `cran/guards.json` | count of explicit guards |
| `islands/*.jsonl` | dependency-aware level, one line per script: see below; `ablation.json`, `audit.json`, `cost.json`: post hoc analyses |
| `jss/` | R projects: `frame.jsonl` (articles in random order), `enrol.jsonl` (reasons for exclusion), `runs/`, `rows/`, `summary.json`, `salvage.json` (certified prefixes) |
| `runs/`, `extend/`, `continue/`, `transfer/`, `complete/`, `restricted/` | Python projects: one line per execution (`runs/`), and comparisons by design |
| `generated/`, `reprozip/`, `overhead.json`, `hazards.json`, `listing_order.json`, `fine_inherit.json` | generated programs, comparison with ReproZip, further analyses |
| `audit149/`, `audit152/`, `audit153/`, `audit154/` | retrospective analyses of versions 1.1.0 to 1.3.0 (`REPRODUCING.md`, 6 and 7); `audit153/steps.jsonl`: one line per script; `certified` has one character per step for the version frozen for the test, `reference` and `monitored` are printed lines per step, `refused` and `differs` are step numbers, `early` tells whether a read was refused before the first step, `conditional` counts the certified steps after the first abstention, and `lists_loaded` names those of them that list loaded packages or methods (none); `audit152/rows.jsonl`: one line per script with the comparison of runners (`check`), certified lines by rule (`rules`: issued, `wrong_lines`, `open_lines` that cannot be assessed, `full_lines` in fully checked steps), event prefix (`event`) and differences from a single reference (`raw`); `audit153/flowr.jsonl` and `audit154/strict.jsonl`: certified steps under the flowR-based and the strict rule, in the order of `steps.jsonl`; `audit154/false_steps.json`: each falsely certified step of the three tests with printed lines and errors in both runs; `audit154/summary.json`: partial recovery, printed lines in certified steps, results without incomplete environments and covered scripts, written by `experiments/recovery.py` |
| `articles/` | study of replication scripts (version 1.4.0): `collected.jsonl` (one line per article), `scripts.jsonl` (selected scripts, named packages), `rows.jsonl` (one line per script; fields as in `cran/**/rows.jsonl`, with `missing_named` and `missing_suggests` for packages that the snapshot does not serve, and `notice` for lines that name a missing package), `steps.jsonl` (step analysis, fields as in `audit153/steps.jsonl`, with `strict`, `errors` and `false_steps`), `flowr.jsonl`, `summary.json`; `kinds.json` (per requesting script with altered or unassessable output: the parts of the output whose removal leaves no difference, and the number of tables with the column `cld` in both runs; per failing script: the package that the error names), `cld.json` (tables of `microbenchmark` in the PDF files of the articles), `false.json` (false certificates with the differing lines; steps that call `sessionInfo()`; certified lines that can be assessed) |
| `audit157/` | version 1.5.0: `restore*.jsonl` (per requesting script with altered or unassessable output: `repeats` of the default run, class after `restore` and `remove` of each candidate, `all candidates` for all available suggested packages together; classes are against the recorded reference executions), `isolated*.jsonl` (`recorded` and `isolated` class of default and monitored run, `refused`, `trace_complete`), `seeds.json`, `columns.json`, `cost.json` (medians per script; the single repetitions were not kept), `records.json` |
| `environment.json` | container image, R, host, limits, and the version of every package in the libraries of the CRAN study and of the study of replication scripts |
| `cran/guards155.json`, `cran/guards155_manual.json` | guards in the altered scripts without a message |
| `monitor1/`, `pinned1/`, `failed/`, `cran/preD144/`, `jss/salvage_blockbuffered.json` | superseded or failed records, kept (see `CHANGES.md`) |

## `cran/**/rows.jsonl`
| Field | Meaning |
|---|---|
| `package`, `topic` | package and documented example |
| `complete`, `used` | status of the reference execution; whether the script is eligible |
| `beyond`, `beyond_pkgs` | files read that a default installation lacks, and their packages |
| `control` | eligible script without such reads that was run as a control |
| `missing_suggests` | packages that the package suggests or requires and that could not be installed, so that the reference execution lacks them; not empty for 51 of the 1,478 packages with eligible scripts |
| `wall_s`, `lines` | duration in seconds and printed lines of the reference execution |
| `default`, `guarded` | runs in the default and in the monitored incomplete environment: `status`, `n_flags` (refused reads), `first` (first refused file), `n_differ` (differing stable lines; `null` if the reference varies too much to compare), `certified_lines`, `certified_wrong`, `differ` (examples of differing lines), `stderr` (end of the error stream if the run failed) |

## `islands/*.jsonl`
`steps`, `steps_guarded` (number of steps in the reference and in the monitored run); `early` (a read was refused before the first step; then nothing is certified); `stops_at` (first step with an error in the monitored run, counted from 0; the number of steps if there is none); `refused` (steps with a refused read); `ok` (certified steps); `prefix_steps`; `lines`, `ok_lines`, `prefix_lines`, `same_lines` (printed lines: all, certified, certified by the observational level, in steps that did not change); `wrong`, `n_wrong` (incorrectly certified steps); `judged` (false if the runs have
different numbers of steps). Files `test_v1`, `test2_v2` and `test3` are the three tests; `test` and `test2` are copies of the first two. `dev`, `dev_v2` and `dev_v3` are the development sample A under the three versions of the analysis; `_v2` and `_v3` of the other samples are later versions run on them again.

## Reading the comparisons

Join CRAN rows by package and topic, and article rows by article and script. The main prevalence comparison uses requesting examples and sampled controls. Later default runs in `audit149/unscreened.jsonl` are a sensitivity check. An unassessable comparison stays in the eligible denominator and supplies no evidence of equality.

Step indices start at one. A bit in `certified` refers to a step, not a line. In the held-out table, “no flagged difference” counts all reference lines outside the steps in `differs`. These flags use comparable output and error status. A step without comparable output can therefore contribute to this benchmark. The separate dashed line in the rule comparison and the archived `audit149/yield_rows.jsonl` field `unchanged` require exact text against the first reference run and ignore error status. The two benchmarks need not agree.

In `audit157/restore*.jsonl`, adding a candidate includes its requirements. Removing it also removes optional dependants. The paired check counts a script once when the same candidate restores output and its removal changes output. It excludes same-day-only matches. The fallback field `all candidates` covers all available suggestions, including those outside the individual candidate list. The intervention does not establish a unique cause.

Isolation compares outcome classes and the presence of a refusal. It does not compare every trace event. Timings include container launch, exclude library preparation and trace analysis, and used a separate mount for the full library. Only medians per script and condition survive. Within-script timing variability cannot be reconstructed.

## `census/*.jsonl.gz`, field `ablations`
One tested expression without one optional package. `topic`, `i` and `code` name the expression; `optional` is the package that was hidden; `asked` lists the called function (`entry`), the package and function that asked, and how. `levels` holds one comparison per called function and for the value of the expression, its variables and its output: `class` (same, opaque, negligible, cosmetic, extra, type, value, missing), `path`, `detail`, `rel` (greatest relative difference), `control` (class of the difference between the two unchanged executions). `hidden_error` is the error without the package. `new_conditions`, `new_stderr` and `new_output` are what only the execution without the package said or printed.

# Records

JSON Lines files hold one object per line. Paths inside records refer to containers (`/tk/...`) or to replaced local directories (`/project`, `/data`).
An empty file means that a Python project has no run of this kind: `continue/` needs a later version, `complete/` a refused read in an experiment whose complete run takes at most 20 seconds.

| Path in `results/` | Content |
|---|---|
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
| `articles/` | study of replication scripts (version 1.4.0): `collected.jsonl` (one line per article), `scripts.jsonl` (selected scripts, named packages), `rows.jsonl` (one line per script; fields as in `cran/**/rows.jsonl`, with `missing_named` and `missing_suggests` for packages that the snapshot does not serve, and `notice` for lines that name a missing package), `steps.jsonl` (step analysis, fields as in `audit153/steps.jsonl`, with `strict`, `errors` and `false_steps`), `flowr.jsonl`, `summary.json`; `kinds.json` (per altered script: the parts of the output whose removal leaves no difference, and the number of tables with the column `cld` in both runs; per failing script: the package that the error names), `cld.json` (tables of `microbenchmark` in the PDF files of the articles), `false.json` (false certificates with the differing lines; steps that call `sessionInfo()`; certified lines that can be assessed) |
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

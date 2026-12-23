# Records

JSON Lines files hold one object per line. Paths inside records refer to containers (`/tk/...`) or to replaced local directories (`/project`, `/data`).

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
| `monitor1/`, `pinned1/`, `failed/`, `cran/preD144/`, `jss/salvage_blockbuffered.json` | superseded or failed records, kept (see `CHANGES.md`) |

## `cran/**/rows.jsonl`
| Field | Meaning |
|---|---|
| `package`, `topic` | package and documented example |
| `complete`, `used` | status of the reference execution; whether the script is eligible |
| `beyond`, `beyond_pkgs` | files read that a default installation lacks, and their packages |
| `control` | eligible script without such reads that was run as a control |
| `default`, `guarded` | runs in the default and in the monitored incomplete environment: `status`, `n_flags` (refused reads), `first` (first refused file), `n_differ` (differing stable lines; `null` if the reference varies too much to compare), `certified_lines`, `certified_wrong` |

## `islands/*.jsonl`
`steps`; `refused` (steps with a refused read); `ok` (certified steps); `prefix_steps`; `lines`, `ok_lines`, `prefix_lines`, `same_lines` (printed lines: all, certified, certified by the observational level, in steps that did not change); `wrong`, `n_wrong` (incorrectly certified steps); `judged` (false if the runs have
different numbers of steps). Files `test_v1`, `test2_v2` and `test3` are the three tests; `_v2` and `_v3` of earlier samples are later versions run on them again.

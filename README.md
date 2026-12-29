# outassure: output assurance for research software in incomplete execution environments

Research software is often taken over without some of the packages, files or data of its original environment. It may still run, end normally and print different results. `outassure` answers one question about such a run: **which of its outputs can be certified to equal those of the complete environment?**

This package accompanies the manuscript *Silent output changes from missing dependencies: Prevalence in R software and limits of certification* (S. Gontara). It contains the implementation, machine-checked proofs, protocols, run records and scripts for regenerating the quantitative results. The Lean proofs concern the model. The R step analysis issued false certificates in every held-out test.

## Which result is being checked?

- **Reference** runs include optional dependencies where available.
- **Default** runs omit optional packages. Comparing them with the reference measures the prevalence of changed output.
- **Monitored** runs retain metadata for missing files. A package can appear present and a later read can fail. A certificate concerns this execution only. It cannot establish what the default installation prints or whether a scientific conclusion is correct.

## How it works
1. Every missing file is represented by a *placeholder* with the original name, size and time that refuses to be read. A system-call trace records each refused read.
2. **Observational level.** For deterministic executions satisfying the metadata assumptions below, the output before the first refusal matches the start of the reference output. No method that only observes executions can certify more for every program, unless one of its runs receives the true content of the first refused file.
3. **Dependency-aware level** (R scripts). Later steps that the missing content cannot have influenced are certified as well. This is sound if the reads and writes of the steps are bounded correctly. **For R they often are not, so these certificates can be wrong; see [Limitations](#limitations).**

The article and the code use different names:

| Article | Code and records |
|---|---|
| placeholder; monitored environment | shadow; `guarded` |
| missing package; present package | absent; shipped |
| certified prefix | observational level, `prefix` |
| conditional step certificate | dependency-aware level, island, `ok` |
| affected step | exposed step |
| false certificate | wrong, incorrect |

## Main results
| | |
|---|---|
| CRAN packages with usable examples whose output changed although the script ended normally, when optional packages were absent | 67 of 1,478 (4.5 %) |
| the same without a missing-package message | 36 of 1,478 (2.4 %); in 8 of these packages a function of the package behaves differently, in most others the example skips code |
| altered examples per package, averaged over packages (second planned estimate; also the expected share of packages with a change if one example is run) | 1.1 %, 0.6 % without any notice; the 4.5 % above are for up to 20 examples per package |
| replication scripts of 103 published articles, default run | stops with an error in 9 articles (8.7 %), ends normally with altered output in 8 (7.8 %): in 4 of these only the list of loaded packages differs, in 1 the width of a table of running times, in 3 a column of a table is missing |
| reference traces predicting full coverage under the model | 12,997 of 14,500 examples (90 %), 84 of 124 replication scripts (68 %) |
| requesting CRAN examples harmed in the planned comparison (417 fail, 175 altered with normal exit) and for which the monitor records a refused read | 592 of 592; 911 further scripts have a refused read and unaltered output |
| false certificates for output before the first refusal | 0 in 880 runs with such output; only 156 of these contain program output other than echoed source code |
| certified share of printed lines in the final test, observational / dependency-aware, **mean over packages** | 11 % / 27 % |
| the same, **pooled over all lines** (a few scripts with very long output dominate) | 2 % / 8 % |
| the same, crediting only steps in which every line could be compared and is equal, mean over packages | 10.5 % / 24.6 % |
| the same, without the packages whose complete environment could not be installed completely, mean over packages | 10.5 % / 25.0 % |
| origin of the gain of 15.3 points in the final test, by the run in a default installation | 12.1 in scripts with unaltered output, 3.0 in scripts that fail, 0.2 in scripts that end normally with altered output (1 of these 34 gained, and its certificate is the false one) |
| recovery of correct output next to changed output | in the final test the monitored output of 84 scripts differs from the complete run; 20 of them have unchanged output after the first refusal, and part of it was certified in 5; in all three tests 12 of 35 |
| printed lines of the monitored runs in the final test | 4,756 of 13,179 lie in certified steps, 3,363 of these in the one step with a false certificate; mean over packages 48 % certified, 0.2 % falsely |
| scripts of the three tests that end normally by default | 24 % (106 of 443) have altered output; 5.6 % (11 of 197) if every line that the monitored run prints is certified, 10 of them because further lines are missing |
| scripts with an incorrect dependency-aware certificate in the final test | 1 of 240; 1 of the 70 that gained certificates |
| the same analysis, unchanged, on the 38 replication scripts that request missing content and print something | certified share of lines 21 % / 38 %; incorrect certificates in 4 scripts, each for a final call of `sessionInfo()`; without articles that lack a suggested package 19 % / 36 % and 1 script |

The refusal count for default failures and changes is restricted to scripts that requested missing content. The planned control `bmstdr::Bspatial` printed a different elapsed time by default. Its monitored run matched the compared reference output and recorded no refusal. The estimate of full coverage comes from reference traces. Only sampled controls among non-requesting CRAN examples ran under the monitor.

## Quick start
```bash
python3.12 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
make verify
```
Run `make checksums` on a fresh copy. `make verify` runs the unit tests, regenerates the reported values, tables and empirical plots and independently cross-checks selected estimates from individual records. It does not download software, rerun study subjects or rebuild the Lean proofs. Work in a disposable copy because verification temporarily regenerates files.

For byte-identical plots use the pinned dependencies. With other versions, `python experiments/verify.py --data-only` skips the plot comparison. The TikZ overview has a separate [build procedure](docs/REPRODUCING.md). See the [record guide](docs/DATA.md) for the comparison rules and limitations.

## Reproduction
| Command | What it does | Needs | Time |
|---|---|---|---|
| `make verify` | numbers, tables, figures from the records | Python 3.12 | 1 min |
| `make proofs` | checks the Lean development and its axioms | [elan](https://github.com/leanprover/elan), 5 GB for Mathlib | 10 min or more |
| `make images` | builds the container images | Docker, Linux | 10 min or more |
| `make sample-check` | runs 40 generated programs end to end and compares with an independent evaluator | images | 1 min |
| `make limits-check` | runs the scripts that show known limits, and checks that they behave as recorded | images | 1 min |
| `make cran-check` | downloads six sampled CRAN packages, repeats all their runs and certificates, compares with the records | images, network, 1 GB | 3 min |

[docs/REPRODUCING.md](docs/REPRODUCING.md) explains how to repeat the complete CRAN samples and the study of R projects, and which part cannot be repeated from this package alone.

## Structure
| Path | Content |
|---|---|
| `src/outassure/` | the method: monitor (`record.py`), placeholders (`package.py`), containers (`sandbox.py`), dependency-aware level (`islands.py`, `runner.R`), inheritance and planning; `tracing/` runs the Python projects |
| `proofs/` | Lean 4 development; `Theorems.lean` lists what the article reports |
| `experiments/` | experiments and analyses: `cran/` (samples), `islands/` (dependency-aware level), `articles/` (replication scripts of published articles), `jss/` (R projects), top level (Python projects, generated programs, `verify.py`, `macros.py`, `figures.py`) |
| `experiments/projects/` | sources, versions, licences and adapters of the Python projects; package versions of their environments |
| `results/` | records of all runs, including superseded and failed ones ([docs/DATA.md](docs/DATA.md)) |
| `paper/` | generated numbers, tables and figures |
| `docs/` | reproduction, data dictionary, protocols, changes after protocols were fixed |
| `history/` | versions of the dependency-aware analysis evaluated in tests 1 and 2 |
| `docker/`, `tests/` | container images; unit tests |

## Limitations
- The dependency-aware level can be wrong: its premises failed for some scripts in each of four tests, mostly because a read was missed. Use the observational level where a guarantee is needed.
- Certificates presuppose a deterministic program that does not inspect attributes of missing files other than name, kind, size and time. Permission bits, resolved paths and sizes of directories are not reproduced; times of directories are since version 1.5.0.
- **The dependency-aware level is unsound for R, and ordinary code can defeat it without any sign.** 20 of 22 scripts written against its rules receive a false certificate (`experiments/islands/adversarial153.py`, `make limits-check`). After a package was refused, do not trust a certificate for a step that
  - lists loaded or attached packages, for example `sessionInfo()` as last line, or asks for registered methods;
  - uses a formula, expression, connection or function that was stored earlier, or calls a function of the script by its name in a string;
  - calls a function that a missing package would have masked, if the package was attached by a variable, as in `for (p in pkgs) library(p, character.only = TRUE)`;
  - depends on options, on a state inside a package, on a present package that is attached only in the complete environment, or on S4 methods of the missing package;
  - prints an object of a class that the script never shows, reads a mutable object under another name, or follows a step that ends the interpreter in the complete environment only (`results/audit149/boundary.json`).

  The list is not complete. The CRAN samples contain no certified step that lists loaded packages, so their error rates do not cover such code; in the replication scripts all four incorrect certificates are of this kind.
- The dependency-aware level was tested on documentation examples and replication scripts and for missing packages only, not for missing data files. Whether its certificates help people who take over software was not studied.
- For 51 of the 1,478 CRAN packages the complete environment lacks a suggested or required package that could not be installed; "complete" means as complete as the installation.
- A step on which the analysis abstains can have printed output in the complete environment even if it prints nothing here.
- A program that prints the resolved path of a missing package prints another path without a refusal, because placeholders are mounted in another directory. Do not mount a project below the system directories listed as `BASE_IMAGE` in `src/outassure/record.py`: refusals there are ignored.
- The step runner inspects variables and thereby forces delayed values, which can change later output. No effect was found on 925 scripts, but a constructed script does change (`results/audit152/delayed.json`). Certificates concern executions under this runner.
- `experiments/islands/island_study.py` records file calls only if the trace shows an absolute path or the working directory. Calls such as `unlink` and `rename` with a relative path are missed, so a step that depends on them can be certified wrongly. With calls that have a relative path recorded, 1 step in 926 scripts changes its status; its output was equal. The recorder is left as it was in the three tests, so that they can be repeated.
- Output that child processes or compiled code write directly is not captured by the step runner.
- This is the software of a study. There is no command for arbitrary scripts; `experiments/islands/island_study.py` shows how a script is run, classified and judged.
- The proofs cover the definitions, not this code.
- Linux only. Run as an ordinary user: `root` ignores permission bits, which disables placeholders.

## Citation and licence
See [CITATION.cff](CITATION.cff). Archive: https://doi.org/10.5281/zenodo.25579604. The code, proofs and records are released under the [MIT licence](LICENSE). Third-party software is not included; see [THIRD_PARTY.md](THIRD_PARTY.md) for its licences and for excerpts of its output in the records.

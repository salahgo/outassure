# outassure: output assurance for research software in incomplete execution environments

Research software is often taken over without some of the packages, files or data of its original environment. It may still run, end normally and print different results. `outassure` answers one question about such a run: **which of its outputs can be certified to equal those of the complete environment?**

This package accompanies the article *Certifying Research Software Outputs with Missing Dependencies* (S. Gontara). It contains the implementation, machine-checked proofs, protocols, the records of all runs, and scripts that recompute every number, table and figure.

## How it works
1. Every missing file is represented by a *placeholder* with the original name, size and time that refuses to be read. A system-call trace records each refused read.
2. **Observational level.** Everything printed before the first refused read is certified. No method that only observes executions can soundly certify more.
3. **Dependency-aware level** (R scripts). Later steps that the missing content cannot have influenced are certified as well. This is sound if the reads and writes of the steps are bounded correctly.

## Main results
| | |
|---|---|
| CRAN packages with usable examples whose output changed although the script ended normally, when optional packages were absent | 67 of 1,478 (4.5 %) |
| the same without any notice | 36 of 1,478 (2.4 %) |
| false certificates for output before the first refusal | 0 in 880 runs with such output; only 156 of these contain program output other than echoed source code |
| certified share of printed lines in the final test, observational / dependency-aware, **mean over packages** | 11 % / 27 % |
| the same, **pooled over all lines** (a few scripts with very long output dominate) | 2 % / 8 % |
| scripts with an incorrect dependency-aware certificate in the final test | 1 of 240; 1 of the 70 that gained certificates |

## Quick start
```bash
python3.12 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
make verify
```
`make verify` runs the unit tests, recomputes all numbers, tables and figures of the article from the recorded runs, and fails if any number, table, summary or figure file differs. Figures are compared byte by byte, which needs the versions in `requirements.txt`; with others use `python experiments/verify.py --data-only`. `make checksums` checks all files of the package. It takes about a minute and needs no container.

## Reproduction
| Command | What it does | Needs | Time |
|---|---|---|---|
| `make verify` | numbers, tables, figures from the records | Python 3.12 | 1 min |
| `make proofs` | checks the Lean development and its axioms | [elan](https://github.com/leanprover/elan), 5 GB for Mathlib | 10 min or more |
| `make images` | builds the container images | Docker, Linux | 10 min or more |
| `make sample-check` | runs 40 generated programs end to end and compares with an independent evaluator | images | 1 min |
| `make cran-check` | downloads six sampled CRAN packages, repeats all their runs and certificates, compares with the records | images, network, 1 GB | 3 min |

[docs/REPRODUCING.md](docs/REPRODUCING.md) explains how to repeat the complete CRAN samples and the study of R projects, and which part cannot be repeated from this package alone.

## Structure
| Path | Content |
|---|---|
| `src/outassure/` | the method: monitor (`record.py`), placeholders (`package.py`), containers (`sandbox.py`), dependency-aware level (`islands.py`, `runner.R`), inheritance and planning; `tracing/` runs the Python projects |
| `proofs/` | Lean 4 development; `Theorems.lean` lists what the article reports |
| `experiments/` | experiments and analyses: `cran/` (samples), `islands/` (dependency-aware level), `jss/` (R projects), top level (Python projects, generated programs, `verify.py`, `macros.py`, `figures.py`) |
| `experiments/projects/` | sources, versions, licences and adapters of the Python projects |
| `results/` | records of all runs, including superseded and failed ones ([docs/DATA.md](docs/DATA.md)) |
| `paper/` | generated numbers, tables and figures |
| `docs/` | reproduction, data dictionary, protocols, changes after protocols were fixed |
| `history/` | versions of the dependency-aware analysis evaluated in tests 1 and 2 |
| `docker/`, `tests/` | container images; unit tests |

## Limitations
- The dependency-aware level can be wrong: its premises failed for some scripts in each of three tests, mostly because a read was missed. Use the observational level where a guarantee is needed.
- Certificates presuppose a deterministic program that does not inspect attributes of missing files other than name, kind, size and time. Permission bits are not reproduced.
- Known cases in which the dependency-aware level issues a false certificate without noticing: an object of a class that the script never shows, a mutable object that is changed under one name and read under another, and a step that ends the interpreter in the complete environment only. Scripts with these patterns are outside the supported use (`results/audit149/boundary.json`).
- The proofs cover the definitions, not this code.
- Linux only. Run as an ordinary user: `root` ignores permission bits, which disables placeholders.

## Citation and licence
See [CITATION.cff](CITATION.cff). Archive: https://doi.org/10.5281/zenodo.25579604. The code, proofs and records are released under the [MIT licence](LICENSE). Third-party software is not included; see [THIRD_PARTY.md](THIRD_PARTY.md) for its licences and for excerpts of its output in the records.

# outassure: does a result depend on packages that are not installed?

R packages declare some dependencies as optional. Code asks whether such a package is installed and does something else if it is not. `outassure` answers two questions about this:

1. **What do functions return when an optional package is missing, and do they say so?** A census of 20,404 CRAN packages by *counterfactual execution*: an expression that asks for an optional package runs in copies of one process, and the package is hidden from one copy. Every finding is then checked in a library from which the package is absent.
2. **Does the output of my script depend on a package that I do not have?** A run that looks up no absent package has the output of every larger installation. Otherwise the tool names the package to install next; repeating this leads to the least extension of the libraries in which the script looks up no absent package. Both statements are proved in Lean 4 for a model of installations. The command is a tested prototype that reads the trace of a run; no theorem covers this step.

This package accompanies the manuscript *Optional dependencies and output stability in R* (S. Gontara). It contains the implementation, proofs, protocols, the records of all runs, and scripts that regenerate the quantitative results.

## Check your own script
Linux, Python 3.12 or later, `strace` and your own R are enough.
```bash
pip install .
python -m outassure.stable analysis.R        # analysis.R: your script
```
```
not stable: looked up but not installed: pbkrtest
```
Install the first package of the list and run the command again. `stable` means that the trace shows no lookup of a package that is not installed. In the model no additional package can then change the output. In practice the script must be deterministic, its other inputs must stay the same, and a package that no library holds yet must only add its own directory. `--repeat` runs the script twice and compares standard output, exit status, verdict and the packages looked up; if they differ, the verdict is undecided. Agreement does not prove that it is deterministic.

`not stable` means that there is no certificate. The output need not change: a script can ask for a package and ignore the answer.

| Exit status | Verdict |
|---|---|
| 0 | stable |
| 1 | not stable: packages were looked up that are not installed |
| 2 | undecided: the script lists or changes a library, looks for packages outside the libraries of the session or only where they are not installed, the place of a path is unclear, or two runs differ |
| 3 | no trace |

The script runs normally, with all its effects. If it stops with an error, the verdict concerns the run up to this point.

## Main results
Census: a unit is a called function together with an optional package. *Own*: the package under test asks for it. *Inherited*: one of its dependencies does.

| | Own | Inherited |
|---|---|---|
| units tested (package, function, optional package) | 3,405 | 3,431 |
| stops with an error | 1,988 (58 %) | 569 (17 %) |
| no difference | 823 (24 %) | 2,266 (66 %) |
| other content, announced | 228 (6.7 %) | 102 (3.0 %) |
| other content, silent, confirmed | 192 (5.6 %) | 158 (4.6 %) |
| packages with a silent difference of a *result*, confirmed | 52 | 64 |
| of these in the returned value, no times | 45 | 52 |
| **of these more than another notation of the same coordinate system** | **44** | **22** |

- Examples reach only 17 % of the 1,640 functions in which a syntactic scan finds a silent guard, so most such functions remain untested.
- Validation: 10,388 of 10,409 planted changes of content were found (99.8 %), 42 of 9,743 unchanged or cosmetically changed values were reported as changed. A finding counts only if a second program confirms it in a library from which the package is really absent. That program refuted 14 of 224 decidable findings.
- **91 combinations of a function and a missing package, in 64 of 18,213 packages (0.35 %), silently return a changed result in an example.** Version 2.0.0 gave 95 packages; in 32 of them some value only holds another notation of the same coordinate reference system (CHANGES, D173 and D174).
- For 39 of the 91 combinations, the whole help page shows no error, no new line on standard error and no change in stable printed lines when the package is missing. Lines that disappear do not count; in two of these cases a notice is lost.
- Adding all missing packages of a run at once, instead of the first only, gives the same installation in 3,248 of 3,255 examples.
- These checks are automatic. Two programs agree on each confirmed difference under the stated rules. This does not show that the difference matters to somebody.

Stable installations:

| | Examples of 1,478 CRAN packages | Replication scripts of 103 articles |
|---|---|---|
| scripts | 14,500 | 124 |
| stable in the default installation | 11,015 (76 %) | 68 (55 %) |
| looked up only names outside the library of the study | 196 | 2 |
| list the library (outside the model) | 34 | 10 |
| scripts to which the algorithm added packages (without those that list the library) | 3,255 | 44 |
| median of packages added there (all suggested packages) | 3 (35) | 3 (93) |
| scripts that had failed or changed and now print what the complete installation prints | 457 of 459 | 12 of 12 |
| same output after adding all suggested packages (articles: one script differed, one could not be compared) | 3,254 of 3,255 | 42 of 44 |
| reproducible contradictions to the certificate in the compared runs | 0 | 0 |

Printed output of whole scripts, from versions 1.0 to 1.5 of this package: in 67 of 1,478 packages that suggest others (4.5 %) an example ends normally by default and prints something else than with all suggested packages, in 37 (2.5 %) without a message, mostly because the example skips code. In 8 of 103 articles the output of a replication script changes; three tables lose a column, and no other change of a result was seen in the printed lines that could be compared.

## Verify the results
```bash
python3.12 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
make checksums && make verify
```
`make verify` runs the unit tests, regenerates the evaluations, numbers, tables and plots from the records, and counts the main results again with separate code. It downloads nothing and does not repeat runs. Work in a disposable copy, since files are temporarily replaced.

| Command | What it does | Needs | Time |
|---|---|---|---|
| `make verify` | everything that can be computed from the records | Python 3.12 | 5 min |
| `make proofs` | checks the Lean development and its axioms | [elan](https://github.com/leanprover/elan), 10 GB for Mathlib | 10 min or more |
| `make images` | builds the container images | Docker, Linux | 10 min or more |
| `make census-check` | tests the programs of the census and the command `stable`, then repeats all steps of the census for seven packages, from the download to the final verdicts | images, network, 1.5 GB | 30 min |
| `make stable-fuzz` | tests the command with random libraries and lookups against the truth | images | 5 min |
| `make stable-check` | repeats the experiment on stable installations for six packages, from the download | images, network, 1 GB | 10 min |
| `make attack-check` | 43 programs that try to evade the monitor | images | 2 min |
| `make sample-check`, `make limits-check`, `make cran-check` | checks of the earlier parts | images; the last one network | 1 to 3 min |

[docs/REPRODUCING.md](docs/REPRODUCING.md) explains how to repeat the complete census and all other experiments, and what cannot be repeated from this package alone.

## Structure
| Path | Content |
|---|---|
| `src/outassure/` | `stable.py` (the command above), the monitor (`record.py`, `package.py`, `sandbox.py`), and the older step analysis (`islands.py`, `runner.R`) |
| `experiments/census/` | census (`ablate.R`, `compare.R`), planted faults (`inject.R`), second program (`absent.R`, `judge.R`), stable installations (`stable.py`, `superset.py`), evaluation |
| `experiments/` | earlier experiments: `cran/`, `articles/`, `islands/`, `jss/`, `projects/` |
| `proofs/` | Lean 4 development; `OutputAssurance/Stable.lean` holds the theorems of the article |
| `results/` | records of all runs, including superseded and failed ones ([docs/DATA.md](docs/DATA.md)) |
| `paper/` | generated numbers, tables and figures |
| `docs/` | reproduction, records, protocols, changes after protocols were fixed |

## Limitations
- The census covers what examples call. Questions that a package asks while it is loaded, and effects that show only in files or pictures, are not tested. One optional package is removed at a time.
- Hiding a package from a running process is imperfect: traces of it can remain if it was loaded before. Unconfirmed findings are marked in `results/census/final.json` and do not count.
- `outassure.stable` is a prototype. Three reviews found false certificates of earlier versions, which compared the text of paths. The present one reconstructs after the run where every path led, and abstains in doubt; `make stable-fuzz` tests it with random libraries and lookups. It does not notice a script that reads the size, link count or time of the library directory, since R does this itself when it starts, nor what other running programs tell the script, nor packages that are damaged in other ways than lacking a readable `DESCRIPTION` or `Meta/package.rds`. Use it as a diagnostic, not as a guarantee. It says nothing about other versions of installed packages, data, time, random numbers or the network.
- The proofs cover the model, not R, the operating system or this code.
- **The older dependency-aware level is unsound for R.** It issued false certificates in each of four tests, and ordinary code can defeat it. It is kept as a record; use `outassure.stable`.
- The older observational level needs a list of the files of the complete installation, and placeholders do not reproduce permission bits, allocated blocks and resolved paths.
- Linux only. Run as an ordinary user.

## Citation and licence
See [CITATION.cff](CITATION.cff). Archive: https://doi.org/10.5281/zenodo.25579604. Code, proofs and records are released under the [MIT licence](LICENSE). Third-party software is not included; see [THIRD_PARTY.md](THIRD_PARTY.md) for its licences and for excerpts of its output in the records.

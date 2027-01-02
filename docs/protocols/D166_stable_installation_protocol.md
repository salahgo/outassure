# Protocol: certificates without a manifest and least stable installations (D166)

Written on 2026-12-30 after a trial with 87 scripts of 7 packages (`wsyn`, `tmle`, `optimx`, `microbenchmark`, `nofrills`, `ncvreg`, `ergmito`) and before the other scripts.

## Claim under test
Model and proofs: `proofs/OutputAssurance/Stable.lean`. An installation is *stable* for a script if the run looks up no package that is absent. (i) The output of a run in a stable installation is that of every larger installation. (ii) Installing the package looked up first, with what it requires, and repeating this leads to the least stable installation that contains the start. The assumptions about the real system (a package only adds its own directory, all lookups are visible in the trace, deterministic scripts) are not proved; this experiment tests their consequence.

## Procedure (`experiments/census/stable.py`)
All scripts of the study with a complete reference execution: 14,500 examples of 1,478 packages and 124 replication scripts of 103 articles. Start: the default installation. A lookup of a name in the library directory that does not exist is an open question. `translations` (language files of R) is not counted. Names that the library of the study does not hold cannot be installed; a script with such a name open at the end is stable only with respect to the snapshot. At most 60 rounds. The complete installation is used for the comparison only: stable lines of three, after a difference eight, recorded complete executions, as in the rest of the study.

## Outcomes
1. Scripts without an open question in the default installation: share, and number whose output differs from the complete installation. Expected: none, except for scripts whose output varies by itself.
2. Scripts with an open question: rounds, packages added, size of the least stable installation against the default and the complete one; whether it holds packages that the package under test does not declare; whether the final output equals the complete one, if the complete installation contains the stable one. A difference is examined with three further runs of both sides; it counts as a counterexample if it recurs.
3. As an alarm for the default run: share of failing or altered default runs with an open question (sensitivity), share of runs with an open question that fail or change (precision), next to the alarm of the placeholder monitor, which needs a manifest.
4. Scripts that list the library directory are reported separately; no installation is stable for them.

## Addition A1 (2026-12-30, after 836 of 14,500 scripts had run)
Most scripts with an open question ask for a package that the package under test does not declare (its dependencies ask for it). For these the complete installation of the study does not contain the stable one, so outcome 2 cannot be judged with it. A direct test of the theorem is added for *all* scripts to which the procedure added a package: the script runs in the union of the stable installation and all suggested packages with their requirements. Expected: the same output as in the stable installation. Lines that differ between three runs in the union (after a difference: eight) are left out. (`experiments/census/superset.py`)

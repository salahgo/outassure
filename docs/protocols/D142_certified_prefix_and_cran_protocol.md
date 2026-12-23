# D142 protocol: certified prefix, and silent loss across CRAN (frozen before the sample is installed or run)

**Theory.** What a run emits before its first refused read is a prefix of the complete run's output, and no observer that re-runs the program on guessed contents can certify more unless
it has guessed the true content (`proofs/OutputAssurance/Prefix.lean`). The monitor therefore records how many bytes of standard output had been written before the first refused call began.

## TK12 Silent loss across CRAN
- **Question.** A default installation of an R package installs its hard dependencies (Depends, Imports, LinkingTo), not the packages it only suggests. How often does documented code then end without an
  error and with different output, and does a guarded installation flag it?
- **Frame.** All 14,088 packages of the CRAN snapshot of 2024-10-15 that suggest at least one CRAN package, in the order of sha256("D142" + name). **Sample**: the first 400. Pilot: the last 10.
- **Complete**: package, hard dependencies, suggestions and their hard dependencies, single versions of the snapshot. **Default**: hard dependencies only. **Guarded**: default plus shadows of the other
  packages with their DESCRIPTION, INDEX and Meta files.
- **Units.** Documented examples (at most 20 per package, hash order) whose complete run ends without error within 60 seconds, offline. Default and guarded runs are made where the complete run reads a file of a
  package outside the hard dependencies other than its metadata; and for a random 5 % of the other examples as a control.
- **Outcome.** As in D141: lines stable over three complete runs; any difference triggers five more complete runs. *Silent* = exit status 0 and a different stable line or number of lines.
- **Primary estimates.** Share of packages with at least one silent example, among packages with at least one usable example (95 % Clopper-Pearson); share of silent examples, averaged over packages (bootstrap
  over packages). Secondary: share of examples that fail with an error.
- **Hypotheses.** H8: guarded runs have no unflagged difference, and are flagged iff the complete run reads content that is not there. H9: in every flagged guarded run all complete lines inside the certified
  prefix equal the complete run's stable lines. One case refutes each. No hypothesis about the size of the primary estimate; it is reported whatever it is.
- Scope: examples are written to be short and to run on machines without suggested packages, so they often guard such calls on purpose. A silent difference means that output is missing or different without a
  message in an unguarded comparison, not that the author made a mistake.

## TK13 Certified share of flagged runs
All flagged shadow and guarded runs of the second corpus (D141) are repeated with ordered output; reported: share of output lines certified; H9 applies.

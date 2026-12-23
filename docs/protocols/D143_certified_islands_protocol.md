# D143 protocol: certified islands (frozen before the test sample is installed)

**Theory.** `proofs/OutputAssurance/Dependence.lean`: if every step that was refused a file or reads something tainted changes only variables of its frame, then every other step
prints what the complete run prints. The frame is an assumption; `src/outassure/islands.py` computes it from the script's text, the run in the package, and shipped metadata.

**Development.** The 456 flagged examples of the first CRAN sample. They showed one missing channel (graphics device); after that 0 of 293 scripts with output had a wrong certified step.

**Test (TK14).** Packages 401-800 of the D142 frame, untouched so far. Same enrolment, installation and definition of flagged examples as D142 (`study.py`, `--skip 400`). Every flagged example is run step by step
with the frozen code: three complete runs, one guarded run; a mismatch triggers five more complete runs.
- **H10 (soundness of the frame in practice).** No certified step differs from the complete run in a stable line or in whether it stops with an error. Every counterexample is reported, whether or not the
  method is repaired afterwards.
- **Primary measure.** Certified share of printed lines, averaged over packages: islands against prefix, paired bootstrap over packages. For comparison the share of lines in steps whose output is in fact the
  same (an upper limit for any method).
- The CRAN estimates of D142 are repeated on the new sample as an independent replication, with the same definitions, including the notice rule.

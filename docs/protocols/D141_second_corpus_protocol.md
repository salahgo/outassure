# D141 protocol: second corpus, unshippable files, function-level inheritance (frozen before any held-out article is processed)

**Purpose.** Round 1 changed the monitor, a baseline and a comparison rule after seeing held-out results, on Python projects only. This round tests
the unchanged method (`src/outassure` at the commit of this file) on projects of another language, source and authorship.

## TK9 Second corpus: Journal of Statistical Software (JSS)
- **Frame.** All 301 articles of volumes 88-112 (2019 to the date of access) from the journal's web pages (`results/jss/frame.jsonl`), in the order of
  sha256("D141" + article id). Development used volumes 80-87 only (one enrolled article, `v087i09`).
- **Enrolment** (`experiments/jss/enrol.py`), first failing step recorded: 1 replication material with an R script, at most 1 GB; 2 the described package is on CRAN with
  a version published before the article; 3 at least two later versions up to 2024-10-15 (at most five, evenly spaced, last included); 4 dependencies (binary snapshot of 2024-10-15), the
  published version and two later versions install; 5 at least one script (first eight) completes offline within 10 minutes. The first **20** articles that pass are used, or all that pass in 24 hours.
- **Experiments.** The authors' replication scripts; and up to five documented examples of the package (hash order) that complete.
- **Edits.** *Continue*: the successor upgrades the package to each later version. *Extend*: packages made from the scripts run the examples, and packages made
  from one example run the scripts and the other examples.
- **Packages.** shadow, bare, dist (pinned), guarded, as in round 1. A library is in use if a file other than its DESCRIPTION, INDEX or Meta was read.
- **Outcome.** Lines of standard output that agree in three complete runs. Any difference, in any package kind, triggers five more complete runs before it counts. If
  complete runs differ in length or fail, the comparison is *unjudged*. Exactness of flags is evaluated for all runs whose complete run succeeds.
- **Hypotheses.** H5: no unflagged shadow or guarded run differs in a stable line. H6: flags agree with the prediction in every run. H7: some bare or pinned run ends without error and
  with a different stable line (a silent wrong output on a real project). H5 or H6 is refuted by one case. If H7 fails, the paper says so.
- Defects of the *method* found here are reported as failures of H5/H6 even if repaired later. Defects of the harness are repaired, logged and rerun.

## TK10 Files that may not be shipped (first corpus)
- Correction: round 1 stated that shipping everything would suffice in all 14 cases. Four repositories have no licence (omeragic, camara, casco, petcu), and one environment contains
  proprietary vendor libraries, so a third party may not redistribute them.
- *Restricted package*: everything except (a) upstream files of repositories without a licence, (b) distributions whose metadata declare a proprietary licence. Dropped files are shadows.
- Measured: which files the flags name; whether the successor, after obtaining exactly the named files from their public source, with digests checked against the manifest, gets the complete
  project's results; how many files are requested by the first-refusal policy (Theorem on exact completion) and by requesting all refused names.

## TK11 Function-level inheritance (first corpus)
Exploratory: started before this file was written; the decisions of the archived function-level tracer on the 2,433 continuation pairs, checked against complete runs.

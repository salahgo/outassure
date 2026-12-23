# D140 protocol: takeover packages (frozen before any held-out case is run)

**Question.** A successor receives a *partial* copy of a research project and edits it. When can a result computed
from the copy be trusted to be the result the complete, equally edited project would have given?

**Definitions.** *Complete state*: repository version, harness, data and interpreter environment, on an OS base image.
*Package*: files whose content ships (everything the packaged experiments opened or probed, and bytecode of shipped
modules). *Modes*: `shadow` (every other file is present with name, size, time, but unreadable; refused reads are
flagged), `bare` (same files, others missing; the behaviour of trace-based packagers), `dist` (whole repository and
data, only the distributions in use and their requirements; "pin what is imported").

**Outcome of a run** against the complete run of the same edited state in the same container (seed 0), over outputs that
agree between two complete runs:
- *served*: finished, no flag, stable outputs equal; *flagged*: a shadow was read; *failed*: error without flag;
- *silent divergence*: finished, no flag, a stable output differs (also reported: *masked*, i.e. bare finished although the
  complete run reads a file the package lacks).

**Cases.** All cases of the corpus with at least one task that runs in one container: development `louvain`, `vader`,
`qian`; held out `airbench`, `bardi`, `camara`, `casco`, `causality`, `evalsub`, `lima`, `omeragic`, `petcu`, `peters`,
`verma`, `wagner`. Excluded in advance: `bg`, `esn`, `graphair`, `maurel`, `patho`, `vfc` and single tasks that start
their own docker container (their files are invisible to the monitor). Versions: archived historical commits whose task succeeded.

**Experiments.**
- TK1 *reconstruction and transfer*: complete runs in a fresh container without network against the archived outputs;
  the shadow package of the reference version on a second userland (Debian, Python 3.12.14, against Ubuntu, 3.12.3).
- TK2 *continuation*: package at the versions of rank 0, n/4, n/2, 3n/4; edit = the real difference to every later version.
- TK3 *extension at the reference*: packages of all experiments but one, and of each single experiment, run the other one.
- TK4 *evidence inheritance* on the TK2 pairs: decision from manifests and recorded accesses, checked against complete runs.
- TK5 *generated adaptive programs* with an evaluator that never touches the file system: 500 programs, seed 140001
  (development seed 1).
- TK6 *planning*: minimum cut against exhaustive search on random workflows; package size per editable file on the corpus.
- TK7 *real tool*: ReproZip on the cheap cases, if its tracer runs in the container.
- TK8 *cost*: tracing overhead, package sizes.
- Tasks above 120 s run a reduced design: TK2 only first handover to last version, TK3 only reproduction and the first
  leave-one-out task. The prediction below is still computed for all pairs.

**Hypotheses and gates.**
- H1 (safety): no unflagged `shadow` run finishes with a different stable output. One counterexample refutes it.
- H2 (exactness): a `shadow` run is flagged iff the complete run reads the content of a dropped file; every
  disagreement is listed and explained.
- H3 (need): `bare` packages finish without any sign although the complete run reads a missing file, in at least one
  held-out case. If not, the paper says the hazard was not observed on real projects.
- H4 (inheritance): no inherited result differs from the complete run in a stable output.
- Service rates are descriptive, averaged within case first, then over cases, with a case bootstrap.

No threshold is tuned on held-out cases. A defect found later is repaired for all cases, logged, and everything affected is rerun.

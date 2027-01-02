# Third-party material

The [MIT licence](LICENSE) covers the code, proofs, documentation and records made for this study. It does not cover the software that was studied.

- **Not included.** No package, repository, data set or publication of others is redistributed. The scripts download CRAN packages from a dated snapshot, and the replication material and PDF files of articles from the site of the *Journal of Statistical Software*. Rights in this material stay with its authors.
- **Licences of the studied software.** `results/licences.csv` lists the 1,600 sampled CRAN packages and the packages of the 20 R projects with the licence stated in the snapshot of 15 October 2024. `experiments/projects/<name>/case.yaml` names repository, commit and licence of the Python projects. Four of these repositories have no licence file
  (`camara`, `casco`, `omeragic`, `petcu`).
- **Excerpts in the records.** Files in `results/` quote short pieces of what the studied programs printed (single lines, error messages, names and numbers), as evidence for the comparisons. The records of the census also quote short pieces of code: expressions of documentation examples (`census/*.jsonl.gz`, at most 300 characters each) and the condition and branches of guards (`census/raw/static.tsv.gz`, at most 220 characters each). The MIT licence does not cover these excerpts. They are quoted as evidence only; rights in them, if any, stay with the authors, under the licence of the respective package. `results/census/raw/licences.tsv` lists version and licence of all packages of the snapshot.
- **Masked.** Keys, e-mail addresses and home directories of other people that examples print were replaced by `<masked>`, `<e-mail>` and `<name>` when this package was built.
- **flowR** (ISC licence) is run from its public container image by `experiments/islands/flowr153.py`. It is not included.
- **Example in the overview figure.** `paper/printed_output/fig_overview.tex` shows results of a documentation example of the package `wsyn` (GPL-3), which is not included.
- **Adapters.** The files in `experiments/projects/<name>/template/` were written for this study. They call the original code, which has to be obtained from its source.

If you hold rights in quoted material and object to its inclusion, please open an issue.

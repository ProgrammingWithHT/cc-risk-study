# Revision notes

The earlier version of the study analysed 2,272 functions from one company's production
JavaScript and PHP code and evaluated the classifiers on a single test split (455 functions).
That data cannot be shared, so the results could not be reproduced. This version keeps the
research questions and rebuilds the evidence so that every number can be checked.

## Data

| Change | Why |
|---|---|
| 50,434 functions from 16 open-source projects (8 JavaScript, 8 PHP), pinned to release commits | Reviewers and readers can reproduce every number; company policy is respected |
| Synthetic-twin generator that runs where the private metrics are stored, validated for fidelity, utility and privacy | The private data can still contribute without leaving the company |
| Exact duplicates removed (2,402 functions) | Copied code would otherwise count twice and leak between folds |
| Tests, vendored libraries, bundled or minified files and the third-party libraries bundled with WordPress excluded; only the project's own language analysed | Metrics must describe each project's own code |
| Extraction checked against an independent decision count (92.1% exact agreement) and covered by unit tests | Measurement validity |

## Analysis

| Change | Why |
|---|---|
| Pearson and Spearman with 95% CIs at function, file and project level, plus partial correlations | Shows that r ≈ 0.98 is an aggregation effect and that the CC–MI association is mostly shared size |
| 3 × 10-fold stratified cross-validation with macro-F1, balanced accuracy, MCC and per-class recall | With 92.7% Low functions, accuracy alone is misleading; one small split gives unstable estimates |
| Majority-class, single-NLOC-threshold and class-balanced references | Shows how much the models add over trivial rules |
| Friedman test with Nemenyi critical difference; exact McNemar tests and Clopper–Pearson CIs on a held-out split | Model rankings need statistical support |
| CC, Halstead counts (which contain decision keywords) and MI (which contains CC) excluded from the model inputs | Avoids target leakage |
| Impurity and permutation importance compared with the correlation ranking; grouped permutation of the collinear size metrics | Correlated metrics share importance |
| Both base papers replicated: De Silva et al. at three aggregation levels, Odeh et al. with a rule-based reference | Direct, fair comparison with the prior claims |
| Cross-language transfer and leave-one-project-out validation | Pooled cross-validation overestimates performance on new code bases |

## Manuscript

* Organised around five research questions, each with an explicit answer.
* Every number is generated from `results/summary.json`; tables are built from the result files.
* Threats to validity cover construct, internal, external and conclusion validity and privacy.
* IEEE two-column LaTeX and Word versions are built from one source (`paper/manuscript.md`).
* Remaining author tasks are marked in red: the ORCID iD, and the venue and DOI of the De Silva
  et al. base paper and a few other reference details.

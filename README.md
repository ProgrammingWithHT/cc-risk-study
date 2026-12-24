# cc-risk-study

Code, data and manuscript for **"Cyclomatic Complexity Risk in JavaScript and PHP: A
Reproducible Correlation and Machine-Learning Study With a Privacy-Preserving Synthetic Twin"**
(Hamza Tahir Chaudhary and Abqa Javed).

The study replaces metrics from proprietary production code, which cannot be shared, with
50,461 functions from 16 open-source JavaScript and PHP projects pinned to release commits.
It replicates two base papers (the correlation design of De Silva et al., 2023, and the
character-bigram Naive Bayes model of Odeh et al., 2024), compares six classifiers for the SEI
risk bands, and provides a validated synthetic-twin generator so that private metrics can be
shared without disclosing them.

## Key results

| Question | Result |
|---|---|
| RQ1: CC vs size | Pearson r between CC and NLOC is 0.778 for functions, 0.974 for files and 0.973 for projects: the ~0.98 of program-level studies is an aggregation effect. CC–MI (Spearman −0.576) drops to 0.045 once size is held constant. |
| RQ2: classifying Low/Medium/High | Accuracy 95.5% vs 92.7% for always predicting Low. Gradient boosting has the best macro-F1 (0.750); across folds it is significantly ahead of NB and DT, and on a held-out split GB, XGBoost and the SVM each beat the random forest (McNemar). Medium recall is only 0.46–0.51. |
| RQ3: importance vs correlation | Token count and NLOC lead in every view; permuting the three size metrics together removes almost all predictive power. |
| RQ4: Odeh et al. replication | Character-bigram MNB: 15.3% accuracy on a balanced CC1–CC10 sample (reported: 97.3%). Counting decision keywords: 92.5–95.1% (exact CC for 94.7% of all functions). |
| RQ5: synthetic twin | KS distance ≤ 0.02 per metric, Spearman matrices within 0.020, TSTR macro-F1 0.740 vs TRTR 0.732, fewer exact matches than a real holdout (40.5% vs 51.8%). |

Every number in the paper is read from `results/summary.json`, which the pipeline writes.

## Quick start

```bash
git clone https://github.com/ProgrammingWithHT/cc-risk-study.git && cd cc-risk-study
python -m pip install -r requirements.txt     # Python 3.10+
make test                                     # unit tests (seconds)
make mine                                     # clone 16 projects, extract metrics (~10 min)
make analyze                                  # all analyses, summary.json, figures (~30 min on 2 cores)
make paper                                    # IEEE two-column PDF (needs a TeX distribution)
```

`make quick` runs the analyses with one cross-validation repeat instead of three. Without
`make`, use `PYTHONPATH=src python -m ccrisk.run_all` (see `--help` for single steps).

## Using it with private (production) metrics

The private code and its metrics stay on your machine; only a synthetic table leaves it.

```bash
make private-twin CODE=/path/to/private/code
# = python -m ccrisk.mine --local CODE --output private/private_metrics.csv
#   python -m ccrisk.synthetic validate --input private/private_metrics.csv --out-dir private/validation
#   python -m ccrisk.synthetic fit --input private/private_metrics.csv --output private/synthetic_metrics.csv
```

Share `private/synthetic_metrics.csv` and the JSON reports. See
[docs/SYNTHETIC_TWIN.md](docs/SYNTHETIC_TWIN.md) for the method, the checks and their limits.

## Repository layout

```
config/projects.yaml        the 16 projects: repository, release tag, directories, exclusions
src/ccrisk/
  mine.py                   clone + Lizard + Halstead/MI extraction; --local for private code
  halstead.py, metrics.py   tokenizer, decision counting, Maintainability Index, SEI bands
  correlation.py            RQ1: Pearson/Spearman with CIs, three aggregation levels, partial rho
  classify.py               RQ2: six classifiers, 3x10-fold CV, Friedman/Nemenyi, McNemar
  importance.py             RQ3: impurity vs permutation importance vs correlation
  text_model.py             RQ4: character-bigram Naive Bayes (Odeh et al.) vs rule-based count
  generalize.py             cross-language and leave-one-project-out validation
  synthetic.py              RQ5: stratified Gaussian-copula twin, fidelity/utility/privacy checks
  figures.py, run_all.py    figures and the end-to-end pipeline
data/
  functions.csv             50,461 functions x 25 columns (see docs/DATA_CARD.md)
  files.csv, projects.csv   file-level aggregates; versions, commits and sizes
  synthetic/                synthetic twin of half of the corpus (validation artefact)
results/                    every table as CSV/JSON, summary.json, figures/ (PDF + PNG)
paper/                      manuscript.md (source), build.py, LaTeX and Word outputs;
                            ijeet/ the journal version (IJEET template)
docs/                       data card, synthetic-twin guide, revision notes
tests/                      unit tests for extraction, metrics and the twin
```

`data/interim/` (cloned repositories and function source text, used by the text model) is
regenerated by `make mine` and is not committed.

## The manuscript

`paper/manuscript.md` is the single source. `python paper/build.py --pdf` fills its
`{{placeholders}}` from `results/summary.json` and writes

* `paper/latex/main.tex` + `figures/` (IEEEtran, two columns) and `main.pdf`;
* `paper/word/manuscript.docx` (two columns, editable equations).

`paper/ijeet/` holds the journal version for the *International Journal of Emerging Engineering
and Technology* (IJEET): the Word file and PDF in the journal's template, and the figures as
separate files. `python paper/ijeet/build_ijeet.py --pdf` rebuilds it; see its README.

Red `[AUTHOR: ...]` notes mark details only the authors can supply (ORCID iDs, the second
author's department and the funding statement, the pages and DOI of one cited paper, and a
final check of the AI-use statement).

## Reproducibility

Random seed 42 throughout. Tested with Python 3.13, lizard 1.26.1, scikit-learn 1.9.1,
xgboost 3.4.1 (exact versions in `requirements.txt` and `results/summary.json`). The commits
analysed are recorded in `data/projects.csv`; checking out a different release changes the
numbers slightly.

## License and citation

Code: MIT ([LICENSE](LICENSE)). Metric tables: CC BY 4.0. The analysed source code is not
redistributed; each project keeps its own license. Cite via [CITATION.cff](CITATION.cff).

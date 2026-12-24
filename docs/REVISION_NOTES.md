# Revision notes

The earlier version of the study analysed 2,272 functions from one company's production
JavaScript and PHP code and evaluated the classifiers on a single test split (455 functions).
That data cannot be shared, so the results could not be reproduced. This version keeps the
research questions and rebuilds the evidence so that every number can be checked.

## Data

| Change | Why |
|---|---|
| 50,461 functions from 16 open-source projects (8 JavaScript, 8 PHP), pinned to release commits | Reviewers and readers can reproduce every number; company policy is respected |
| Synthetic-twin generator that runs where the private metrics are stored, validated for fidelity, utility and privacy | The private data can still contribute without leaving the company |
| Exact duplicates removed (2,375 functions) | Copied code would otherwise count twice and leak between folds |
| Tests, vendored libraries, bundled or minified files and the third-party libraries bundled with WordPress excluded; only the project's own language analysed | Metrics must describe each project's own code |
| Extraction checked against an independent decision count (94.7% exact agreement, 99.1% once the non-decision tokens Lizard also counts are included) and covered by unit tests | Measurement validity |

## Analysis

| Change | Why |
|---|---|
| Pearson and Spearman with 95% CIs at function, file and project level, plus partial correlations | Shows that r ≈ 0.98 is an aggregation effect and that the CC–MI association is mostly shared size |
| 3 × 10-fold stratified cross-validation with macro-F1, balanced accuracy, MCC and per-class recall | With 92.7% Low functions, accuracy alone is misleading; one small split gives unstable estimates |
| Majority-class, NLOC-only (depth-2 tree) and class-balanced references | Shows how much the models add over trivial rules |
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
* Remaining author tasks are marked in red: ORCID iDs, the second author's department and the
  funding statement, the pages and DOI of Kataieva and Nemec, and a check of the AI-use statement.

## December 2026 check

* **Tokenizer.** JavaScript regular-expression literals (a regex such as `/^\//` used to be read as
  the start of a comment), expressions inside template literals, PHP heredoc/nowdoc strings and
  inline HTML after `?>` are now handled. This changes Halstead volume for about 8% of the
  functions and MI by more than 0.5 for about 3%; no conclusion changes.
* **Decision count.** The check now counts exactly the tokens Lizard treats as decisions
  (adding JavaScript `??` and PHP `match`, dropping PHP `and`/`or` and `?:`, ignoring
  keyword-named members). Agreement with Lizard rose from 92.1% to 94.7%. The new
  `lizard_extra_tokens` column records what Lizard counts although it is not a decision (PHP
  nullable types, keyword-named PHP methods, JavaScript default parameters); with it the two
  counts agree for 99.1%, and it moves only 65 functions between risk bands.
* **Duplicates.** Functions that Lizard reports on the same line (for example two callbacks)
  have the same text but are different functions; they were wrongly dropped as duplicates.
  27 such functions are now kept (50,461 in total).
* **Synthetic twin.** Inputs are validated, a language with fewer than 50 functions is left out
  instead of being reproduced almost exactly, and validation no longer fails when a risk band has
  a single function.
* **Pipeline.** `make analyze` keeps the committed text-model results, with a message, when the
  function sources from `make mine` are missing.
* **Effect on the paper.** n = 50,461; bigram MNB on the balanced sample 15.3% (was 16.6%);
  keyword rule 94.7% exact (was 92.1%). With the 27 extra functions the held-out split
  changes, and McNemar now finds gradient boosting, XGBoost and the SVM each better than the random
  forest; across folds, gradient boosting is significantly ahead of Naive Bayes and the decision
  tree only. The text was revised accordingly, and every statement in it was re-checked
  against the result files.

## December 2026: second author

* Abqa Javed (abqa.javed@uet.edu.pk) added as second author; Hamza Tahir Chaudhary remains first
  and corresponding author. The AI-use statement now speaks for both authors.
* Added: a funding statement, the software versions used, an ethics sentence (public code only,
  no human participants) and the per-class F1 of the best model.

## December 2026: reference check

Every one of the 54 references was checked against the publisher, an indexing service (Crossref,
OpenAlex, Semantic Scholar, dblp) or the authors' own pages. All 54 exist. Corrections:

* **Authors.** De Silva et al. (2023) has six authors; P. Y. C. Perera and T. D. D. H. Jayasuriya
  were missing. Ogunrinde and Akinola now have full initials (M. A., O. S.); Němec is spelled
  with its háček. The SEI C4 handbook now lists the authors given by the SEI library.
* **Details.** Kataieva and Němec (2025): pages 1–4 and DOI added, so the author note is gone.
  The CISQ report date is given as 2022 (its press release is dated 6 Dec. 2022). Madi et al.
  is in the *Int. J. Softw. Eng. Its Appl.* (SERSC), not the similarly named IJSEA.
* **Links.** DOIs added where they exist (NIST SP 500-235, Fenton and Bieman, Nelsen,
  ICSINTESA 2024, ICBIM 2024, IT 2025, the Springer chapter); stable URLs added for the
  references without a DOI (CISQ, USENIX, JMLR, eArticle, FUNAAB, ResearchGate).
* **Checked and kept.** Dwork and Roth: pages 211–407, as printed on the monograph itself and
  listed by the publisher and dblp (one Crossref record gives a different end page).
* **Clickable links.** In the PDF and the Word file every DOI, arXiv ID and URL is now a link
  (`https://doi.org/...`), so readers no longer have to copy identifiers by hand.
* Three repeated sentences were shortened so the paper stays at 12 pages.
* The AI-use statement in the Acknowledgment is now a single sentence, and its author note was
  removed.

## December 2026: IJEET journal version

* The paper is now also in the Word template of the *International Journal of Emerging
  Engineering and Technology* (IJEET), the journal chosen for submission (`paper/ijeet/`). Its
  text, numbers, tables, equations, figures and references are unchanged.
* Changes the journal asks for: six keywords in alphabetical order; the template's title block;
  the end statements in the template's order (Funding, Conflicts of Interest, Author
  Contributions, Institutional Review Board, Informed Consent, Data Availability, Consent for
  Publication); and the AI Use Statement, with the model version, directly before the
  References, as the IJEET AI policy requires. The Acknowledgment, which held only the AI
  statement, is no longer needed.
* The figures are also supplied as separate files (`paper/ijeet/figures/chaud1.pdf` to
  `chaud11.pdf`), named as the template asks.
* The template's first-page licence footer was cut off at the page edge. The same logo and
  wording now fit on the page. The header's example volume and year are now placeholders for
  the journal to fill in.

---
title: Cyclomatic Complexity Risk in JavaScript and PHP: A Reproducible Correlation and Machine-Learning Study With a Privacy-Preserving Synthetic Twin
authors: Hamza Tahir Chaudhary, Rimsha Afzal, Muhammad Shoaib
affiliation: (Corresponding author: Hamza Tahir Chaudhary.) The authors are with the Department of Computer Science, University of Engineering and Technology, Lahore, Pakistan (e-mail: hamzach363@gmail.com). [AUTHORS: add the co-authors' e-mail addresses and ORCID iDs if the journal asks for them.]
thanks: Data and code: {{repo_url}}.
running: Chaudhary et al.: Cyclomatic Complexity Risk in JavaScript and PHP
---

::: abstract
Cyclomatic complexity (CC) is widely used to flag code that is hard to test, but it is often suspected of being a proxy for size. Two recent studies illustrate the tension: one reported a correlation of 0.98 between CC and lines of code in ten Python programs, and another reported 97.3% accuracy for a Naive Bayes model that estimates CC from character bigrams. We revisit both designs on {{n_func}} functions from 16 open-source JavaScript and PHP projects and add a synthetic twin that lets proprietary metrics be shared without disclosing them. The near-perfect correlation appears only after aggregation: CC correlates with non-comment lines at $r$ = {{r_fun_loc}} for functions but {{r_file_loc}} for files and {{r_proj_loc}} for projects. Its association with the Maintainability Index ($\rho$ = {{rho_fun_mi}}) almost vanishes once size is held constant (partial $\rho$ = {{partial_mi}}). The best of six classifiers assigns the Low, Medium and High risk bands with {{best_acc}}% accuracy, only {{acc_gain}} points above always predicting Low; macro-F1 ({{best_f1}}, gradient boosting) exposes the Medium band, where the strongest models reach a recall of only {{med_recall_min}}–{{med_recall_max}}. The bigram model reaches {{mnb_a2_acc}}% accuracy on a balanced CC1–CC10 sample, whereas counting decision keywords reproduces CC for {{rule_exact}}% of functions. A risk-stratified Gaussian-copula twin preserved distributions, correlations and predictive utility (macro-F1 {{syn_tstr_f1}} versus {{syn_trtr_f1}}) without copying records. Data and code are openly available.
:::

::: keywords
Cyclomatic complexity, software metrics, maintainability index, machine learning, replication, synthetic data, privacy, JavaScript, PHP
:::

# Introduction

Cyclomatic complexity (CC) counts the linearly independent paths through a function [@mccabe1976]. Because it is cheap to compute and easy to explain, it is reported by almost every static analyser and is routinely used to decide which functions need more tests or refactoring [@watson1996; @fenton2014]. The usual decision rule maps CC to risk bands: up to 10 is simple and low risk, 11 to 20 moderately risky, 21 to 50 high risk and above 50 untestable [@sei1997]. Poorly maintainable code is expensive [@krasner2022], so the reliability of such rules matters.

The metric has a long-standing problem. Shepperd argued that CC is often little more than a proxy for program size [@shepperd1988], and later work found that many complexity metrics add little information once size is known [@elemam2001; @herraiz2010; @gil2017]. Landman et al. showed on a large corpus of Java methods and C functions that the correlation between CC and size is much weaker for individual functions than for aggregated code [@landman2016]. Whether CC carries information beyond size therefore depends on the level at which it is measured, a point that is easy to miss when results are compared across studies.

Two recent studies, which we take as base papers, illustrate the issue from two directions. De Silva et al. measured ten Python programs with Radon and reported a Pearson correlation of 0.978 between CC and lines of code and of $-0.887$ between CC and the Maintainability Index (MI) [@desilva2023]. Odeh et al. trained a Multinomial Naive Bayes classifier on character bigrams of 3,598 Java, Python and C++ samples and reported 97.3% accuracy in assigning CC levels 1 to 10 [@odeh2024]. Both results are striking, but both rest on small or curated samples, a single aggregation level or a single train–test split, and neither compares its model with the trivial alternatives: summing function sizes, or counting decision keywords as static analysers do.

A third problem is data access. Our earlier analysis used metrics from a company's production JavaScript and PHP code. Company policy does not allow that data to be shared, so the results could not be checked or reproduced. This is common in industrial software analytics [@peters2012; @peters2013].

This paper addresses the three problems together. We replace the proprietary data with {{n_func}} functions from 16 open-source projects, pinned to release commits, and we provide a synthetic-twin generator that lets a company share the statistical shape of its private metrics without sharing the metrics themselves. We ask five research questions:

- **RQ1.** How strongly are size, interface and maintainability metrics associated with CC, and how does the answer depend on the level of aggregation?
- **RQ2.** How accurately can common classifiers assign SEI risk bands from size and interface metrics, overall and per band?
- **RQ3.** Do correlation analysis and model-based feature importance agree on which metrics drive the risk prediction?
- **RQ4.** Does a character-bigram classifier estimate CC better than counting decision keywords?
- **RQ5.** Can a synthetic twin of a metrics table preserve its distributions and its usefulness for RQ1–RQ3 without disclosing its records?

Our contributions are: (i) an open, deduplicated function-level dataset of JavaScript and PHP code with pinned provenance; (ii) a replication of the correlation design of De Silva et al. at three aggregation levels, with rank correlations, confidence intervals and partial correlations; (iii) a comparison of six classifiers under repeated cross-validation with per-class metrics and significance tests, against majority and single-threshold baselines; (iv) a replication of the text-based approach of Odeh et al. against a rule-based reference; (v) a validated Gaussian-copula twin for private metrics; and (vi) a repository that regenerates every number, table and figure in this paper.

Section II reviews related work. Section III describes the corpus and the analyses, Section IV reports the results, Section V discusses them and the threats to validity, and Section VI concludes.

# Background and Related Work

## Cyclomatic Complexity and Its Thresholds

For a control-flow graph with $E$ edges, $N$ nodes and $P$ connected components, McCabe defined

$$ \mathrm{CC} = E - N + 2P, $$ {#eq:cc}

which for a single structured function equals the number of decision points plus one [@mccabe1976]. Tools such as Lizard [@lizard] count `if`, `for`, `while`, `case`, `catch`, the Boolean operators `&&` and `||` and the ternary operator. McCabe proposed 10 as an upper limit, and NIST's structured-testing methodology adopted it [@watson1996]; the SEI added the bands used here [@sei1997]. CC is criticised for treating all decisions alike, ignoring nesting and data flow, and scoring regular `switch`-based code as complex, which motivated alternatives such as cognitive complexity [@campbell2018].

Several metrics extend CC. Madi et al. added intra- and inter-module coupling through Total and Coupled Cyclomatic Complexity [@madi2013]. Thathsarani [@thathsarani2024] and Buddhadasa [@buddhadasa2024] proposed enhanced CC variants that add statement, input and output counts, evaluated on small datasets. Kataieva and Nemec combined CC with a Relative Complexity Index (RCI) and Interaction Complexity (IC) to detect code smells in object-oriented systems [@kataieva2025]. Cognitive complexity targets understandability rather than testability [@campbell2018]: in a study in which 216 early-career developers rated 12 Java classes, both metrics were only modest predictors of perceived understandability, and the predictive power of CC dropped substantially once class size was controlled [@esposito2025]. On the tooling side, Ogunrinde and Akinola built a multi-language CC tool that maps functions to risk levels [@ogunrinde2021], and Al-Fawareh and Al-Shdaifat used static quality metrics to compare AI-generated and human-written code [@alfawareh2025].

## Cyclomatic Complexity Versus Size

Size confounds most software metrics: when it is controlled, many apparent relationships between metrics and quality weaken or disappear [@elemam2001; @gil2017]. For CC specifically, reported correlations with lines of code range from moderate to almost perfect. Landman et al. traced much of this variation to aggregation: correlations computed over files or systems are inflated because both quantities are sums over the same functions [@landman2016]. De Silva et al. computed CC, lines of code and MI for ten Python programs with Radon and reported program-level Pearson correlations of 0.978 (CC with lines of code) and $-0.887$ (CC with MI) [@desilva2023]. With ten programs the confidence interval of such a coefficient is wide, and program-level sums say little about the functions developers actually refactor.

## The Maintainability Index

The MI combines Halstead volume $V$ [@halstead1977], CC and lines of code $L$, optionally with the percentage of comment lines $C$, into one score [@oman1992; @coleman1994]. We use the variant implemented in Radon [@radon], rescaled to 0–100:

$$ \begin{aligned} \mathrm{MI} &= \max\left(0,\ \tfrac{100}{171}\,M\right),\\ M &= 171 - 5.2\ln V - 0.23\,\mathrm{CC}\\ &\quad - 16.2\ln L + 50\sin\sqrt{2.46\,C}, \end{aligned} $$ {#eq:mi}
Word: $$ \begin{gathered} \mathrm{MI} = \max(0,\ \tfrac{100}{171}M),\\ M = 171 - 5.2\ln V - 0.23\,\mathrm{CC}\\ -\ 16.2\ln L + 50\sin\sqrt{2.46C}, \end{gathered} $$

where the comment percentage $C$ is converted to radians as in Radon. Because $V$ and $L$ grow with size, a correlation between CC and MI is expected even if CC carried no information of its own; Heitlager et al. criticised the index for this kind of opacity [@heitlager2007]. Correlating CC with MI, as De Silva et al. did, therefore partly correlates CC with size.

## Machine Learning on Code Metrics

Static code metrics are standard inputs for defect prediction, where simple learners such as Naive Bayes perform well [@menzies2007] and the differences among the best classifiers are often small [@lessmann2008; @ghotra2015], while hyperparameter tuning can matter [@tantithamthavorn2019]. Recent work combines learners and feature types: Ali et al. used a voting ensemble of random forest, support vector machine and Naive Bayes with genetic-algorithm feature selection [@ali2024], Li et al. averaged XGBoost and LightGBM models for within- and cross-project prediction [@li2025], Abdu et al. fused semantic and traditional features in a hybrid deep model [@abdu2024], and Cernau et al. evaluated a hybrid CC that adds inherited complexity as a defect-prediction feature [@cernau2025]. Models trained on correlated metrics are hard to interpret: impurity-based importance is biased [@strobl2007], and collinear metrics share or swap importance, which motivates removing them before interpretation [@jiarpakdee2021]. Odeh et al. applied machine learning to CC itself, representing each source sample by counts of its character bigrams and training Multinomial Naive Bayes to assign one of ten CC levels; with a curated sample and one train–test split they reported 97.3% accuracy [@odeh2024]. Because CC is defined by counting decision tokens, any such model should be compared with counting them directly.

## Privacy-Preserving Sharing of Software Data

Industrial metrics are often confidential. Peters and Menzies proposed MORPH, which perturbs defect data while keeping it useful for prediction [@peters2012], and later combined it with data minimisation in LACE [@peters2013]. Synthetic data offers an alternative: a generative model is fitted to the private table and only samples are released. Gaussian copulas, which keep each column's marginal distribution and model dependence through the correlation of normal scores [@nelsen2006], are a common choice for tabular data [@patki2016]. Synthetic data are judged by fidelity, by utility, usually measured by training on synthetic data and testing on real data (TSTR) [@esteban2017], and by privacy, for example through the distance from each synthetic record to its closest real record (DCR) [@park2018]. Such empirical checks are not a formal guarantee [@stadler2022; @dwork2014], which we return to in Section V.

## Summary

@tab:related compares the studies closest to this one. Each row ends with what the study leaves open for the questions asked here. No earlier study combines function-level and aggregated correlations with size control, a statistically tested comparison of several classifiers against trivial baselines, a reproduction of a text-based CC model against the counting rule, and a way to bring proprietary metrics into the analysis without sharing them.

Table: Summary of related work and the gap addressed by this study {#tab:related width=page cols=P{2.9cm}cP{4.5cm}P{3.9cm}P{4.3cm} align=lclll widths=2.6,0.8,3.6,3.2,3.6 sep=3pt stretch=1.15}
| Study | Year | Approach | Data | Limitation relative to this study |
|---|---|---|---|---|
| McCabe [@mccabe1976] | 1976 | Defines CC from the control-flow graph; proposes 10 as a limit | Example programs | Control flow only; no data on size or risk |
| Shepperd [@shepperd1988] | 1988 | Critique of CC | Earlier empirical studies | Argues CC is a proxy for size; no new data |
| Madi et al. [@madi2013] | 2013 | Total and Coupled CC, adding intra- and inter-module coupling | Small-scale evaluation | Not validated on large systems |
| Landman et al. [@landman2016] | 2016 | CC–SLOC correlation for single and aggregated functions | 17.6 M Java methods, 6.3 M C functions | Correlation only; no risk bands or prediction |
| Ogunrinde and Akinola [@ogunrinde2021] | 2021 | Multi-language CC tool with risk levels | Tool evaluation | No statistical or machine-learning analysis |
| De Silva et al. [@desilva2023] | 2023 | Pearson correlation of CC with lines of code and MI (Radon) | 10 Python programs | Program level only ($n$ = 10); size not controlled |
| Odeh et al. [@odeh2024] | 2024 | Multinomial Naive Bayes on character bigrams | 3,598 curated Java, Python and C++ samples | One classifier and one split; no counting baseline |
| Thathsarani [@thathsarani2024]; Buddhadasa [@buddhadasa2024] | 2024 | Enhanced CC variants with statement, input and output counts | Small datasets | Limited empirical validation |
| Kataieva and Nemec [@kataieva2025] | 2025 | CC with RCI and IC to detect code smells | Object-oriented systems | Object-oriented code only |
| Al-Fawareh and Al-Shdaifat [@alfawareh2025] | 2025 | Static metrics of AI-generated vs. human-written code | Few case studies | Small sample |
| Esposito et al. [@esposito2025] | 2025 | CC vs. cognitive complexity as predictors of understandability | 216 developers rating 12 Java classes | Understandability, not risk; CC weakens once size is controlled |
| Peters et al. [@peters2012; @peters2013] | 2012–13 | Privacy-preserving sharing of defect data (MORPH, LACE) | Cross-company defect datasets | Defect data only; no synthetic copy of complexity metrics |
| This study | 2026 | Correlation at three levels with size control; six classifiers with significance tests; text-model replication; synthetic twin | {{n_func}} functions from 16 open-source JavaScript and PHP projects | — |

# Study Design

@fig:pipeline summarises the study. All steps are implemented in the accompanying repository and run with one command; the random seed is fixed at 42.

![Overview of the study. Function metrics are extracted from 16 pinned open-source projects and feed four analyses (RQ1–RQ4). The synthetic twin (RQ5) is fitted where private metrics live and is validated on the open-source corpus.](pipeline){#fig:pipeline width=page}

## Corpus

We selected eight JavaScript and eight PHP projects that are widely used, actively maintained, openly licensed and organised with production code in separate directories (@tab:projects). They span libraries, frameworks, tools and one large application per language, so that results do not hinge on one style of code. Each project was cloned at its latest release tag in December 2026, and the commit hash was recorded. We analysed only production directories and only files in the project's language, and skipped tests, examples, documentation, build output, vendored dependencies, minified or bundled files and the third-party libraries that WordPress ships inside its tree.

Table: Studied projects (functions after deduplication) {#tab:projects width=column cols=llrrr widths=2.4,2.2,1.1,1.4,1.4 sep=3pt}
| Project | Domain | kLOC | Functions | Med./High (%) |
|---|---|---|---|---|
{{table_projects}}

## Metric Extraction

Lizard 1.26.1 [@lizard] parsed every file and reported, per function, CC, non-comment lines of code (NLOC), number of tokens, number of parameters (PARAM) and start and end lines; length is the physical span from the first to the last line. Lizard assigns the decisions of a nested function to that function, so we removed nested bodies before computing the outer function's Halstead and MI values. Halstead counts come from a tokenizer for each language that treats keywords and punctuators as operators and identifiers, variables and literals as operands, after comments are removed; MI follows (@eq:mi). Functions whose comment-free, whitespace-normalised source was identical were kept once ({{n_dup}} copies removed). File-level records hold NLOC, the summed CC of the file's functions and an MI computed from file totals, as Radon does.

As a check on the extraction, we counted decision keywords independently (`if`, `elseif`, `for`, `foreach`, `while`, `case`, `catch`, `&&`, `||`, `and`, `or` and the ternary `?`, outside strings and comments). Decisions plus one equalled Lizard's CC for {{rule_exact}}% of the functions and was within one for {{rule_within1}}%; the remaining differences come from constructs that the two counters treat differently, such as PHP's `??` operator. The extraction is covered by unit tests in the repository.

## Risk Labels

Each function was labelled Low (CC $\leq$ 10), Medium (11–20) or High ($>$ 20) [@sei1997]; the SEI's two upper bands (21–50 and above 50) are merged because only {{pct_cc50}}% of the functions exceed 50. The distribution is heavily skewed (@fig:dist): {{pct_low}}% of the functions are Low, {{pct_med}}% Medium and {{pct_high}}% High. Medium and High functions make up {{js_medhigh}}% of the JavaScript and {{php_medhigh}}% of the PHP functions. CC itself was used only to define the label.

![Distribution of cyclomatic complexity by language on logarithmic axes. Vertical lines mark the SEI bands; the two languages have similar shapes.](cc_distribution){#fig:dist width=column}

## Correlation Analysis (RQ1)

Following De Silva et al. [@desilva2023], we computed Pearson's $r$ between CC and NLOC and between CC and MI. Because the metrics are heavy-tailed, we also report Spearman's $\rho$, and we give 95% confidence intervals from Fisher's $z$ transformation. We repeated the analysis at three levels: functions ($n$ = {{n_func}}), files with at least one function ($n$ = {{n_file_level}}; CC summed over the file's functions) and projects ($n$ = 16; CC and NLOC summed, MI averaged over files). The project level corresponds to the program level of the base study. To separate the information in MI from the size terms it contains, we computed the partial Spearman correlation between CC and MI with NLOC and Halstead volume held constant, that is, the correlation of the rank residuals after regressing both variables on the ranks of the controls, and the correlation between CC and an MI recomputed without its CC term.

## Classification (RQ2)

The inputs were NLOC, token count, length, PARAM and a language indicator. CC, the Halstead counts (which include decision keywords) and MI (which contains CC) were excluded to avoid target leakage. We compared six classifiers that are common in software analytics: Gaussian Naive Bayes on log-transformed inputs, a decision tree, a random forest with 300 trees [@breiman2001], a support vector machine with an RBF kernel ($C$ = 1, $\gamma$ = scale) on log-transformed and standardised inputs [@cortes1995], gradient boosting with 100 trees of depth 3 [@friedman2001] and XGBoost with 300 trees of depth 6 [@chen2016], both with a learning rate of 0.1. All other hyperparameters were left at the library defaults [@pedregosa2011], and none was tuned. Three reference models frame the results: always predicting Low, a depth-2 decision tree on NLOC alone (a single learned size threshold) and a random forest with class weights inversely proportional to class frequency.

Models were evaluated by stratified 10-fold cross-validation repeated three times (30 folds), with all preprocessing fitted inside each training fold. Because {{pct_low}}% of the functions are Low, accuracy is reported but not used for ranking. We report macro-averaged F1, balanced accuracy and the multiclass Matthews correlation coefficient (MCC) [@gorodkin2004; @chicco2020]:

$$ \begin{gathered} F_1^{\mathrm{macro}} = \frac{1}{3}\sum_{c} \frac{2 P_c R_c}{P_c + R_c},\\ P_c = \frac{\mathit{TP}_c}{\mathit{TP}_c + \mathit{FP}_c}, \quad R_c = \frac{\mathit{TP}_c}{\mathit{TP}_c + \mathit{FN}_c}. \end{gathered} $$ {#eq:f1}

The six models were compared with the Friedman test on fold-wise macro-F1 and the Nemenyi post-hoc test [@demsar2006]. Because folds of repeated cross-validation overlap, these $p$-values are indicative rather than exact. In addition, one stratified 80/20 split ($n$ = {{n_test}} test functions) gives confusion matrices, Clopper–Pearson intervals for per-class recall and exact McNemar tests between pairs of models [@dietterich1998].

## Feature Importance (RQ3)

On the same 80/20 split we compared four views of each input: Pearson and Spearman correlation with CC, the random forest's impurity importance and its permutation importance, measured as the drop in test macro-F1 when the input is shuffled (10 repetitions). Because the three size metrics are strongly correlated, we also permuted them jointly and trained a reduced model that keeps one size metric, in the spirit of AutoSpearman [@jiarpakdee2021].

## Text-Based Replication (RQ4)

We re-implemented the approach of Odeh et al. [@odeh2024]: each function's comment-free source is represented by counts of its character bigrams (case preserved) and classified by Multinomial Naive Bayes with Laplace smoothing. Task A uses their ten classes, CC1 to CC10, on all functions with CC $\leq$ 10, both in the natural distribution (A1) and in a balanced sample of at most 360 functions per class (A2), which matches the size of their curated set. Task B assigns the three risk bands to all functions. Each task was evaluated by stratified 10-fold cross-validation, and A2 also with a single 80/20 split as in the original study. Two references were evaluated on the same functions: the rule that predicts CC as decisions plus one, and a random forest on the five metric inputs. We also trained the bigram model on one language and tested it on the other.

## Generalisation

To test whether the size–risk relationship is language-independent and transfers to unseen code, we trained the random forest on all JavaScript functions and tested it on PHP and vice versa, and we ran leave-one-project-out validation, training on 15 projects and testing on the remaining one.

## Synthetic Twin (RQ5)

The twin models the five numeric metrics (NLOC, CC, tokens, PARAM, length) separately in each stratum defined by language and risk band; a language whose smallest band has fewer than 50 functions is modelled as one stratum. Within a stratum, each column keeps its empirical marginal distribution $F_j$, and dependence is captured by the correlation matrix $\Sigma$ of the normal scores $z_{ij} = \Phi^{-1}(\hat F_j(x_{ij}))$, where $\hat F_j$ uses mid-ranks. A synthetic record is drawn as

$$ \mathbf{z} \sim \mathcal{N}(\mathbf{0}, \Sigma), \qquad x_j = \hat F_j^{-1}(\Phi(z_j)), $$ {#eq:copula}

with $\hat F_j^{-1}$ interpolating between observed values and rounding to integers. Because the metrics are discrete with many ties ({{pct_cc1}}% of the functions have CC = 1), normal scores of mid-ranks understate the dependence; we therefore calibrate $\Sigma$ iteratively until the Spearman matrix of a large synthetic sample matches the observed one, the idea behind the NORTA method [@cario1997]. Sampling is truncated so that the five largest and five smallest values of every column are never reproduced, which protects outlying functions that could be recognised by their size. Simple constraints are enforced (CC, NLOC and tokens at least 1; length at least NLOC), and the risk label is recomputed from the synthetic CC.

To validate the generator without private data, we split the open-source corpus into two stratified halves, fitted the twin on one half and compared it with the other. Fidelity was measured by the Kolmogorov–Smirnov (KS) distance of each column and the largest difference between the real and synthetic Spearman matrices. Utility compared a random forest trained on real data with one trained on synthetic data, both tested on the real holdout (TSTR versus TRTR) [@esteban2017]. Privacy compared the distance from each synthetic record to its closest real training record with the same distance for real holdout records, in standardised log space [@park2018]: if synthetic records were systematically closer than unseen real records, the generator would be copying its training data. We also counted how many training records that occur only once are reproduced exactly. In practice, `python -m ccrisk.synthetic fit` runs where the private metrics are stored and writes only the synthetic table and a report.

# Results

## Dataset

The corpus contains {{n_func}} functions in {{n_files}} files ({{kloc}} kLOC): {{n_js}} in JavaScript and {{n_php}} in PHP. The typical function is small (median NLOC {{nloc_median}}, median CC {{ccn_median}}), and the distributions are heavy-tailed (@tab:desc). The two languages differ in decision density: JavaScript functions reach a given CC with less code (median CC per 10 NLOC {{js_cc_density}} versus {{php_cc_density}} in PHP; the median High-risk function has {{js_high_nloc}} NLOC in JavaScript and {{php_high_nloc}} in PHP).

Table: Descriptive statistics of the function metrics (median / 90th percentile / maximum) {#tab:desc width=column cols=lcc widths=2.2,2.6,2.6}
| Metric | JavaScript | PHP |
|---|---|---|
{{table_desc}}

## RQ1: Correlation and Aggregation

At the function level, CC correlates strongly with all size measures and moderately with MI (@tab:corr). Token count is the strongest single correlate ($\rho$ = {{rho_fun_tok}}), followed by Halstead volume and NLOC. Length shows the clearest disagreement between the two coefficients ($r$ = {{r_fun_len}}, $\rho$ = {{rho_fun_len}}): a few functions span thousands of lines because they wrap nested functions, and these outliers suppress Pearson's $r$ without affecting the ranking. In a linear fit, the best single size metric (token count) explains {{r2_best}}% of the variance of CC, so about {{r2_rest}}% of the variation in CC is not explained by any one size measure.

Table: Correlation of each metric with CC at function level {#tab:corr width=column cols=lcccc widths=1.9,1.5,1.5,1.3,1.3}
| Metric | Pearson $r$ | Spearman $\rho$ | $\rho$ JS | $\rho$ PHP |
|---|---|---|---|---|
{{table_corr}}
Note: $n$ = {{n_func}} (JS: {{n_js}}; PHP: {{n_php}}). All 95% confidence intervals are narrower than $\pm${{max_ci_halfwidth}} and all $p < 10^{-10}$.

@tab:levels and @fig:agg reproduce the base study's design at three levels. The correlation between CC and NLOC rises from {{r_fun_loc}} for functions to {{r_file_loc}} for files and {{r_proj_loc}} for projects, close to the 0.978 reported by De Silva et al. for programs [@desilva2023]. The near-perfect program-level correlation is therefore real but uninformative: summing CC and NLOC over many functions produces two measures of how much code a project contains. The CC–MI correlation behaves differently: it is moderate for functions ($\rho$ = {{rho_fun_mi}}), strong in rank for files ($\rho$ = {{rho_file_mi}}, but $r$ = {{r_file_mi}} because file-level MI is clipped at zero for large files), and absent for projects ($r$ = {{r_proj_mi}}, 95% CI {{r_proj_mi_ci}}), where MI is an average and CC a sum.

Table: CC versus lines of code and versus MI at three aggregation levels, compared with De Silva et al. {#tab:levels width=column cols=llrcc widths=1.2,1.2,1.0,2.4,1.2}
| Level | Pair | $n$ | Pearson $r$ | Spearman $\rho$ |
|---|---|---|---|---|
{{table_levels}}
Note: Program level of De Silva et al. [@desilva2023]: $n$ = 10 Python programs, $r$ = 0.978 (CC vs lines of code) and $r$ = $-0.887$ (CC vs MI).

![CC against NLOC at the function, file and project levels (logarithmic axes; coefficients computed on raw values). Aggregation turns a strong but noisy function-level relationship into an almost perfect one.](aggregation){#fig:agg width=page}

The partial correlations explain the CC–MI association (@fig:mi). Removing the CC term from MI barely changes the correlation ($\rho$ = {{rho_mi_nocc}} instead of {{rho_fun_mi}}), so the association does not come from CC's direct contribution to the formula. Holding NLOC and Halstead volume constant reduces it to $\rho$ = {{partial_mi}}. In other words, MI and CC are related almost entirely because both grow with size. By contrast, CC keeps a small positive association with NLOC when token count is held constant ($\rho$ = {{partial_nloc_tokens}}).

![Spearman correlations with CC, raw and partial. The association between CC and MI is carried by the size terms in MI: removing CC from the formula changes little, while holding size constant removes almost all of it.](mi_decomposition){#fig:mi width=column}

**Answer to RQ1.** CC is strongly associated with size at the function level ($\rho$ = {{rho_fun_loc}} with NLOC, {{rho_fun_tok}} with tokens), but size explains about {{r2_best}}% of its variance, not the 96% suggested by program-level studies. Correlations near 0.98 appear only after aggregation, and the CC–MI association is almost entirely a shared dependence on size.

## RQ2: Classifying Risk Bands

@tab:cv summarises the cross-validation results. All six models exceed 91% accuracy, but so does the majority baseline ({{maj_acc}}%), and a single NLOC threshold learned by a depth-2 tree reaches {{nloc_acc}}%. Accuracy therefore hides almost everything of interest. Macro-F1 separates the models: gradient boosting is best ({{gb_f1}} $\pm$ {{gb_f1_sd}}), XGBoost, the SVM and the random forest follow within 0.015 of it, and Naive Bayes and the decision tree trail. The Friedman test rejects equal performance ($\chi^2_F$ = {{friedman_chi2}}, $p$ = {{friedman_p}}), and the Nemenyi critical difference of {{cd}} average ranks separates gradient boosting from the random forest, the SVM, Naive Bayes and the decision tree, but not from XGBoost (@fig:cvbox and @fig:cv).

Table: Repeated 10-fold cross-validation (3 × 10 folds; mean $\pm$ standard deviation) {#tab:cv width=page cols=lcccccc widths=2.8,1.4,1.4,1.4,1.4,1.4,1.4}
| Model | Accuracy | Macro-F1 | Balanced acc. | MCC | Medium recall | High recall |
|---|---|---|---|---|---|---|
{{table_cv}}

![Fold-wise macro-F1 of the six compared models (blue) and three reference models (grey), sorted by median.](classifier_cv){#fig:cvbox width=column scale=0.94}

![Critical-difference diagram of the six compared models (average Friedman ranks over 30 folds; lower is better). Models joined by a bar are not significantly different at $\alpha$ = 0.05 (Nemenyi).](cd_diagram){#fig:cv width=column}

The per-class results show where the difficulty lies. Low functions are recognised reliably by every model (recall {{low_recall_min}}–{{low_recall_max}}), and High functions reasonably well ({{high_recall_min}}–{{high_recall_max}}). Medium functions are the problem: the four strongest models find only {{med_recall_min}}–{{med_recall_max}} of them and confuse the rest mostly with Low (@fig:conf). The depth-2 NLOC tree rarely predicts Medium (mean recall {{nloc_med_recall}}) yet finds {{nloc_high_recall}}% of High functions, which shows that a large part of the High band is simply long functions. Naive Bayes and the class-balanced random forest recover {{nb_med_recall}}% and {{rfb_med_recall}}% of the Medium functions, at the price of more false alarms among Low functions; this reflects a different operating point more than a better model, and the right choice depends on the cost of reviewing a false alarm.

![Row-normalised confusion matrices on the held-out 20% ($n$ = {{n_test}}) for (a) gradient boosting, the best model by macro-F1, and (b) Naive Bayes, the model with the highest Medium recall.](confusion){#fig:conf width=column}

On the held-out split, exact McNemar tests confirm the ranking: gradient boosting is correct on significantly more functions than the random forest ({{mcn_gb_counts}}, $p$ = {{mcn_gb_p}}), whereas the differences between the random forest and the SVM ($p$ = {{mcn_svm_p}}) and XGBoost ($p$ = {{mcn_xgb_p}}) are not significant at 0.05.

**Answer to RQ2.** Size and interface metrics predict the risk band with about {{best_acc}}% accuracy and macro-F1 up to {{best_f1}}, a real but modest gain over a single size threshold. Tree ensembles are best, with gradient boosting significantly ahead of most alternatives. The Medium band, functions with CC between 11 and 20, cannot be reliably separated from Low by size alone.

## RQ3: Feature Importance Versus Correlation

The three views agree on the ranking (@tab:imp, @fig:imp). Token count is first by Spearman correlation, impurity importance and permutation importance, followed by NLOC and length; PARAM and the language indicator contribute little. Kendall's $\tau$ between the Spearman ranking and the impurity ranking is {{tau_rho_imp}}, and {{tau_rho_perm}} with the permutation ranking. The individual permutation importances understate the role of size, because the forest can fall back on a correlated size metric when one is shuffled: permuting all three size metrics together lowers macro-F1 by {{group_drop}}, to roughly the level of the majority baseline. Size metrics are not interchangeable, however. A model with NLOC as its only size metric reaches macro-F1 {{f1_reduced}}, and one with token count alone {{f1_tokens}}, against {{f1_full}} with all inputs: token density per line carries information that a single size measure lacks. PARAM and the language indicator matter least in the pooled model, although language matters when a model is transferred between languages (Section IV-F).

Table: Correlation with CC and random-forest importance of each input {#tab:imp width=column cols=lccc widths=2.0,1.6,1.6,1.9}
| Input | Spearman $\rho$ (rank) | Impurity (rank) | Permutation (rank) |
|---|---|---|---|
{{table_imp}}
Note: Permutation importance is the mean drop in held-out macro-F1 over 10 shuffles ($\pm$ standard deviation).

![Three views of each input: (a) Spearman correlation with CC, (b) impurity importance and (c) permutation importance of the random forest, with standard deviations over 10 shuffles.](importance){#fig:imp width=column}

**Answer to RQ3.** Correlation analysis and model importance agree on the ranking (token count, NLOC, length), so for these metrics the importance analysis adds little beyond correlation. What it adds is a warning against reading individual importances of correlated metrics: jointly, size accounts for almost all of the predictive power.

## RQ4: Text-Based Estimation of CC

@tab:text and @fig:text summarise the replication. On the balanced CC1–CC10 sample (A2), which resembles the curated set of Odeh et al., the bigram model assigns {{mnb_a2_acc}}% of the functions to the correct level, against 10% expected by chance, and {{mnb_ho_acc}}% on a single 80/20 split, far from the reported 97.3%. On the natural distribution (A1) its accuracy of {{mnb_a1_acc}}% comes mostly from the dominant class CC1 (recall {{mnb_a1_cc1_recall}}), and its macro-F1 is {{mnb_a1_f1}}. Even when an error of one level is accepted, it is right for only {{mnb_a1_within1}}% (A1) and {{mnb_a2_within1}}% (A2) of the functions. The random forest on size metrics is better in every task but also far from exact ({{rf_a2_acc}}% on A2), as RQ1 leads one to expect. Counting decision keywords, by contrast, is correct for {{rule_a1_acc}}% (A1) and {{rule_a2_acc}}% (A2) of the functions and assigns the risk bands with {{rule_b_acc}}% accuracy and macro-F1 {{rule_b_f1}} (task B), where the bigram model reaches {{mnb_b_acc}}% accuracy, less than always predicting Low, and macro-F1 {{mnb_b_f1}}.

Table: Text-based replication of Odeh et al. (10-fold CV unless stated; accuracy / macro-F1) {#tab:text width=column cols=lrccc widths=2.3,1.0,1.5,1.5,1.5 sep=2.5pt}
| Task | $n$ | Rule | Bigram MNB | RF metrics |
|---|---|---|---|---|
{{table_text}}
Note: Rule: CC estimated as decision keywords plus one. JS $\rightarrow$ PHP: trained on JavaScript, tested on PHP. Bigram MNB: character bigrams with Multinomial Naive Bayes [@odeh2024]. RF metrics: random forest on NLOC, tokens, length, PARAM and language. A2 holdout: one stratified 80/20 split, as in the original study.

![Accuracy and macro-F1 of the rule-based count, the character-bigram Naive Bayes model and the random forest on metrics for the three tasks.](text_model){#fig:text width=column}

Two properties of the representation explain the gap. Bigram counts grow with the length of a function and reflect naming and formatting conventions, so a model that treats each bigram as independent evidence learns mostly size and style rather than control flow. And the keywords that define CC are short, so their bigrams also occur inside ordinary identifiers (`if` in `modified`, `or` in `error`) and are diluted by unrelated text. The model also learns language-specific surface patterns: trained on one language and tested on the other, its macro-F1 for the risk bands falls to {{mnb_xl_js_php}} (JavaScript to PHP) and {{mnb_xl_php_js}} (PHP to JavaScript).

**Answer to RQ4.** No. On real functions the character-bigram classifier is far less accurate than reported ({{mnb_a2_acc}}% on a balanced ten-level sample) and is outperformed by a size-based model and, by a wide margin, by counting decision keywords, which is how CC is defined. Learning CC from text is not useful when the counting rule is available; machine learning is better aimed at outcomes that cannot be computed directly, such as maintenance effort or defects.

## Generalisation Across Languages and Projects

Within each language the random forest performs similarly (macro-F1 {{within_js_f1}} for JavaScript and {{within_php_f1}} for PHP; @tab:gen). Transfer between languages is asymmetric. A model trained on JavaScript keeps its macro-F1 on PHP ({{xl_js_php_f1}}), whereas a model trained on PHP falls to {{xl_php_js_f1}} on JavaScript because it misses most High-risk JavaScript functions: JavaScript reaches the same CC with less code (Section IV-A), so size thresholds learned on PHP are too high for it. Leave-one-project-out validation gives a median macro-F1 of {{lopo_median}} (@fig:lopo), below the pooled cross-validation result of {{rf_pooled_f1}}. Among the {{lopo_big_k}} projects with at least 1,000 functions, macro-F1 ranges from {{lopo_big_min}} to {{lopo_big_max}}. The lowest values belong to small projects with one or two Medium or High functions, for which macro-F1 is unstable, and to Laravel, whose {{laravel_n}} mostly short methods include only {{laravel_high}} High-risk functions. Macro-F1 also counts a band that a held-out project lacks as zero, as for monolog, which has no High functions; MCC, which is not affected, has a median of {{lopo_mcc_median}}. Pooled cross-validation therefore overestimates how well a model trained on other code will rank the functions of a new code base, which is the realistic use case.

Table: Random forest across languages (macro-F1 / MCC / Medium recall / High recall) {#tab:gen width=column cols=lcccc widths=2.6,1.2,1.2,1.3,1.2}
| Setting | Macro-F1 | MCC | Med. rec. | High rec. |
|---|---|---|---|---|
{{table_gen}}

![Leave-one-project-out macro-F1 of the random forest; the number of functions of each held-out project is given in parentheses. The vertical line is the pooled cross-validation result.](lopo){#fig:lopo width=column}

## RQ5: Synthetic Twin

Fitted on one half of the corpus ({{syn_n}} functions), the twin reproduced the marginal distributions closely: the KS distance was at most {{syn_ks_max3}} for any metric and below 0.01 for all metrics except length (@tab:syn, @fig:syn). The largest difference between the real and synthetic Spearman matrices was {{syn_rho_diff}}, so correlation analyses such as RQ1 give the same answers on the twin, and the risk-band proportions were preserved. A random forest trained on the synthetic half and tested on the real holdout matched one trained on real data (macro-F1 {{syn_tstr_f1_3}} versus {{syn_trtr_f1_3}}; MCC {{syn_tstr_mcc}} versus {{syn_trtr_mcc}}). Both design choices mattered: a single copula per language lowered the TSTR macro-F1 to {{abl_lang_f1}} and Medium recall to {{abl_lang_med}}, because it smooths away the band-specific relation between size and CC, and without calibration the largest correlation difference was {{abl_band_rho}}. On privacy, synthetic records were not closer to the training records than unseen real records were. Because many small functions share identical metrics, {{syn_exact_hold}}% of the real holdout functions have an exact metric twin in the training half; only {{syn_exact_syn}}% of the synthetic records do, and the synthetic data reproduce {{syn_unique_syn}}% of the training records that occur only once, against {{syn_unique_hold}}% for the real holdout.

Table: Validation of the synthetic twin on the open-source corpus (fitted on one half, compared with the other) {#tab:syn width=column cols=llc widths=1.1,3.9,1.6 sep=3pt}
| Aspect | Measure | Value |
|---|---|---|
{{table_syn}}
Note: TRTR / TSTR: random forest trained on real / synthetic data, tested on the real holdout. DCR: distance to the closest training record. Unique records: share of the training records that occur only once and are reproduced exactly. $\Delta\rho$: largest difference between the real and synthetic Spearman matrices.

![Synthetic twin: empirical distribution functions of (a) CC and (b) NLOC for the real training half and its synthetic twin, and (c) distance to the closest real training record for synthetic records and for real holdout records.](synthetic){#fig:syn width=page}

**Answer to RQ5.** Yes, for the purposes of this study. The stratified and calibrated Gaussian-copula twin preserved distributions, rank correlations, class balance and predictive utility, and it reproduced fewer real records than an independent real sample does. It is a practical way to share the statistical shape of private metrics, with the caveat that its privacy protection is empirical (Section V-C).

# Discussion

## Revisiting the Base Studies

Our results reconcile the two base studies with the older literature rather than contradicting them. The correlation of 0.978 between CC and lines of code reported by De Silva et al. [@desilva2023] reappears in our data at the file and project levels ({{r_file_loc}} and {{r_proj_loc}}); it is a property of aggregation, as Landman et al. argued [@landman2016], and not evidence that CC and size measure the same thing in individual functions. Their CC–MI correlation of $-0.887$ is likewise reproduced in rank at the file level ({{rho_file_mi}}), but our function-level analysis shows that it is explained by the size terms of MI. Studies that correlate CC with MI should therefore control for size, and studies that report program-level correlations should state that the unit of analysis is not the function.

The 97.3% accuracy of Odeh et al. [@odeh2024] is not reproduced on real functions, and the task itself does not call for learning: CC is defined by decision keywords, which a rule counts with {{rule_exact}}% exact agreement and without any training data. The curated samples of the original study are short, regular programs whose CC is visible in a few characteristic bigrams, whereas real functions mix control flow with naming, formatting and size variation. Text-based estimators of CC should be evaluated on real functions and against the counting rule before they are used.

## Implications

For practitioners, the results support CC thresholds as a cheap screen but not as an independent signal: most High functions are simply long, and the Medium band needs CC itself, because size cannot separate it. A team that wants a single threshold for review can catch most High-risk functions with a size limit alone (a learned NLOC threshold found {{nloc_high_recall}}% of them, at a precision of {{nloc_high_prec}} against {{gb_high_prec}} for gradient boosting); a team that relies on Medium warnings should compute CC rather than predict it. For researchers, three practices follow: report the aggregation level and rank correlations with confidence intervals; control for size before attributing quality effects to complexity metrics [@elemam2001; @gil2017]; and evaluate classifiers on imbalanced risk bands with macro-F1 or MCC, per-class recall and trivial baselines rather than accuracy alone. For organisations whose metrics are confidential, the synthetic twin offers a way to share the statistical shape of their data, with validation that can be run in-house before release.

## Threats to Validity

*Construct validity.* CC, NLOC, tokens and parameters come from Lizard, whose parsers are heuristic; our independent decision count agrees with it for {{rule_exact}}% of the functions. Halstead counts come from our own tokenizer and may differ from other tools in absolute value, but MI enters only RQ1, where the partial-correlation result is large and robust to small measurement differences. The SEI bands are conventions; other thresholds would change the class balance but not the size effects.

*Internal validity.* We did not tune the classifiers' hyperparameters. Tuning can change rankings [@tantithamthavorn2019], so the order of the four strongest models, which lie within 0.015 macro-F1 of each other, should not be over-interpreted; the conclusions that matter here, the gap to the trivial baselines and the difficulty of the Medium band, hold for all six models. The Friedman and Nemenyi tests on overlapping folds are optimistic, so we also report McNemar tests on an independent split. Deduplication removes exact copies only; near-duplicates within a project may make cross-validation slightly optimistic, which the leave-one-project-out results bound.

*External validity.* The corpus contains 16 open-source projects in two languages. The projects differ in domain and size, and leave-one-project-out results show how much individual projects vary, but proprietary code, other languages and generated code may behave differently. The synthetic twin is designed to make such comparisons possible without sharing private code.

*Conclusion validity.* With tens of thousands of functions almost every correlation is statistically significant, so we interpret effect sizes and confidence intervals rather than $p$-values. The project-level analysis has only 16 points and wide intervals, which is part of our argument against drawing conclusions at that level.

*Privacy.* The twin's privacy evaluation is empirical. Distances to the closest record and exact-reproduction rates show that the synthetic records are not copies, but they do not provide a formal guarantee such as differential privacy [@dwork2014], and synthetic data can still leak information about outliers or about whether a record was in the training data [@stadler2022]. Tail truncation reduces the first risk. Organisations with strict requirements should use a differentially private generator and run the same validation.

# Conclusion

We revisited the relationship between cyclomatic complexity, size and risk with an open corpus of {{n_func}} JavaScript and PHP functions. Correlations near 0.98 between CC and size appear only after aggregation; at the function level size explains about {{r2_best}}% of CC's variance, and the association between CC and the Maintainability Index is almost entirely shared size. Classifiers predict the SEI risk bands from size with high accuracy but only moderate macro-F1, because the Medium band cannot be separated from Low; gradient boosting is the strongest of six models. A character-bigram model does not approach the 97.3% accuracy previously reported and is outperformed by simply counting decision keywords. Finally, a Gaussian-copula twin preserved the distributions and predictive utility of the metrics without reproducing individual records, which makes it possible to add proprietary data to such studies without sharing it. Future work should extend the corpus to more languages and to industrial code shared through synthetic twins, compare CC with cognitive complexity and other metrics on the same functions, and link the risk bands to observed maintenance effort and defects.

# *Acknowledgment*

The authors used Claude (Anthropic), an AI assistant, to help write the analysis code in the accompanying repository, to draft and edit the text of Sections I–VI and to prepare the figures and tables, working from the authors' instructions and the outputs of that code. The authors reviewed, verified and revised all AI-assisted material and take full responsibility for the content of this article. [AUTHORS: check that this statement describes your own use of AI tools accurately; IEEE requires the disclosure.]

# *Data Availability*

The dataset, the analysis code and the scripts that produce every table and figure in this paper are available at {{repo_url}} under the MIT license (code) and CC BY 4.0 (metric tables). The analysed source code is not redistributed; it is regenerated from the pinned commits listed in the repository.

# References

[@mccabe1976]: T. J. McCabe, “A complexity measure,” *IEEE Trans. Softw. Eng.*, vol. SE-2, no. 4, pp. 308–320, Dec. 1976, doi: 10.1109/TSE.1976.233837.
[@watson1996]: A. H. Watson and T. J. McCabe, “Structured testing: A testing methodology using the cyclomatic complexity metric,” Nat. Inst. Standards Technol., Gaithersburg, MD, USA, NIST Special Publication 500-235, 1996.
[@fenton2014]: N. E. Fenton and J. Bieman, *Software Metrics: A Rigorous and Practical Approach*, 3rd ed. Boca Raton, FL, USA: CRC Press, 2014.
[@sei1997]: Software Engineering Institute, “Cyclomatic complexity,” in *C4 Software Technology Reference Guide—A Prototype*, Carnegie Mellon Univ., Pittsburgh, PA, USA, Handbook CMU/SEI-97-HB-001, 1997.
[@krasner2022]: H. Krasner, “The cost of poor software quality in the US: A 2022 report,” Consortium for Information & Software Quality (CISQ), Nov. 2022.
[@shepperd1988]: M. Shepperd, “A critique of cyclomatic complexity as a software metric,” *Softw. Eng. J.*, vol. 3, no. 2, pp. 30–36, Mar. 1988, doi: 10.1049/sej.1988.0003.
[@elemam2001]: K. El Emam, S. Benlarbi, N. Goel, and S. N. Rai, “The confounding effect of class size on the validity of object-oriented metrics,” *IEEE Trans. Softw. Eng.*, vol. 27, no. 7, pp. 630–650, Jul. 2001, doi: 10.1109/32.935855.
[@herraiz2010]: I. Herraiz and A. E. Hassan, “Beyond lines of code: Do we need more complexity metrics?” in *Making Software: What Really Works, and Why We Believe It*, A. Oram and G. Wilson, Eds. Sebastopol, CA, USA: O’Reilly, 2010, pp. 125–141.
[@gil2017]: Y. Gil and G. Lalouche, “On the correlation between size and metric validity,” *Empirical Softw. Eng.*, vol. 22, no. 5, pp. 2585–2611, 2017, doi: 10.1007/s10664-017-9513-5.
[@landman2016]: D. Landman, A. Serebrenik, E. Bouwers, and J. J. Vinju, “Empirical analysis of the relationship between CC and SLOC in a large corpus of Java methods and C functions,” *J. Softw. Evol. Process*, vol. 28, no. 7, pp. 589–618, Jul. 2016, doi: 10.1002/smr.1760.
[@desilva2023]: D. I. De Silva, S. M. D. T. H. Dias, M. E. Katipearachchi, and B. L. O. Sachethana, “The relationship between code complexity and software quality: An empirical study,” 2023. [AUTHORS: add the venue, pages and DOI of this base paper.]
[@odeh2024]: A. H. Odeh, M. Odeh, H. Odeh, and N. Odeh, “Measuring cyclomatic complexity of source code using machine learning,” *Rev. Intell. Artif.*, vol. 38, no. 1, pp. 183–191, Feb. 2024, doi: 10.18280/ria.380118.
[@peters2012]: F. Peters and T. Menzies, “Privacy and utility for defect prediction: Experiments with MORPH,” in *Proc. 34th Int. Conf. Softw. Eng. (ICSE)*, 2012, pp. 189–199, doi: 10.1109/ICSE.2012.6227194.
[@peters2013]: F. Peters, T. Menzies, L. Gong, and H. Zhang, “Balancing privacy and utility in cross-company defect prediction,” *IEEE Trans. Softw. Eng.*, vol. 39, no. 8, pp. 1054–1068, Aug. 2013, doi: 10.1109/TSE.2013.6.
[@lizard]: T. Yin, “Lizard: An extensible cyclomatic complexity analyzer,” version 1.26.1, GitHub. [Online]. Available: https://github.com/terryyin/lizard
[@campbell2018]: G. A. Campbell, “Cognitive complexity: An overview and evaluation,” in *Proc. Int. Conf. Tech. Debt (TechDebt)*, 2018, pp. 57–58, doi: 10.1145/3194164.3194186.
[@halstead1977]: M. H. Halstead, *Elements of Software Science*. New York, NY, USA: Elsevier North-Holland, 1977.
[@oman1992]: P. Oman and J. Hagemeister, “Metrics for assessing a software system’s maintainability,” in *Proc. Conf. Softw. Maintenance (ICSM)*, 1992, pp. 337–344, doi: 10.1109/ICSM.1992.242525.
[@coleman1994]: D. Coleman, D. Ash, B. Lowther, and P. Oman, “Using metrics to evaluate software system maintainability,” *Computer*, vol. 27, no. 8, pp. 44–49, Aug. 1994, doi: 10.1109/2.303623.
[@radon]: M. Lacchia, “Radon: Various code metrics for Python code,” GitHub. [Online]. Available: https://github.com/rubik/radon
[@heitlager2007]: I. Heitlager, T. Kuipers, and J. Visser, “A practical model for measuring maintainability,” in *Proc. 6th Int. Conf. Qual. Inf. Commun. Technol. (QUATIC)*, 2007, pp. 30–39, doi: 10.1109/QUATIC.2007.8.
[@menzies2007]: T. Menzies, J. Greenwald, and A. Frank, “Data mining static code attributes to learn defect predictors,” *IEEE Trans. Softw. Eng.*, vol. 33, no. 1, pp. 2–13, Jan. 2007, doi: 10.1109/TSE.2007.256941.
[@lessmann2008]: S. Lessmann, B. Baesens, C. Mues, and S. Pietsch, “Benchmarking classification models for software defect prediction: A proposed framework and novel findings,” *IEEE Trans. Softw. Eng.*, vol. 34, no. 4, pp. 485–496, Jul./Aug. 2008, doi: 10.1109/TSE.2008.35.
[@ghotra2015]: B. Ghotra, S. McIntosh, and A. E. Hassan, “Revisiting the impact of classification techniques on the performance of defect prediction models,” in *Proc. 37th IEEE/ACM Int. Conf. Softw. Eng. (ICSE)*, 2015, pp. 789–800, doi: 10.1109/ICSE.2015.91.
[@tantithamthavorn2019]: C. Tantithamthavorn, S. McIntosh, A. E. Hassan, and K. Matsumoto, “The impact of automated parameter optimization on defect prediction models,” *IEEE Trans. Softw. Eng.*, vol. 45, no. 7, pp. 683–711, Jul. 2019, doi: 10.1109/TSE.2018.2794977.
[@strobl2007]: C. Strobl, A.-L. Boulesteix, A. Zeileis, and T. Hothorn, “Bias in random forest variable importance measures: Illustrations, sources and a solution,” *BMC Bioinformatics*, vol. 8, Art. no. 25, Jan. 2007, doi: 10.1186/1471-2105-8-25.
[@jiarpakdee2021]: J. Jiarpakdee, C. Tantithamthavorn, and A. E. Hassan, “The impact of correlated metrics on the interpretation of defect models,” *IEEE Trans. Softw. Eng.*, vol. 47, no. 2, pp. 320–331, Feb. 2021, doi: 10.1109/TSE.2019.2891758.
[@nelsen2006]: R. B. Nelsen, *An Introduction to Copulas*, 2nd ed. New York, NY, USA: Springer, 2006.
[@cario1997]: M. C. Cario and B. L. Nelson, “Modeling and generating random vectors with arbitrary marginal distributions and correlation matrix,” Dept. Ind. Eng. Manage. Sci., Northwestern Univ., Evanston, IL, USA, Tech. Rep., 1997.
[@patki2016]: N. Patki, R. Wedge, and K. Veeramachaneni, “The synthetic data vault,” in *Proc. IEEE Int. Conf. Data Sci. Adv. Anal. (DSAA)*, 2016, pp. 399–410, doi: 10.1109/DSAA.2016.49.
[@esteban2017]: C. Esteban, S. L. Hyland, and G. Rätsch, “Real-valued (medical) time series generation with recurrent conditional GANs,” 2017, arXiv:1706.02633.
[@park2018]: N. Park, M. Mohammadi, K. Gorde, S. Jajodia, H. Park, and Y. Kim, “Data synthesis based on generative adversarial networks,” *Proc. VLDB Endow.*, vol. 11, no. 10, pp. 1071–1083, 2018, doi: 10.14778/3231751.3231757.
[@stadler2022]: T. Stadler, B. Oprisanu, and C. Troncoso, “Synthetic data—Anonymisation groundhog day,” in *Proc. 31st USENIX Secur. Symp.*, 2022, pp. 1451–1468.
[@dwork2014]: C. Dwork and A. Roth, “The algorithmic foundations of differential privacy,” *Found. Trends Theor. Comput. Sci.*, vol. 9, nos. 3–4, pp. 211–407, 2014, doi: 10.1561/0400000042.
[@breiman2001]: L. Breiman, “Random forests,” *Mach. Learn.*, vol. 45, no. 1, pp. 5–32, 2001, doi: 10.1023/A:1010933404324.
[@cortes1995]: C. Cortes and V. Vapnik, “Support-vector networks,” *Mach. Learn.*, vol. 20, no. 3, pp. 273–297, 1995, doi: 10.1007/BF00994018.
[@friedman2001]: J. H. Friedman, “Greedy function approximation: A gradient boosting machine,” *Ann. Statist.*, vol. 29, no. 5, pp. 1189–1232, 2001, doi: 10.1214/aos/1013203451.
[@chen2016]: T. Chen and C. Guestrin, “XGBoost: A scalable tree boosting system,” in *Proc. 22nd ACM SIGKDD Int. Conf. Knowl. Discov. Data Mining*, 2016, pp. 785–794, doi: 10.1145/2939672.2939785.
[@pedregosa2011]: F. Pedregosa et al., “Scikit-learn: Machine learning in Python,” *J. Mach. Learn. Res.*, vol. 12, pp. 2825–2830, 2011.
[@gorodkin2004]: J. Gorodkin, “Comparing two K-category assignments by a K-category correlation coefficient,” *Comput. Biol. Chem.*, vol. 28, nos. 5–6, pp. 367–374, 2004, doi: 10.1016/j.compbiolchem.2004.09.006.
[@chicco2020]: D. Chicco and G. Jurman, “The advantages of the Matthews correlation coefficient (MCC) over F1 score and accuracy in binary classification evaluation,” *BMC Genomics*, vol. 21, Art. no. 6, 2020, doi: 10.1186/s12864-019-6413-7.
[@demsar2006]: J. Demšar, “Statistical comparisons of classifiers over multiple data sets,” *J. Mach. Learn. Res.*, vol. 7, pp. 1–30, 2006.
[@dietterich1998]: T. G. Dietterich, “Approximate statistical tests for comparing supervised classification learning algorithms,” *Neural Comput.*, vol. 10, no. 7, pp. 1895–1923, 1998, doi: 10.1162/089976698300017197.
[@madi2013]: A. Madi, O. K. Zein, and S. Kadry, “On the improvement of cyclomatic complexity metric,” *Int. J. Softw. Eng. Appl.*, vol. 7, no. 2, pp. 67–82, 2013.
[@thathsarani2024]: N. N. Thathsarani, “A comprehensive software complexity metric based on cyclomatic complexity,” in *Proc. 4th Int. Conf. Sci. Inf. Technol. Smart Admin. (ICSINTESA)*, 2024, pp. 90–95.
[@buddhadasa2024]: L. Buddhadasa, “An improved software complexity metric based on cyclomatic complexity,” in *Proc. 8th Int. Conf. Bus. Inf. Manage. (ICBIM)*, 2024. [AUTHORS: add pages and DOI.]
[@kataieva2025]: Y. Kataieva and M. Nemec, “Determining software quality using code analysis metrics,” in *Proc. 29th Int. Conf. Inf. Technol. (IT)*, 2025. [AUTHORS: add pages and DOI.]
[@esposito2025]: M. Esposito, A. Janes, T. Kilamo, and V. Lenarduzzi, “Early career developers’ perceptions of code understandability: A study of complexity metrics,” *IEEE Access*, vol. 13, pp. 135027–135042, 2025, doi: 10.1109/ACCESS.2025.3585777.
[@ogunrinde2021]: M. Ogunrinde and O. Akinola, “A multilanguage complexity measurement tool for code quality assessment of software using cyclomatic complexity approach,” *J. Natural Sci. Eng. Technol.*, vol. 20, no. 1, pp. 24–36, 2021.
[@alfawareh2025]: H. Al-Fawareh and H. M. Al-Shdaifat, “Investigating AI-generated code on the impact on software efficiency code quality factor,” in *Sustainable Data Management: Navigating Big Data, Communication Technology, and Business Digital Leadership*, vol. 1. Cham, Switzerland: Springer, 2025, pp. 89–97. [AUTHORS: add the editors.]
[@ali2024]: M. Ali, T. Mazhar, A. Al-Rasheed, T. Shahzad, Y. Y. Ghadi, and M. A. Khan, “Enhancing software defect prediction: A framework with improved feature selection and ensemble machine learning,” *PeerJ Comput. Sci.*, vol. 10, Art. no. e1860, Feb. 2024, doi: 10.7717/peerj-cs.1860.
[@li2025]: T. Li, Z. Wang, and P. Shi, “Within-project and cross-project defect prediction based on model averaging,” *Sci. Rep.*, vol. 15, Art. no. 6390, Feb. 2025, doi: 10.1038/s41598-025-90832-4.
[@abdu2024]: A. Abdu et al., “Semantic and traditional feature fusion for software defect prediction using hybrid deep learning model,” *Sci. Rep.*, vol. 14, Art. no. 14771, Jul. 2024, doi: 10.1038/s41598-024-65639-4.
[@cernau2025]: L. D. Cernau, L. Diosan, and C. Serban, “Unveiling hybrid cyclomatic complexity: A comprehensive analysis and evaluation as an integral feature in automatic defect prediction models,” 2025, arXiv:2504.00477.

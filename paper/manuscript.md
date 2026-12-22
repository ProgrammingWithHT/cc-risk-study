---
title: Cyclomatic Complexity Risk in JavaScript and PHP: A Reproducible Correlation and Machine-Learning Study With a Privacy-Preserving Synthetic Twin
authors: Hamza Tahir Chaudhary, Abqa Javed
affiliation: H. T. Chaudhary and A. Javed are with the Department of Computer Science, University of Engineering and Technology, Lahore, Pakistan (e-mail: hamzach3163@gmail.com; abqa.javed@uet.edu.pk). [AUTHOR: check A. Javed's department and the funding statement; add ORCID iDs if asked.]
thanks: This research received no external funding. Data and code: {{repo_url}}. (Corresponding author: Hamza Tahir Chaudhary.)
running: Chaudhary and Javed: Cyclomatic Complexity Risk in JavaScript and PHP
---

::: abstract
Cyclomatic complexity (CC) is widely used to flag functions that are hard to test, yet it has long been suspected of measuring little more than size. Two recent studies sharpen this question. One reported a correlation of 0.98 between CC and lines of code in ten Python programs, and the other reported 97.3% accuracy for a Naive Bayes model that estimates CC from character bigrams. This study repeats both designs on {{n_func}} functions from 16 open-source JavaScript and PHP projects and adds a synthetic twin for sharing proprietary metrics without disclosing them. The near-perfect correlation appears only after aggregation: CC correlates with non-comment lines at $r$ = {{r_fun_loc}} for functions, {{r_file_loc}} for files and {{r_proj_loc}} for projects. Its association with the Maintainability Index ($\rho$ = {{rho_fun_mi}}) nearly disappears when size is held constant (partial $\rho$ = {{partial_mi}}). The best of six classifiers assigns the Low, Medium and High risk bands with {{best_acc}}% accuracy, only {{acc_gain}} points more than always predicting Low. Its macro-F1 of {{best_f1}} (gradient boosting) points to the Medium band, of which the strongest models recover only {{med_recall_min}}–{{med_recall_max}}. On a balanced CC1–CC10 sample the bigram model is correct for {{mnb_a2_acc}}% of the functions, whereas counting decision keywords gives Lizard's CC for {{rule_exact}}% of all functions. A Gaussian-copula twin stratified by risk band kept the distributions, correlations and predictive utility of the data (macro-F1 {{syn_tstr_f1}} versus {{syn_trtr_f1}}) and matched training records less often than real holdout records did. All data and code are openly available.
:::

::: keywords
Cyclomatic complexity, software metrics, maintainability index, machine learning, replication, synthetic data, privacy, JavaScript, PHP
:::

# Introduction

Cyclomatic complexity (CC) is the number of linearly independent paths through a function [@mccabe1976]. It is cheap to compute and easy to explain, so almost every static analyser reports it, and teams often use it to decide which functions need more tests or should be refactored [@watson1996; @fenton2014]. A common rule maps CC to risk bands: up to 10 is simple and low risk, 11 to 20 is moderate, 21 to 50 is high and anything above 50 is considered untestable [@sei1997]. Since poorly maintainable code is costly [@krasner2022], it matters whether rules of this kind can be trusted.

The metric has been questioned for a long time. Shepperd argued that CC is often little more than a proxy for program size [@shepperd1988], and later studies found that many complexity metrics add little once size is known [@elemam2001; @herraiz2010; @gil2017]. Landman et al. analysed a large corpus of Java methods and C functions and found that CC and size are far less correlated for single functions than for aggregated code [@landman2016]. Whether CC adds anything beyond size therefore depends on the level at which it is measured.

Two recent studies, used here as base papers, approach the question from opposite sides. De Silva et al. measured ten Python programs with Radon and reported Pearson correlations of 0.978 between CC and lines of code and $-0.887$ between CC and the Maintainability Index (MI) [@desilva2023]. Odeh et al. trained a Multinomial Naive Bayes classifier on character bigrams of 3,598 Java, Python and C++ samples and reported 97.3% accuracy in assigning CC levels 1 to 10 [@odeh2024]. Both are strong claims, but they rest on small or curated samples, a single aggregation level or a single train–test split. Neither study compares its result with the obvious alternatives, which are summing function sizes and counting decision keywords the way static analysers do.

Data access was a further problem. The first version of this analysis used metrics from a company's production JavaScript and PHP code. Company policy does not allow that data to be shared, so nobody else could reproduce the results, a common situation in industrial software analytics [@peters2012; @peters2013].

This paper deals with the three problems together. The proprietary data are replaced by {{n_func}} functions from 16 open-source projects pinned to release commits, and a synthetic-twin generator is provided with which a company can share the statistical shape of its private metrics without sharing the metrics themselves. Five research questions guide the study:

- **RQ1.** How strongly are size, interface and maintainability metrics associated with CC, and how does this depend on the level of aggregation?
- **RQ2.** How accurately can common classifiers assign the SEI risk bands from size and interface metrics, overall and for each band?
- **RQ3.** Do correlation analysis and model-based feature importance agree on which metrics drive the risk prediction?
- **RQ4.** Does a character-bigram classifier estimate CC better than counting decision keywords?
- **RQ5.** Can a synthetic twin of a metrics table keep its distributions and its usefulness for RQ1–RQ3 without disclosing its records?

The main contributions are (i) an open, deduplicated function-level dataset of JavaScript and PHP code with pinned provenance; (ii) a replication of the correlation design of De Silva et al. at three aggregation levels, with rank correlations, confidence intervals and partial correlations; (iii) a comparison of six classifiers under repeated cross-validation, reported per class, tested for significance and set against majority and size-only baselines; (iv) a replication of the text-based approach of Odeh et al. against a keyword-counting rule; (v) a validated Gaussian-copula twin for private metrics; and (vi) a repository that regenerates every number, table and figure in this paper.

Section II reviews related work, Section III describes the study design, Section IV presents the results, Section V discusses them and the threats to validity, and Section VI concludes.

# Background and Related Work

## Cyclomatic Complexity and Its Thresholds

For a control-flow graph with $E$ edges, $N$ nodes and $P$ connected components, McCabe defined

$$ \mathrm{CC} = E - N + 2P, $$ {#eq:cc}

which, for a single structured function, equals the number of decision points plus one [@mccabe1976]. Tools such as Lizard [@lizard] count `if`, `for`, `while`, `case` and `catch`, the Boolean operators `&&` and `||` and the ternary operator. McCabe suggested 10 as an upper limit, which NIST adopted in its structured-testing methodology [@watson1996], and the SEI added the bands used in this paper [@sei1997]. The metric also has well-known weaknesses. It treats all decisions alike, ignores nesting and data flow, and gives a high score to regular `switch`-based code.

Several authors have extended CC. Madi et al. added intra- and inter-module coupling with their Total and Coupled Cyclomatic Complexity [@madi2013]. Thathsarani [@thathsarani2024] and Buddhadasa [@buddhadasa2024] proposed enhanced versions that also count statements, inputs and outputs, and evaluated them on small datasets. Kataieva and Němec combined CC with a Relative Complexity Index (RCI) and an Interaction Complexity (IC) measure to detect code smells in object-oriented systems [@kataieva2025]. Cognitive complexity aims at understandability rather than testability [@campbell2018]. In a study in which 216 early-career developers rated 12 Java classes, both metrics turned out to be only modest predictors of perceived understandability, and the predictive power of CC dropped substantially once class size was controlled [@esposito2025]. On the tool side, Ogunrinde and Akinola built a multi-language CC tool that maps functions to risk levels [@ogunrinde2021], and Al-Fawareh and Al-Shdaifat used static quality metrics to compare AI-generated with human-written code [@alfawareh2025].

## Cyclomatic Complexity Versus Size

Size confounds most software metrics. When it is controlled, many apparent relations between metrics and quality become weaker or disappear [@elemam2001; @gil2017]. For CC, the reported correlations with lines of code range from moderate to almost perfect. Landman et al. showed that a large part of this spread is caused by aggregation, since over files or whole systems both quantities are sums over the same functions [@landman2016]. De Silva et al. computed CC, lines of code and MI for ten Python programs with Radon and reported program-level Pearson correlations of 0.978 between CC and lines of code and $-0.887$ between CC and MI [@desilva2023]. With only ten programs, the confidence interval of such a coefficient is wide, and sums over whole programs say little about the individual functions that developers actually refactor.

## The Maintainability Index

The MI combines Halstead volume $V$ [@halstead1977], CC and lines of code $L$, optionally with the percentage of comment lines $C$, into a single score [@oman1992; @coleman1994]. This study uses the variant implemented in Radon [@radon], rescaled to 0–100:

$$ \begin{aligned} \mathrm{MI} &= \max\left(0,\ \tfrac{100}{171}\,M\right),\\ M &= 171 - 5.2\ln V - 0.23\,\mathrm{CC}\\ &\quad - 16.2\ln L + 50\sin\sqrt{2.46\,C}, \end{aligned} $$ {#eq:mi}
Word: $$ \begin{gathered} \mathrm{MI} = \max(0,\ \tfrac{100}{171}M),\\ M = 171 - 5.2\ln V - 0.23\,\mathrm{CC}\\ -\ 16.2\ln L + 50\sin\sqrt{2.46C}, \end{gathered} $$

where $C$ is converted to radians, as in Radon. Because $V$ and $L$ both grow with size, CC and MI would be correlated even if CC carried no information of its own. Heitlager et al. criticised the index for this reason, since a score that mixes several measures is hard to trace back to its causes [@heitlager2007]. A correlation between CC and MI, as computed by De Silva et al., is therefore partly a correlation between CC and size.

## Machine Learning on Code Metrics

Static code metrics are standard inputs for defect prediction. Simple learners such as Naive Bayes do well in that setting [@menzies2007], the differences among the best classifiers are often small [@lessmann2008; @ghotra2015], and hyperparameter tuning can matter [@tantithamthavorn2019]. Recent studies combine learners and feature types. Ali et al. used a voting ensemble of random forest, support vector machine and Naive Bayes with genetic-algorithm feature selection [@ali2024]; Li et al. averaged XGBoost and LightGBM models for within- and cross-project prediction [@li2025]; Abdu et al. fused semantic and traditional features in a hybrid deep model [@abdu2024]; and Cernau et al. evaluated a hybrid CC that adds inherited complexity as a defect-prediction feature [@cernau2025]. Models trained on correlated metrics are hard to interpret, because impurity-based importance is biased [@strobl2007] and collinear metrics share or swap importance; for this reason such metrics are usually removed before a model is interpreted [@jiarpakdee2021]. Odeh et al. applied machine learning to CC itself. They represented each source sample by the counts of its character bigrams and trained Multinomial Naive Bayes to assign one of ten CC levels, reporting 97.3% accuracy on a curated sample with one train–test split [@odeh2024]. As CC is defined by counting decision tokens, a model of this kind should at least be compared with counting them directly.

## Privacy-Preserving Sharing of Software Data

Industrial metrics are often confidential. Peters and Menzies proposed MORPH, a method that perturbs defect data so that it stays useful for prediction [@peters2012], and later combined it with data minimisation in LACE [@peters2013]. Synthetic data are another option: a generative model is fitted to the private table and only samples drawn from it are released. Gaussian copulas keep the marginal distribution of each column and model the dependence between columns through the correlation of normal scores [@nelsen2006], and they are often used for tabular data [@patki2016]. Synthetic data are usually judged on fidelity, on utility, which is often measured by training on synthetic data and testing on real data (TSTR) [@esteban2017], and on privacy, for example through the distance from each synthetic record to its closest real record (DCR) [@park2018]. These empirical checks are not a formal guarantee [@stadler2022; @dwork2014], a point taken up again in Section V.

## Summary

@tab:related compares the studies closest to this one, and its last column notes what each of them leaves open for the questions asked here. To our knowledge, no earlier study combines function-level and aggregated correlations with size control, a statistically tested comparison of several classifiers against simple baselines, a reproduction of a text-based CC model against the counting rule, and a way to include proprietary metrics without sharing them.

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
| Kataieva and Němec [@kataieva2025] | 2025 | CC with RCI and IC to detect code smells | Object-oriented systems | Object-oriented code only |
| Al-Fawareh and Al-Shdaifat [@alfawareh2025] | 2025 | Static metrics of AI-generated vs. human-written code | Few case studies | Small sample |
| Esposito et al. [@esposito2025] | 2025 | CC vs. cognitive complexity as predictors of understandability | 216 developers rating 12 Java classes | Understandability, not risk; CC weakens once size is controlled |
| Peters et al. [@peters2012; @peters2013] | 2012–13 | Privacy-preserving sharing of defect data (MORPH, LACE) | Cross-company defect datasets | Defect data only; no synthetic copy of complexity metrics |
| This study | 2026 | Correlation at three levels with size control; six classifiers with significance tests; text-model replication; synthetic twin | {{n_func}} functions from 16 open-source JavaScript and PHP projects | — |

# Study Design

@fig:pipeline gives an overview of the study. All steps are implemented in the accompanying repository and can be run with one command; the random seed is fixed at 42. The analysis used Python {{py_ver}}, scikit-learn {{sk_ver}} [@pedregosa2011] and XGBoost {{xgb_ver}}, with all package versions pinned.

![Overview of the study. Function metrics are extracted from 16 pinned open-source projects and feed four analyses (RQ1–RQ4). The synthetic twin (RQ5) is fitted on the machine that holds the private metrics and was validated on the open-source corpus.](pipeline){#fig:pipeline width=page}

## Corpus

Eight JavaScript and eight PHP projects were selected (@tab:projects). All of them are widely used, actively maintained and openly licensed, and all keep their production code in separate directories. They include libraries, frameworks, tools and one large application per language, so that the results do not depend on a single style of code. Each project was cloned at its latest release tag in December 2026, and the commit hash was recorded. Only production directories and only files in the project's language were analysed. Tests, examples, documentation, build output, vendored dependencies, minified or bundled files and the third-party libraries that WordPress ships inside its own tree were skipped.

Table: Studied projects (functions after deduplication) {#tab:projects width=column cols=llrrr widths=2.4,2.2,1.1,1.4,1.4 sep=3pt}
| Project | Domain | kLOC | Functions | Med./High (%) |
|---|---|---|---|---|
{{table_projects}}

## Metric Extraction

Lizard 1.26.1 [@lizard] parsed every file and reported, for each function, its CC, non-comment lines of code (NLOC), number of tokens, number of parameters (PARAM) and start and end lines; length is the physical span from the first to the last line. Lizard assigns the decisions of a nested function to that function, so nested bodies were removed before the Halstead and MI values of the outer function were computed. Halstead counts come from a tokenizer written for each language. It treats keywords and punctuators as operators and identifiers, variables and literals as operands, ignores comments, and recognises JavaScript regular-expression and template literals as well as PHP heredoc strings and inline HTML. MI then follows (@eq:mi). When two functions had the same comment-free, whitespace-normalised source, only one of them was kept ({{n_dup}} copies removed). Functions that Lizard reports on the same line share their text but are different functions, so all of them were kept. File-level records hold NLOC, the summed CC of all functions that Lizard reports in the file and an MI computed from file totals, as Radon does.

To check the extraction, decision tokens were also counted with our own tokenizer, using the set that Lizard counts: `if`, `for`, `while`, `case`, `catch`, `&&`, `||` and the ternary `?`, plus `??` in JavaScript and `elseif`, `foreach` and `match` in PHP. Decisions plus one equalled Lizard's CC for {{rule_exact}}% of the functions and differed by at most one for {{rule_within1}}%. Most of the difference comes from tokens that Lizard counts although they are not decisions: the `?` of PHP nullable types such as `?int`, keyword-named methods such as `->match()`, and default values of JavaScript parameters. With these tokens added, the two counts agree for {{rule_extra_exact}}% of the functions. Most of the remaining cases come from taking function text line by line: the first line of a nested function also holds code of the enclosing function, or part of a parameter list lies outside the lines that Lizard reports. The extra tokens occur in {{php_extra_share}}% of the PHP and {{js_extra_share}}% of the JavaScript functions, but they move only {{band_moves}} functions into a higher risk band, so Lizard's values were kept. The extraction is covered by unit tests in the repository.

## Risk Labels

Each function was labelled Low (CC $\leq$ 10), Medium (11–20) or High ($>$ 20) [@sei1997]. The SEI's two upper bands (21–50 and above 50) were merged because only {{pct_cc50}}% of the functions exceed 50. The distribution is very skewed (@fig:dist): {{pct_low}}% of the functions are Low, {{pct_med}}% Medium and {{pct_high}}% High. Medium and High functions make up {{js_medhigh}}% of the JavaScript and {{php_medhigh}}% of the PHP functions. CC itself was used only to define the label.

![Distribution of cyclomatic complexity by language on logarithmic axes. Vertical lines mark the SEI bands; the two languages have similar shapes.](cc_distribution){#fig:dist width=column}

## Correlation Analysis (RQ1)

Following De Silva et al. [@desilva2023], Pearson's $r$ was computed between CC and NLOC and between CC and MI. Because the metrics are heavy-tailed, Spearman's $\rho$ is reported as well, with 95% confidence intervals from Fisher's $z$ transformation. The analysis was repeated at three levels: functions ($n$ = {{n_func}}), files with at least one function ($n$ = {{n_file_level}}; CC summed over the file's functions) and projects ($n$ = 16; CC and NLOC summed, MI averaged over files). The project level corresponds to the program level of the base study. To separate the information in MI from the size terms it contains, two more quantities were computed. The first is the partial Spearman correlation between CC and MI with NLOC and Halstead volume held constant, that is, the correlation of the rank residuals after both variables are regressed on the ranks of the controls. The second is the correlation between CC and an MI recomputed without its CC term.

## Classification (RQ2)

The inputs were NLOC, token count, length, PARAM and a language indicator. CC, the Halstead counts (which include decision keywords) and MI (which contains CC) were left out to avoid target leakage. Six classifiers that are common in software analytics were compared: Gaussian Naive Bayes on log-transformed inputs, a decision tree, a random forest with 300 trees [@breiman2001], a support vector machine with an RBF kernel ($C$ = 1, $\gamma$ = scale) on log-transformed and standardised inputs [@cortes1995], gradient boosting with 100 trees of depth 3 [@friedman2001] and XGBoost with 300 trees of depth 6 [@chen2016], the last two with a learning rate of 0.1. All other hyperparameters kept their library defaults [@pedregosa2011], and none was tuned. Three reference models help to read the results: a model that always predicts Low, a depth-2 decision tree on NLOC alone, which can learn at most three NLOC cut-offs, and a random forest with class weights inversely proportional to class frequency.

Each model was evaluated with stratified 10-fold cross-validation repeated three times (30 folds), with all preprocessing fitted inside the training folds. Since {{pct_low}}% of the functions are Low, accuracy is reported but not used to rank the models. The comparison relies instead on macro-averaged F1, balanced accuracy and the multiclass Matthews correlation coefficient (MCC) [@gorodkin2004; @chicco2020]:

$$ \begin{gathered} F_1^{\mathrm{macro}} = \frac{1}{3}\sum_{c} \frac{2 P_c R_c}{P_c + R_c},\\ P_c = \frac{\mathit{TP}_c}{\mathit{TP}_c + \mathit{FP}_c}, \quad R_c = \frac{\mathit{TP}_c}{\mathit{TP}_c + \mathit{FN}_c}. \end{gathered} $$ {#eq:f1}

The six models were compared with the Friedman test on fold-wise macro-F1, followed by the Nemenyi post-hoc test [@demsar2006]. Folds of repeated cross-validation overlap, so these $p$-values should be read as indicative. In addition, one stratified 80/20 split ($n$ = {{n_test}} test functions) was used for confusion matrices, Clopper–Pearson intervals for per-class recall and exact McNemar tests between pairs of models [@dietterich1998].

## Feature Importance (RQ3)

On the same 80/20 split, four views of each input were compared: its Pearson and Spearman correlation with CC, the impurity importance of the random forest and the forest's permutation importance, measured as the drop in test macro-F1 when the input is shuffled (10 repetitions). Because the three size metrics are strongly correlated, they were also permuted together, and a reduced model with a single size metric was trained, in the spirit of AutoSpearman [@jiarpakdee2021].

## Text-Based Replication (RQ4)

The approach of Odeh et al. [@odeh2024] was re-implemented as follows. The comment-free source of each function is represented by the counts of its character bigrams (case preserved) and classified by Multinomial Naive Bayes with Laplace smoothing. Task A uses their ten classes, CC1 to CC10, on all functions with CC $\leq$ 10, once with the natural distribution (A1) and once with a balanced sample of at most 360 functions per class (A2), which matches the size of their curated set. Task B assigns the three risk bands to all functions. Each task was evaluated by stratified 10-fold cross-validation, and A2 also with a single 80/20 split, as in the original study. Two references were evaluated on the same functions: the rule that predicts CC as decisions plus one, and a random forest on the five metric inputs. Finally, the bigram model was trained on one language and tested on the other.

## Generalisation

To test whether the size–risk relation is the same in both languages and holds for unseen code, the random forest was trained on all JavaScript functions and tested on the PHP functions, and vice versa. A leave-one-project-out validation, which trains on 15 projects and tests on the remaining one, was also run.

## Synthetic Twin (RQ5)

The twin models the five numeric metrics (NLOC, CC, tokens, PARAM and length) separately in each stratum defined by language and risk band. A language whose smallest band has fewer than 50 functions is modelled as one stratum, and a language with fewer than 50 functions in total is left out. Within a stratum, each column keeps its empirical marginal distribution $F_j$, and the dependence is captured by the correlation matrix $\Sigma$ of the normal scores $z_{ij} = \Phi^{-1}(\hat F_j(x_{ij}))$, where $\hat F_j$ uses mid-ranks. A synthetic record is drawn as

$$ \mathbf{z} \sim \mathcal{N}(\mathbf{0}, \Sigma), \qquad x_j = \hat F_j^{-1}(\Phi(z_j)), $$ {#eq:copula}

where $\hat F_j^{-1}$ interpolates between observed values and rounds to integers. The metrics are discrete and have many ties ({{pct_cc1}}% of the functions have CC = 1), so normal scores of mid-ranks understate the dependence. To correct for this, $\Sigma$ is calibrated iteratively until the Spearman matrix of a large synthetic sample matches the observed one, which is the idea behind the NORTA method [@cario1997]. Sampling is truncated so that the five largest and the five smallest values of each column are never reproduced; this protects outlying functions that could be recognised by their size. Simple constraints are enforced (CC, NLOC and tokens at least 1, length at least NLOC), and the risk label is recomputed from the synthetic CC.

As no private data could be used to validate the generator, the open-source corpus was split into two stratified halves; the twin was fitted on one half and compared with the other. Fidelity was measured by the Kolmogorov–Smirnov (KS) distance of each column and by the largest difference between the real and synthetic Spearman matrices. For utility, a random forest trained on real data and one trained on synthetic data were both tested on the real holdout (TRTR versus TSTR) [@esteban2017]. For privacy, the distance from each synthetic record to its closest real training record was compared, in standardised log space, with the same distance for the real holdout records; synthetic records that were systematically closer would indicate copying [@park2018]. The number of training records that occur only once and are reproduced exactly was counted as well. In practice, `python -m ccrisk.synthetic fit` runs where the private metrics are stored and writes only the synthetic table and a report.

# Results

## Dataset

The corpus contains {{n_func}} functions in {{n_files}} files ({{kloc}} kLOC), {{n_js}} of them in JavaScript and {{n_php}} in PHP. A typical function is small (median NLOC {{nloc_median}}, median CC {{ccn_median}}), and all distributions are heavy-tailed (@tab:desc). The two languages differ in decision density. JavaScript functions reach a given CC with less code: the median CC per 10 NLOC is {{js_cc_density}} in JavaScript and {{php_cc_density}} in PHP, and the median High-risk function has {{js_high_nloc}} NLOC in JavaScript compared with {{php_high_nloc}} in PHP.

Table: Descriptive statistics of the function metrics (median / 90th percentile / maximum) {#tab:desc width=column cols=lcc widths=2.2,2.6,2.6}
| Metric | JavaScript | PHP |
|---|---|---|
{{table_desc}}

## RQ1: Correlation and Aggregation

At the function level, CC is strongly correlated with all size measures and moderately with MI (@tab:corr). Token count is the strongest single correlate ($\rho$ = {{rho_fun_tok}}), followed by Halstead volume and NLOC. For length the two coefficients disagree most ($r$ = {{r_fun_len}}, $\rho$ = {{rho_fun_len}}). A few functions span thousands of lines because they wrap nested functions, and these outliers pull Pearson's $r$ down without affecting the ranks. In a linear fit, the best single size metric (token count) explains {{r2_best}}% of the variance of CC, which leaves about {{r2_rest}}% that no single size measure accounts for.

Table: Correlation of each metric with CC at function level {#tab:corr width=column cols=lcccc widths=1.9,1.5,1.5,1.3,1.3}
| Metric | Pearson $r$ | Spearman $\rho$ | $\rho$ JS | $\rho$ PHP |
|---|---|---|---|---|
{{table_corr}}
Note: $n$ = {{n_func}} (JS: {{n_js}}; PHP: {{n_php}}). All 95% confidence intervals are narrower than $\pm${{max_ci_halfwidth}} and all $p < 10^{-10}$.

@tab:levels and @fig:agg repeat the design of the base study at three levels. The correlation between CC and NLOC rises from {{r_fun_loc}} for functions to {{r_file_loc}} for files and {{r_proj_loc}} for projects, close to the 0.978 that De Silva et al. reported for programs [@desilva2023]. The near-perfect program-level correlation is real, but it carries little information, because summing CC and NLOC over many functions simply yields two measures of how much code a project has. The CC–MI correlation behaves differently. It is moderate for functions ($\rho$ = {{rho_fun_mi}}), strong in rank for files ($\rho$ = {{rho_file_mi}}, although $r$ = {{r_file_mi}} because file-level MI is clipped at zero for large files) and absent for projects ($r$ = {{r_proj_mi}}, 95% CI {{r_proj_mi_ci}}), where MI is an average but CC is a sum.

Table: CC versus lines of code and versus MI at three aggregation levels, compared with De Silva et al. {#tab:levels width=column cols=llrcc widths=1.2,1.2,1.0,2.4,1.2}
| Level | Pair | $n$ | Pearson $r$ | Spearman $\rho$ |
|---|---|---|---|---|
{{table_levels}}
Note: Program level of De Silva et al. [@desilva2023]: $n$ = 10 Python programs, $r$ = 0.978 (CC vs lines of code) and $r$ = $-0.887$ (CC vs MI).

![CC against NLOC at the function, file and project levels (logarithmic axes; coefficients computed on raw values). After aggregation, the noisy function-level relationship becomes almost perfect.](aggregation){#fig:agg width=page}

The partial correlations explain the CC–MI association (@fig:mi). Removing the CC term from MI hardly changes the correlation ($\rho$ = {{rho_mi_nocc}} instead of {{rho_fun_mi}}), so the association is not due to the direct contribution of CC to the formula. Holding NLOC and Halstead volume constant, however, reduces it to $\rho$ = {{partial_mi}}. The relation between MI and CC thus comes almost entirely from their common dependence on size. CC, on the other hand, keeps a small positive association with NLOC when token count is held constant ($\rho$ = {{partial_nloc_tokens}}).

![Spearman correlations with CC, raw and partial. Removing CC from the MI formula changes little, whereas holding size constant removes almost all of the CC–MI association.](mi_decomposition){#fig:mi width=column}

**Answer to RQ1.** At the function level CC is strongly associated with size ($\rho$ = {{rho_fun_loc}} with NLOC and {{rho_fun_tok}} with tokens), but size explains about {{r2_best}}% of its variance, not the 96% that program-level studies suggest. Correlations near 0.98 appear only after aggregation, and the CC–MI association is almost entirely a shared dependence on size.

## RQ2: Classifying Risk Bands

@tab:cv summarises the cross-validation results. All six models exceed 91% accuracy, but so does the majority baseline ({{maj_acc}}%), and the NLOC cut-offs learned by a depth-2 tree reach {{nloc_acc}}%. Accuracy says very little here. Macro-F1 separates the models more clearly. Gradient boosting is best ({{gb_f1}} $\pm$ {{gb_f1_sd}}); XGBoost, the SVM and the random forest follow within 0.015 of it, and Naive Bayes and the decision tree come last. The Friedman test rejects equal performance ($\chi^2_F$ = {{friedman_chi2}}, $p$ = {{friedman_p}}). With a Nemenyi critical difference of {{cd}} average ranks, gradient boosting is significantly better than Naive Bayes and the decision tree, while its lead over XGBoost, the random forest and the SVM stays within the critical difference (@fig:cvbox and @fig:cv).

Table: Repeated 10-fold cross-validation (3 × 10 folds; mean $\pm$ standard deviation) {#tab:cv width=page cols=lcccccc widths=2.8,1.4,1.4,1.4,1.4,1.4,1.4}
| Model | Accuracy | Macro-F1 | Balanced acc. | MCC | Medium recall | High recall |
|---|---|---|---|---|---|---|
{{table_cv}}

![Fold-wise macro-F1 of the six compared models (blue) and three reference models (grey), sorted by median.](classifier_cv){#fig:cvbox width=column scale=0.94}

![Critical-difference diagram of the six compared models (average Friedman ranks over 30 folds; lower is better). Models joined by a bar are not significantly different at $\alpha$ = 0.05 (Nemenyi).](cd_diagram){#fig:cv width=column}

The per-class results show where the difficulty lies. Every model recognises Low functions reliably (recall {{low_recall_min}}–{{low_recall_max}}) and High functions reasonably well ({{high_recall_min}}–{{high_recall_max}}). Medium functions are the hard case. The four strongest models find only {{med_recall_min}}–{{med_recall_max}} of them and mostly mistake the rest for Low (@fig:conf). For gradient boosting, the per-class F1 is {{gb_low_f1}} for Low, {{gb_high_f1}} for High and only {{gb_med_f1}} for Medium (precision {{gb_med_prec}}, recall {{gb_med_rec}}), and it is the Medium band that holds its macro-F1 down. The depth-2 NLOC tree rarely predicts Medium (mean recall {{nloc_med_recall}}) but still finds {{nloc_high_recall}}% of the High functions, which shows that a large part of the High band consists simply of long functions. Naive Bayes and the class-balanced random forest recover {{nb_med_recall}}% and {{rfb_med_recall}}% of the Medium functions, at the cost of more false alarms among Low functions. This is a different operating point rather than a better model, and which point is preferable depends on how expensive it is to review a false alarm.

![Row-normalised confusion matrices on the held-out 20% ($n$ = {{n_test}}) for (a) gradient boosting, the best model by macro-F1, and (b) Naive Bayes, the model with the highest Medium recall.](confusion){#fig:conf width=column}

On the held-out split, exact McNemar tests against the random forest separate the strong models more sharply. Gradient boosting is correct on significantly more functions than the random forest ({{mcn_gb_counts}}, $p$ = {{mcn_gb_p}}), and so are XGBoost ($p$ = {{mcn_xgb_p}}) and the SVM ($p$ = {{mcn_svm_p}}).

**Answer to RQ2.** Size and interface metrics predict the risk band with about {{best_acc}}% accuracy and a macro-F1 of up to {{best_f1}}, which is a real but modest gain over NLOC cut-offs alone. Gradient boosting has the highest macro-F1, but the boosted ensembles, the SVM and the random forest lie close together, and across folds they are clearly separated only from Naive Bayes and the decision tree. Medium functions, with CC between 11 and 20, cannot be reliably separated from Low ones by size alone.

## RQ3: Feature Importance Versus Correlation

The three views agree on the two most important inputs (@tab:imp, @fig:imp). Token count comes first and NLOC second by Spearman correlation, impurity importance and permutation importance. Length is third by correlation and impurity importance, but by permutation importance it is about as important as the language indicator, and PARAM contributes little in all three views. Kendall's $\tau$ between the Spearman ranking and the impurity ranking is {{tau_rho_imp}}, and {{tau_rho_perm}} with the permutation ranking. Individual permutation importances understate the role of size, because the forest can fall back on another size metric when one of them is shuffled; this is also why length ranks low in that view. Permuting all three size metrics together lowers macro-F1 by {{group_drop}}, to about the level of the majority baseline. The size metrics are not interchangeable, though. A model whose only size metric is NLOC reaches a macro-F1 of {{f1_reduced}}, and one with token count alone {{f1_tokens}}, compared with {{f1_full}} with all inputs, so the token density of a line carries information that no single size measure has. The language indicator adds a little in the pooled model and matters more when a model is moved from one language to the other (Section IV-F).

Table: Correlation with CC and random-forest importance of each input {#tab:imp width=column cols=lccc widths=2.0,1.6,1.6,1.9 sep=3pt}
| Input | Spearman $\rho$ (rank) | Impurity (rank) | Permutation (rank) |
|---|---|---|---|
{{table_imp}}
Note: Permutation importance is the mean drop in held-out macro-F1 over 10 shuffles ($\pm$ standard deviation).

![Three views of each input: (a) Spearman correlation with CC, (b) impurity importance and (c) permutation importance of the random forest, with standard deviations over 10 shuffles.](importance){#fig:imp width=column}

**Answer to RQ3.** Correlation analysis and model importance agree that token count and NLOC matter most, so here the importance analysis adds little to the correlations. It does show that the importances of correlated metrics should not be read one by one, since the three size metrics together account for nearly all of the predictive power.

## RQ4: Text-Based Estimation of CC

@tab:text and @fig:text summarise the replication. On the balanced CC1–CC10 sample (A2), which resembles the curated set of Odeh et al., the bigram model puts {{mnb_a2_acc}}% of the functions in the right class, against 10% expected by chance, and {{mnb_ho_acc}}% on a single 80/20 split. This is far from the 97.3% reported in the original study. On the natural distribution (A1), its accuracy of {{mnb_a1_acc}}% comes mainly from the dominant class CC1 (recall {{mnb_a1_cc1_recall}}), and its macro-F1 is {{mnb_a1_f1}}. Even when an error of one level is accepted, it is right for only {{mnb_a1_within1}}% (A1) and {{mnb_a2_within1}}% (A2) of the functions. The random forest on size metrics does better in every task but is also far from exact ({{rf_a2_acc}}% on A2), as RQ1 would lead one to expect. Counting decision keywords, by contrast, is correct for {{rule_a1_acc}}% (A1) and {{rule_a2_acc}}% (A2) of the functions. In task B it assigns the risk bands with {{rule_b_acc}}% accuracy and a macro-F1 of {{rule_b_f1}}, whereas the bigram model reaches {{mnb_b_acc}}% accuracy, which is lower than always predicting Low, and a macro-F1 of {{mnb_b_f1}}.

Table: Text-based replication of Odeh et al. (10-fold CV unless stated; accuracy / macro-F1) {#tab:text width=column cols=lrccc widths=2.3,1.0,1.5,1.5,1.5 sep=2.5pt}
| Task | $n$ | Rule | Bigram MNB | RF metrics |
|---|---|---|---|---|
{{table_text}}
Note: Rule: CC estimated as decision keywords plus one. JS $\rightarrow$ PHP: trained on JavaScript, tested on PHP. Bigram MNB: character bigrams with Multinomial Naive Bayes [@odeh2024]. RF metrics: random forest on NLOC, tokens, length, PARAM and language. A2 holdout: one stratified 80/20 split, as in the original study.

![Accuracy and macro-F1 of the rule-based count, the character-bigram Naive Bayes model and the random forest on metrics for the three tasks.](text_model){#fig:text width=column}

Two properties of the representation explain this gap. First, bigram counts grow with the length of a function and reflect naming and formatting habits, so a model that treats every bigram as independent evidence learns mostly size and style rather than control flow. Second, the keywords that define CC are short, and their bigrams also occur inside ordinary identifiers (`if` in `modified`, `or` in `error`), where they are diluted by unrelated text. The model also picks up surface patterns of each language. Trained on one language and tested on the other, its macro-F1 for the risk bands drops to {{mnb_xl_js_php}} (JavaScript to PHP) and {{mnb_xl_php_js}} (PHP to JavaScript).

**Answer to RQ4.** No. On real functions the character-bigram classifier is much less accurate than reported ({{mnb_a2_acc}}% on a balanced ten-level sample). A size-based model beats it, and counting decision keywords, which is how CC is defined, beats it by a wide margin. Learning CC from text is of little use when the counting rule is available; machine learning is better suited to outcomes that cannot be computed directly, such as maintenance effort or defects.

## Generalisation Across Languages and Projects

Within each language the random forest performs similarly (macro-F1 {{within_js_f1}} for JavaScript and {{within_php_f1}} for PHP; @tab:gen). Transfer between the two languages is asymmetric. A model trained on JavaScript keeps its macro-F1 on PHP ({{xl_js_php_f1}}), but a model trained on PHP falls to {{xl_php_js_f1}} on JavaScript, mainly because it misses most High-risk JavaScript functions. Since JavaScript reaches the same CC with less code (Section IV-A), size thresholds learned on PHP are too high for it. Leave-one-project-out validation gives a median macro-F1 of {{lopo_median}} (@fig:lopo), which is below the pooled cross-validation result of {{rf_pooled_f1}}. For the {{lopo_big_k}} projects with at least 1,000 functions, macro-F1 ranges from {{lopo_big_min}} to {{lopo_big_max}}. The lowest values belong to small projects with very few High functions, for which macro-F1 is unstable, and to Laravel, whose {{laravel_n}} mostly short methods include only {{laravel_high}} High-risk functions. Macro-F1 also counts a band that the held-out project does not have as zero; monolog, for example, has no High functions. MCC is not affected by this and has a median of {{lopo_mcc_median}}. Pooled cross-validation therefore overestimates how well a model trained on other code ranks the functions of a new code base, which is the realistic use case.

Table: Random forest across languages (macro-F1 / MCC / Medium recall / High recall) {#tab:gen width=column cols=lcccc widths=2.6,1.2,1.2,1.3,1.2}
| Setting | Macro-F1 | MCC | Med. rec. | High rec. |
|---|---|---|---|---|
{{table_gen}}

![Leave-one-project-out macro-F1 of the random forest; the number of functions of each held-out project is given in parentheses. The vertical line is the pooled cross-validation result.](lopo){#fig:lopo width=column}

## RQ5: Synthetic Twin

Fitted on one half of the corpus ({{syn_n}} functions), the twin reproduced the marginal distributions closely. The KS distance was at most {{syn_ks_max3}} for any metric and below 0.01 for all metrics except length (@tab:syn, @fig:syn). The largest difference between the real and synthetic Spearman matrices was {{syn_rho_diff}}, so correlation analyses such as RQ1 give the same answers on the twin, and the proportions of the risk bands were preserved. A random forest trained on the synthetic half and tested on the real holdout performed as well as one trained on real data (macro-F1 {{syn_tstr_f1_3}} versus {{syn_trtr_f1_3}}; MCC {{syn_tstr_mcc}} versus {{syn_trtr_mcc}}). Both design choices mattered. A single copula per language lowered the TSTR macro-F1 to {{abl_lang_f1}} and Medium recall to {{abl_lang_med}}, because it smooths away the band-specific relation between size and CC, and without calibration the largest correlation difference was {{abl_band_rho}}. As for privacy, synthetic records were not closer to the training records than unseen real records were. Many small functions share identical metrics, so {{syn_exact_hold}}% of the real holdout functions have an exact metric twin in the training half, while for synthetic records the share is {{syn_exact_syn}}%. The synthetic data reproduce {{syn_unique_syn}}% of the training records that occur only once, compared with {{syn_unique_hold}}% for the real holdout.

Table: Validation of the synthetic twin on the open-source corpus (fitted on one half, compared with the other) {#tab:syn width=column cols=llc widths=1.1,3.9,1.6 sep=3pt}
| Aspect | Measure | Value |
|---|---|---|
{{table_syn}}
Note: TRTR / TSTR: random forest trained on real / synthetic data, tested on the real holdout. DCR: distance to the closest training record. Unique records: share of the training records that occur only once and are reproduced exactly. $\Delta\rho$: largest difference between the real and synthetic Spearman matrices.

![Synthetic twin: empirical distribution functions of (a) CC and (b) NLOC for the real training half and its synthetic twin, and (c) distance to the closest real training record for synthetic records and for real holdout records.](synthetic){#fig:syn width=page}

**Answer to RQ5.** Yes, for the purposes of this study. The stratified and calibrated Gaussian-copula twin kept the distributions, rank correlations, class balance and predictive utility of the data, and it reproduced fewer real records than an independent real sample does. It is a practical way to share the statistical shape of private metrics, with the caveat that its privacy protection is only empirical (Section V-C).

# Discussion

## Revisiting the Base Studies

The results place the two base studies within the older literature rather than contradicting them. The correlation of 0.978 between CC and lines of code reported by De Silva et al. [@desilva2023] reappears in our data at the file and project levels ({{r_file_loc}} and {{r_proj_loc}}). As Landman et al. argued [@landman2016], it is a property of aggregation and not evidence that CC and size measure the same thing in individual functions. Their CC–MI correlation of $-0.887$ is also reproduced in rank at the file level ({{rho_file_mi}}), but the function-level analysis shows that it is explained by the size terms of MI.

The 97.3% accuracy reported by Odeh et al. [@odeh2024] could not be reproduced on real functions, and the task hardly calls for learning in the first place. CC is defined by decision keywords, which a rule counts without any training data and with {{rule_exact}}% exact agreement. The curated samples of the original study are short, regular programs whose CC shows in a few characteristic bigrams, whereas real functions mix control flow with naming, formatting and size variation. Text-based estimators of CC should be tested on real functions and against the counting rule before they are used.

## Implications

For practitioners, the results support CC thresholds as a cheap screen, but not as a signal that is independent of size. Most High functions are simply long, whereas the Medium band can only be found by computing CC, since size does not separate it from Low. A team that wants one simple threshold for review can catch most High-risk functions with a size limit (the learned NLOC cut-offs found {{nloc_high_recall}}% of them, at a precision of {{nloc_high_prec}} compared with {{gb_high_prec}} for gradient boosting). A team that relies on Medium warnings should compute CC rather than predict it. For researchers, three practices follow from this study. The aggregation level should be reported together with rank correlations and confidence intervals; size should be controlled before quality effects are attributed to complexity metrics [@elemam2001; @gil2017]; and classifiers for imbalanced risk bands should be evaluated with macro-F1 or MCC, per-class recall and simple baselines rather than with accuracy alone. Finally, organisations with confidential metrics can share them through the synthetic twin after running the validation in-house.

## Threats to Validity

*Construct validity.* CC, NLOC, tokens and parameters come from Lizard, whose parsers are heuristic. Our own decision count agrees with Lizard for {{rule_exact}}% of the functions, and for {{rule_extra_exact}}% once the non-decision tokens that Lizard also counts are included (Section III-B). Removing these tokens would leave the Spearman correlation between CC and NLOC at {{rho_cc_nloc_noextra}}, so they do not affect the conclusions. Halstead counts come from our own tokenizer and may differ in absolute value from those of other tools. MI, however, is used only in RQ1, where the drop from the raw to the partial correlation is too large to depend on small measurement differences. The SEI bands are conventions; other thresholds would change the class balance but not the size effects.

*Internal validity.* The hyperparameters of the classifiers were not tuned. Tuning can change rankings [@tantithamthavorn2019], so the order of the four strongest models, which lie within 0.015 macro-F1 of each other, should not be over-interpreted. The conclusions that matter here, the gap to the simple baselines and the difficulty of the Medium band, hold for all six models. The Friedman and Nemenyi tests on overlapping folds are optimistic, which is why McNemar tests on an independent split are reported as well. Deduplication removes exact copies only. Near-duplicates within a project may make cross-validation slightly optimistic, and the leave-one-project-out results give a bound for this effect.

*External validity.* The corpus contains 16 open-source projects in two languages. The projects differ in domain and size, and the leave-one-project-out results show how much individual projects vary. Still, proprietary code, other languages and generated code may behave differently.

*Conclusion validity.* With tens of thousands of functions almost every correlation is statistically significant, so effect sizes and confidence intervals are interpreted instead of $p$-values. The project-level analysis has only 16 data points and wide intervals, which is part of the argument against drawing conclusions at that level.

*Privacy.* The privacy evaluation of the twin is empirical. Distances to the closest record and exact-reproduction rates show that the synthetic records are not copies, but they are no formal guarantee such as differential privacy [@dwork2014], and synthetic data can still leak information about outliers or about whether a record was part of the training data [@stadler2022]. Tail truncation reduces the first risk. Organisations with strict requirements should use a differentially private generator and run the same validation.

# Conclusion

This study revisited the relation between cyclomatic complexity, size and risk on an open corpus of {{n_func}} JavaScript and PHP functions. Correlations near 0.98 between CC and size appear only after aggregation. At the function level, size explains about {{r2_best}}% of the variance of CC, and the association between CC and the Maintainability Index is almost entirely due to size. Classifiers predict the SEI risk bands from size with high accuracy but only moderate macro-F1, because the Medium band cannot be separated from Low. Gradient boosting had the highest macro-F1, by a small margin. A character-bigram model came nowhere near the 97.3% accuracy reported earlier and was clearly outperformed by simply counting decision keywords. Finally, a Gaussian-copula twin kept the distributions and the predictive utility of the metrics without reproducing individual records. Future work should extend the corpus to more languages and to industrial code shared through synthetic twins, compare CC with cognitive complexity and other metrics on the same functions, and relate the risk bands to observed maintenance effort and defects.

# *Acknowledgment*

The authors used Claude (Anthropic), an AI assistant, to help write the analysis code in the accompanying repository, to draft and edit the text of Sections I–VI and to prepare the figures and tables, working from the authors' instructions and the outputs of that code. The authors reviewed, verified and revised all AI-assisted material and take full responsibility for the content of this article. [AUTHOR: keep this statement (journals require it); both authors must check every section before submission.]

# *Data Availability*

The dataset, the analysis code and the scripts that produce every table and figure in this paper are available at {{repo_url}} under the MIT license (code) and CC BY 4.0 (metric tables). The analysed source code is not redistributed; it is regenerated from the pinned commits listed in the repository. The study uses only publicly available source code and involves no human participants.

# References

[@mccabe1976]: T. J. McCabe, “A complexity measure,” *IEEE Trans. Softw. Eng.*, vol. SE-2, no. 4, pp. 308–320, Dec. 1976, doi: 10.1109/TSE.1976.233837.
[@watson1996]: A. H. Watson and T. J. McCabe, “Structured testing: A testing methodology using the cyclomatic complexity metric,” D. R. Wallace, Ed., Nat. Inst. Standards Technol., Gaithersburg, MD, USA, NIST Special Publication 500-235, 1996, doi: 10.6028/NIST.SP.500-235.
[@fenton2014]: N. E. Fenton and J. Bieman, *Software Metrics: A Rigorous and Practical Approach*, 3rd ed. Boca Raton, FL, USA: CRC Press, 2014, doi: 10.1201/b17461.
[@sei1997]: J. T. Foreman, J. Gross, R. Rosenstein, D. Fisher, and K. Brune, “C4 software technology reference guide—A prototype,” Softw. Eng. Inst., Carnegie Mellon Univ., Pittsburgh, PA, USA, Handbook CMU/SEI-97-HB-001, Jan. 1997.
[@krasner2022]: H. Krasner, “The cost of poor software quality in the US: A 2022 report,” Consortium for Information & Software Quality (CISQ), 2022. [Online]. Available: https://www.it-cisq.org/the-cost-of-poor-quality-software-in-the-us-a-2022-report/
[@shepperd1988]: M. Shepperd, “A critique of cyclomatic complexity as a software metric,” *Softw. Eng. J.*, vol. 3, no. 2, pp. 30–36, Mar. 1988, doi: 10.1049/sej.1988.0003.
[@elemam2001]: K. El Emam, S. Benlarbi, N. Goel, and S. N. Rai, “The confounding effect of class size on the validity of object-oriented metrics,” *IEEE Trans. Softw. Eng.*, vol. 27, no. 7, pp. 630–650, Jul. 2001, doi: 10.1109/32.935855.
[@herraiz2010]: I. Herraiz and A. E. Hassan, “Beyond lines of code: Do we need more complexity metrics?” in *Making Software: What Really Works, and Why We Believe It*, A. Oram and G. Wilson, Eds. Sebastopol, CA, USA: O’Reilly, 2010, pp. 125–141.
[@gil2017]: Y. Gil and G. Lalouche, “On the correlation between size and metric validity,” *Empirical Softw. Eng.*, vol. 22, no. 5, pp. 2585–2611, 2017, doi: 10.1007/s10664-017-9513-5.
[@landman2016]: D. Landman, A. Serebrenik, E. Bouwers, and J. J. Vinju, “Empirical analysis of the relationship between CC and SLOC in a large corpus of Java methods and C functions,” *J. Softw. Evol. Process*, vol. 28, no. 7, pp. 589–618, Jul. 2016, doi: 10.1002/smr.1760.
[@desilva2023]: D. I. De Silva, S. M. D. T. H. Dias, M. E. Katipearachchi, B. L. O. Sachethana, P. Y. C. Perera, and T. D. D. H. Jayasuriya, “The relationship between code complexity and software quality: An empirical study,” unpublished conference paper, Sri Lanka Inst. Inf. Technol., Malabe, Sri Lanka, May 2023. [Online]. Available: https://www.researchgate.net/publication/370761578_The_Relationship_between_Code_Complexity_and_Software_Quality_An_Empirical_Study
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
[@nelsen2006]: R. B. Nelsen, *An Introduction to Copulas*, 2nd ed. New York, NY, USA: Springer, 2006, doi: 10.1007/0-387-28678-0.
[@cario1997]: M. C. Cario and B. L. Nelson, “Modeling and generating random vectors with arbitrary marginal distributions and correlation matrix,” Dept. Ind. Eng. Manage. Sci., Northwestern Univ., Evanston, IL, USA, Tech. Rep., 1997.
[@patki2016]: N. Patki, R. Wedge, and K. Veeramachaneni, “The synthetic data vault,” in *Proc. IEEE Int. Conf. Data Sci. Adv. Anal. (DSAA)*, 2016, pp. 399–410, doi: 10.1109/DSAA.2016.49.
[@esteban2017]: C. Esteban, S. L. Hyland, and G. Rätsch, “Real-valued (medical) time series generation with recurrent conditional GANs,” 2017, arXiv:1706.02633.
[@park2018]: N. Park, M. Mohammadi, K. Gorde, S. Jajodia, H. Park, and Y. Kim, “Data synthesis based on generative adversarial networks,” *Proc. VLDB Endow.*, vol. 11, no. 10, pp. 1071–1083, 2018, doi: 10.14778/3231751.3231757.
[@stadler2022]: T. Stadler, B. Oprisanu, and C. Troncoso, “Synthetic data—Anonymisation groundhog day,” in *Proc. 31st USENIX Secur. Symp.*, Boston, MA, USA, 2022, pp. 1451–1468. [Online]. Available: https://www.usenix.org/conference/usenixsecurity22/presentation/stadler
[@dwork2014]: C. Dwork and A. Roth, “The algorithmic foundations of differential privacy,” *Found. Trends Theor. Comput. Sci.*, vol. 9, nos. 3–4, pp. 211–407, 2014, doi: 10.1561/0400000042.
[@breiman2001]: L. Breiman, “Random forests,” *Mach. Learn.*, vol. 45, no. 1, pp. 5–32, 2001, doi: 10.1023/A:1010933404324.
[@cortes1995]: C. Cortes and V. Vapnik, “Support-vector networks,” *Mach. Learn.*, vol. 20, no. 3, pp. 273–297, 1995, doi: 10.1007/BF00994018.
[@friedman2001]: J. H. Friedman, “Greedy function approximation: A gradient boosting machine,” *Ann. Statist.*, vol. 29, no. 5, pp. 1189–1232, 2001, doi: 10.1214/aos/1013203451.
[@chen2016]: T. Chen and C. Guestrin, “XGBoost: A scalable tree boosting system,” in *Proc. 22nd ACM SIGKDD Int. Conf. Knowl. Discov. Data Mining*, 2016, pp. 785–794, doi: 10.1145/2939672.2939785.
[@pedregosa2011]: F. Pedregosa et al., “Scikit-learn: Machine learning in Python,” *J. Mach. Learn. Res.*, vol. 12, pp. 2825–2830, 2011. [Online]. Available: https://jmlr.org/papers/v12/pedregosa11a.html
[@gorodkin2004]: J. Gorodkin, “Comparing two K-category assignments by a K-category correlation coefficient,” *Comput. Biol. Chem.*, vol. 28, nos. 5–6, pp. 367–374, 2004, doi: 10.1016/j.compbiolchem.2004.09.006.
[@chicco2020]: D. Chicco and G. Jurman, “The advantages of the Matthews correlation coefficient (MCC) over F1 score and accuracy in binary classification evaluation,” *BMC Genomics*, vol. 21, Art. no. 6, 2020, doi: 10.1186/s12864-019-6413-7.
[@demsar2006]: J. Demšar, “Statistical comparisons of classifiers over multiple data sets,” *J. Mach. Learn. Res.*, vol. 7, pp. 1–30, 2006. [Online]. Available: https://jmlr.org/papers/v7/demsar06a.html
[@dietterich1998]: T. G. Dietterich, “Approximate statistical tests for comparing supervised classification learning algorithms,” *Neural Comput.*, vol. 10, no. 7, pp. 1895–1923, 1998, doi: 10.1162/089976698300017197.
[@madi2013]: A. Madi, O. K. Zein, and S. Kadry, “On the improvement of cyclomatic complexity metric,” *Int. J. Softw. Eng. Its Appl.*, vol. 7, no. 2, pp. 67–82, Mar. 2013. [Online]. Available: https://www.earticle.net/Article/A208486
[@thathsarani2024]: N. N. Thathsarani, “A comprehensive software complexity metric based on cyclomatic complexity,” in *Proc. 4th Int. Conf. Sci. Inf. Technol. Smart Admin. (ICSINTESA)*, Balikpapan, Indonesia, 2024, pp. 90–95, doi: 10.1109/ICSINTESA62455.2024.10748227.
[@buddhadasa2024]: L. H. A. N. N. Buddhadasa, “An improved software complexity metric based on cyclomatic complexity,” in *Proc. 8th Int. Conf. Bus. Inf. Manage. (ICBIM)*, Pattaya, Thailand, Aug. 2024, pp. 121–126, doi: 10.1109/ICBIM63313.2024.10823416.
[@kataieva2025]: Y. Kataieva and M. Němec, “Determining software quality using code analysis metrics,” in *Proc. 29th Int. Conf. Inf. Technol. (IT)*, Žabljak, Montenegro, Feb. 2025, pp. 1–4, doi: 10.1109/IT64745.2025.10930266.
[@esposito2025]: M. Esposito, A. Janes, T. Kilamo, and V. Lenarduzzi, “Early career developers’ perceptions of code understandability: A study of complexity metrics,” *IEEE Access*, vol. 13, pp. 135027–135042, 2025, doi: 10.1109/ACCESS.2025.3585777.
[@ogunrinde2021]: M. A. Ogunrinde and O. S. Akinola, “A multilanguage complexity measurement tool for code quality assessment of software using cyclomatic complexity approach,” *J. Natural Sci. Eng. Technol.*, vol. 20, no. 1, pp. 24–36, 2021. [Online]. Available: https://journal.funaab.edu.ng/index.php/JNSET/article/view/2174
[@alfawareh2025]: H. Al-Fawareh and H. M. Al-Shdaifat, “Investigating AI-generated code on the impact on software efficiency code quality factor,” in *Sustainable Data Management: Navigating Big Data, Communication Technology, and Business Digital Leadership*, vol. 1, R. K. Hamdan, Ed. (Studies in Big Data, vol. 171). Cham, Switzerland: Springer, 2025, pp. 89–97, doi: 10.1007/978-3-031-83911-5_8.
[@ali2024]: M. Ali, T. Mazhar, A. Al-Rasheed, T. Shahzad, Y. Y. Ghadi, and M. A. Khan, “Enhancing software defect prediction: A framework with improved feature selection and ensemble machine learning,” *PeerJ Comput. Sci.*, vol. 10, Art. no. e1860, Feb. 2024, doi: 10.7717/peerj-cs.1860.
[@li2025]: T. Li, Z. Wang, and P. Shi, “Within-project and cross-project defect prediction based on model averaging,” *Sci. Rep.*, vol. 15, Art. no. 6390, Feb. 2025, doi: 10.1038/s41598-025-90832-4.
[@abdu2024]: A. Abdu et al., “Semantic and traditional feature fusion for software defect prediction using hybrid deep learning model,” *Sci. Rep.*, vol. 14, Art. no. 14771, Jul. 2024, doi: 10.1038/s41598-024-65639-4.
[@cernau2025]: L. D. Cernau, L. Diosan, and C. Serban, “Unveiling hybrid cyclomatic complexity: A comprehensive analysis and evaluation as an integral feature in automatic defect prediction models,” 2025, arXiv:2504.00477.

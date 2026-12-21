# Synthetic twin of private (production) metrics

The study's results come from open-source code, so anyone can reproduce them. If your own
metrics come from proprietary code that company policy does not allow you to share, this tool
produces a **synthetic copy of the metric table** that keeps the statistical shape of the data
(distributions, correlations, class balance) without containing your functions.

Everything below runs **on the machine that holds the private code**. The private code and the
private metrics never leave it; only the synthetic CSV and the JSON reports are meant to be shared.

## 1. Extract metrics from the private code base

```bash
python -m ccrisk.mine --local /path/to/private/code --output private/private_metrics.csv
```

This runs the same extraction as the study (Lizard for CC, NLOC, tokens, parameters and length;
the Halstead/MI tokenizer) on every `.js`, `.mjs`, `.cjs` and `.php` file, skipping `vendor`,
`node_modules`, tests, build output and minified files. The CSV contains metrics, file paths and
function names, **but no source code**. If you already have a Lizard export, rename its columns
to `nloc, ccn, token_count, parameter_count, length, language` and skip this step.

File paths and function names can themselves be confidential. The synthetic twin does not use
them, and they are not copied to the synthetic file.

## 2. Check fidelity, utility and privacy on your own data

```bash
python -m ccrisk.synthetic validate --input private/private_metrics.csv --out-dir private/validation
```

The generator is fitted on a stratified half of your data and compared with the other half:

| Check | What it measures | Good result |
|---|---|---|
| Fidelity | Kolmogorov-Smirnov distance per column; difference between real and synthetic Spearman correlation matrices; Low/Medium/High proportions | KS < 0.05, correlation differences < 0.05 |
| Utility | random forest trained on synthetic data and tested on real data (TSTR), compared with trained on real and tested on real (TRTR) | TSTR macro-F1 close to TRTR |
| Privacy | distance from each synthetic row to its closest real training row (DCR), compared with the same distance for real holdout rows; share of unique real rows reproduced exactly | synthetic DCR not smaller than holdout DCR; reproduction rate not above the holdout rate |

`private/validation/` then contains `synthetic_validation.json`, `synthetic_dcr.csv`, the
synthetic twin of the training half and the training half itself. Keep that folder private
(it is covered by `.gitignore`).

## 3. Generate the shareable twin

```bash
python -m ccrisk.synthetic fit --input private/private_metrics.csv \
    --output private/synthetic_metrics.csv --report private/synthetic_report.json
```

Share `private/synthetic_metrics.csv`, `private/synthetic_report.json` and
`private/validation/synthetic_validation.json`. The synthetic file has the columns
`nloc, ccn, token_count, parameter_count, length, language, risk` and can be fed to every
analysis in this repository instead of `data/functions.csv` (the text-model replication needs
source code and therefore cannot be run on it).

The three steps are also available as one command:

```bash
make private-twin CODE=/path/to/private/code
```

## How it works

* **Marginals.** Each column is reproduced from its own empirical distribution (quantile
  interpolation between observed values, rounded to integers), so skewed, heavy-tailed metrics
  such as NLOC keep their shape.
* **Dependence.** Ranks are turned into normal scores and their correlation matrix is fitted
  (a Gaussian copula), separately for each language and risk band (Low, Medium, High). Fitting
  per band keeps the band-specific relation between size and CC, which a single copula smooths
  away; on the open-source corpus it raised the macro-F1 of a model trained on synthetic data
  from 0.64 to 0.74 (0.73 when trained on real data). A language whose smallest band has fewer
  than 50 functions (`--min-stratum`) gets one copula, and a language with fewer than 50 functions
  in total is left out and listed under `left_out` in the report, because so few records cannot be
  synthesised without disclosing them; `--no-risk-strata` turns stratification off. Inputs with
  missing columns, negative values or CC below 1 are rejected, and rows with missing values are
  dropped with a note.
* **Calibration.** Discrete metrics have many ties (most functions have CC = 1 or 2), which
  weakens the dependence a copula reproduces. The latent correlations are therefore adjusted
  iteratively until the Spearman correlations of the synthetic sample match the real ones
  (the NORTA idea); on the corpus the largest difference fell from 0.065 to 0.020.
* **Constraints.** CC >= 1, NLOC >= 1, tokens >= 1, parameters >= 0 and length >= NLOC; the risk
  label is recomputed from the synthetic CC with the SEI thresholds.
* **Tail protection.** Sampling is truncated so that the 5 largest and 5 smallest values of
  every column are never reproduced (`--tail-k` changes the 5). Without this, the biggest
  function of a code base (often a well-known file) could be recognised from its size.

## Limits

Tail truncation is deliberate: in a small code base the few most complex functions are exactly
the ones that would be recognisable, so they are not reproduced. With, say, two High-risk
functions in the data, the twin will contain none; `--tail-k 0` disables the truncation if your
policy allows it.

The copula keeps pairwise rank correlations, not every higher-order interaction, so rare
combinations (for example a very short function with a very high CC) can be under-represented.
The privacy checks are empirical: they show that synthetic rows are not closer to real rows than
unseen real rows are, which is the usual standard for synthetic tabular data, but they are not a
formal differential-privacy guarantee. If your policy requires one, use a differentially private
generator instead and run the same `validate` checks on its output.

"""Statistical helpers: correlation CIs, partial correlation, exact tests, classifier metrics."""
from __future__ import annotations

import math

import numpy as np
import pandas as pd
from scipy import stats
from sklearn.metrics import (accuracy_score, balanced_accuracy_score, f1_score, matthews_corrcoef,
                             precision_recall_fscore_support)

from .config import RISK_ORDER


def fisher_ci(r: float, n: int, alpha: float = 0.05) -> tuple[float, float]:
    """Confidence interval for a correlation via Fisher's z transform."""
    if n <= 3 or abs(r) >= 1:
        return (float("nan"), float("nan"))
    z, se = math.atanh(r), 1 / math.sqrt(n - 3)
    q = stats.norm.ppf(1 - alpha / 2)
    return (math.tanh(z - q * se), math.tanh(z + q * se))


def correlate(x, y) -> dict:
    """Pearson and Spearman coefficients with 95% CIs and p-values."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    n = len(x)
    pr, pp = stats.pearsonr(x, y)
    sr, sp = stats.spearmanr(x, y)
    plo, phi = fisher_ci(pr, n)
    slo, shi = fisher_ci(sr, n)
    return {"n": n, "pearson_r": pr, "pearson_lo": plo, "pearson_hi": phi, "pearson_p": pp,
            "spearman_rho": sr, "spearman_lo": slo, "spearman_hi": shi, "spearman_p": sp}


def partial_spearman(x, y, controls: pd.DataFrame) -> float:
    """Spearman correlation of x and y after removing the linear effect of the (ranked)
    control variables from both."""
    rx, ry = stats.rankdata(x), stats.rankdata(y)
    Z = np.column_stack([np.ones(len(rx))] + [stats.rankdata(controls[c]) for c in controls])
    res_x = rx - Z @ np.linalg.lstsq(Z, rx, rcond=None)[0]
    res_y = ry - Z @ np.linalg.lstsq(Z, ry, rcond=None)[0]
    return float(np.corrcoef(res_x, res_y)[0, 1])


def clopper_pearson(k: int, n: int, alpha: float = 0.05) -> tuple[float, float]:
    if n == 0:
        return (float("nan"), float("nan"))
    lo = 0.0 if k == 0 else stats.beta.ppf(alpha / 2, k, n - k + 1)
    hi = 1.0 if k == n else stats.beta.ppf(1 - alpha / 2, k + 1, n - k)
    return (float(lo), float(hi))


def mcnemar_exact(y_true, pred_a, pred_b) -> dict:
    """Exact McNemar test on the discordant pairs of two classifiers."""
    a = np.asarray(pred_a) == np.asarray(y_true)
    b = np.asarray(pred_b) == np.asarray(y_true)
    only_a, only_b = int(np.sum(a & ~b)), int(np.sum(~a & b))
    n = only_a + only_b
    p = 1.0 if n == 0 else stats.binomtest(min(only_a, only_b), n, 0.5).pvalue
    return {"only_first_correct": only_a, "only_second_correct": only_b, "p_value": float(p)}


# Critical values q_alpha (alpha = 0.05) of the Nemenyi test for k = 2..10 classifiers (Demsar, 2006).
_NEMENYI_Q05 = {2: 1.960, 3: 2.343, 4: 2.569, 5: 2.728, 6: 2.850, 7: 2.949, 8: 3.031, 9: 3.102, 10: 3.164}


def friedman_nemenyi(scores: pd.DataFrame) -> dict:
    """Friedman test over folds (rows) x models (columns), higher score = better, plus the
    Nemenyi critical difference for average ranks."""
    stat, p = stats.friedmanchisquare(*[scores[c].values for c in scores])
    ranks = scores.rank(axis=1, ascending=False).mean().sort_values()
    k, n = scores.shape[1], scores.shape[0]
    cd = _NEMENYI_Q05[k] * math.sqrt(k * (k + 1) / (6 * n))
    return {"chi2": float(stat), "p_value": float(p), "average_ranks": ranks.round(3).to_dict(),
            "critical_difference": round(cd, 3), "n_folds": n}


def classification_summary(y_true, y_pred, labels=RISK_ORDER) -> dict:
    """Accuracy, macro-F1, balanced accuracy, MCC and per-class precision/recall/F1."""
    p, r, f, s = precision_recall_fscore_support(y_true, y_pred, labels=labels, zero_division=0)
    out = {"accuracy": accuracy_score(y_true, y_pred),
           "macro_f1": f1_score(y_true, y_pred, labels=labels, average="macro", zero_division=0),
           "weighted_f1": f1_score(y_true, y_pred, labels=labels, average="weighted", zero_division=0),
           "balanced_accuracy": balanced_accuracy_score(y_true, y_pred),
           "mcc": matthews_corrcoef(y_true, y_pred)}
    for lab, pi, ri, fi, si in zip(labels, p, r, f, s):
        out[f"{lab}_precision"], out[f"{lab}_recall"], out[f"{lab}_f1"], out[f"{lab}_support"] = pi, ri, fi, int(si)
    return out

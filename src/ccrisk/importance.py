"""RQ3: do correlation analysis and model-based importance agree on what drives CC risk?

Compares four views of each feature: Pearson and Spearman correlation with CC, random-forest
impurity importance, and permutation importance (macro-F1 drop on held-out data). Because the
three size metrics are almost collinear, it also reports grouped permutation importance for
the size block and a reduced model that keeps only one size metric (AutoSpearman-style).
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd
from scipy import stats
from sklearn.base import clone
from sklearn.ensemble import RandomForestClassifier
from sklearn.inspection import permutation_importance
from sklearn.metrics import f1_score
from sklearn.model_selection import StratifiedKFold, cross_val_score, train_test_split

from . import config

SEED = config.SEED
LABELS = {"nloc": "NLOC", "token_count": "Token count", "length": "Length",
          "parameter_count": "PARAM", "is_php": "Language (PHP)"}


def run(df: pd.DataFrame) -> dict:
    df = df.assign(is_php=(df["language"] == "PHP").astype(int))
    X, y = df[config.FEATURES], df["risk"].to_numpy()
    Xtr, Xte, ytr, yte = train_test_split(X, y, test_size=0.2, stratify=y, random_state=SEED)
    rf = RandomForestClassifier(n_estimators=300, n_jobs=2, random_state=SEED).fit(Xtr, ytr)
    perm = permutation_importance(rf, Xte, yte, scoring="f1_macro", n_repeats=10, random_state=SEED, n_jobs=1)

    rows = []
    for i, f in enumerate(config.FEATURES):
        rows.append({"feature": LABELS[f],
                     "pearson_r": stats.pearsonr(df[f], df["ccn"])[0],
                     "spearman_rho": stats.spearmanr(df[f], df["ccn"])[0],
                     "impurity_importance": rf.feature_importances_[i],
                     "permutation_importance": perm.importances_mean[i],
                     "permutation_sd": perm.importances_std[i]})
    imp = pd.DataFrame(rows)
    for col in ["spearman_rho", "impurity_importance", "permutation_importance"]:
        imp[f"rank_{col}"] = imp[col].abs().rank(ascending=False).astype(int)
    imp.to_csv(config.RESULTS / "importance.csv", index=False)

    # grouped permutation of the collinear size block
    rng = np.random.default_rng(SEED)
    base = f1_score(yte, rf.predict(Xte), average="macro")
    drops = []
    for _ in range(10):
        Xp = Xte.copy()
        idx = rng.permutation(len(Xp))
        Xp[config.SIZE_FEATURES] = Xte[config.SIZE_FEATURES].to_numpy()[idx]
        drops.append(base - f1_score(yte, rf.predict(Xp), average="macro"))

    # reduced model: one size metric only (correlated size metrics removed)
    cv = StratifiedKFold(n_splits=10, shuffle=True, random_state=SEED)
    full = cross_val_score(clone(rf), X, y, cv=cv, scoring="f1_macro")
    reduced_cols = ["nloc", "parameter_count", "is_php"]
    reduced = cross_val_score(clone(rf), df[reduced_cols], y, cv=cv, scoring="f1_macro")
    tokens_only = cross_val_score(clone(rf), df[["token_count"]], y, cv=cv, scoring="f1_macro")

    tau = {f"{a}_vs_{b}": stats.kendalltau(imp[f"rank_{a}"], imp[f"rank_{b}"])[0]
           for a, b in [("spearman_rho", "impurity_importance"), ("spearman_rho", "permutation_importance"),
                        ("impurity_importance", "permutation_importance")]}
    size_rho = df[config.SIZE_FEATURES].corr("spearman")
    extra = {"heldout_macro_f1": base, "grouped_size_permutation_drop": float(np.mean(drops)),
             "grouped_size_permutation_sd": float(np.std(drops)),
             "cv_macro_f1_full": float(full.mean()), "cv_macro_f1_full_sd": float(full.std()),
             "cv_macro_f1_reduced_nloc_param_lang": float(reduced.mean()), "cv_macro_f1_reduced_sd": float(reduced.std()),
             "cv_macro_f1_token_count_only": float(tokens_only.mean()),
             "kendall_tau": tau, "size_metric_spearman": size_rho.round(3).to_dict()}
    (config.RESULTS / "importance_extra.json").write_text(json.dumps(extra, indent=2, default=float))
    return {"table": imp, "extra": extra}


if __name__ == "__main__":
    r = run(pd.read_csv(config.DATA / "functions.csv"))
    print(r["table"].round(3).to_string(index=False))
    print(json.dumps(r["extra"], indent=2, default=float))

"""RQ2: how accurately do six classifiers assign Low/Medium/High CC risk from size and
interface metrics, overall and per class?

Protocol: repeated stratified 10-fold cross-validation (3 repeats, 30 folds) for model
comparison (Friedman test + Nemenyi critical difference on fold-wise macro-F1), plus one
stratified 80/20 split for confusion matrices, per-class confidence intervals and exact
McNemar tests. Scale-sensitive models get log-transformed (and, for the SVM, standardized)
inputs inside a pipeline, so no information leaks from test folds.
"""
from __future__ import annotations

import json
import time

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, ClassifierMixin, clone
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.metrics import confusion_matrix
from sklearn.model_selection import RepeatedStratifiedKFold, train_test_split
from sklearn.naive_bayes import GaussianNB
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import FunctionTransformer, LabelEncoder, StandardScaler
from sklearn.svm import SVC
from sklearn.tree import DecisionTreeClassifier
from xgboost import XGBClassifier

from . import config
from .stats_utils import classification_summary, clopper_pearson, friedman_nemenyi, mcnemar_exact

SEED = config.SEED


class XGB(BaseEstimator, ClassifierMixin):
    """XGBoost with string labels (XGBoost itself needs integer-coded classes)."""

    def __init__(self, n_estimators=300, max_depth=6, learning_rate=0.1, random_state=SEED, n_jobs=2):
        self.n_estimators, self.max_depth, self.learning_rate = n_estimators, max_depth, learning_rate
        self.random_state, self.n_jobs = random_state, n_jobs

    def fit(self, X, y):
        self.le_ = LabelEncoder().fit(y)
        self.classes_ = self.le_.classes_
        self.model_ = XGBClassifier(n_estimators=self.n_estimators, max_depth=self.max_depth,
                                    learning_rate=self.learning_rate, random_state=self.random_state,
                                    n_jobs=self.n_jobs, tree_method="hist", eval_metric="mlogloss")
        self.model_.fit(X, self.le_.transform(y))
        return self

    def predict(self, X):
        return self.le_.inverse_transform(self.model_.predict(X))


def first_column(X):
    return np.asarray(X)[:, :1]


def main_models() -> dict:
    return {
        "Naive Bayes": make_pipeline(FunctionTransformer(np.log1p), GaussianNB()),
        "Decision tree": DecisionTreeClassifier(random_state=SEED),
        "Random forest": RandomForestClassifier(n_estimators=300, n_jobs=2, random_state=SEED),
        "SVM": make_pipeline(FunctionTransformer(np.log1p), StandardScaler(),
                             SVC(kernel="rbf", C=1.0, gamma="scale", cache_size=1000)),
        "Gradient boosting": GradientBoostingClassifier(random_state=SEED),
        "XGBoost": XGB(),
    }


def reference_models() -> dict:
    return {
        "Majority class": DummyClassifier(strategy="most_frequent"),
        "NLOC only (depth-2 tree)": make_pipeline(FunctionTransformer(first_column),
                                                  DecisionTreeClassifier(max_depth=2, random_state=SEED)),
        "Random forest, class-balanced": RandomForestClassifier(n_estimators=300, n_jobs=2,
                                                                class_weight="balanced", random_state=SEED),
    }


def design(df: pd.DataFrame):
    df = df.assign(is_php=(df["language"] == "PHP").astype(int))
    return df[config.FEATURES].to_numpy(float), df["risk"].to_numpy()


def run(df: pd.DataFrame, n_repeats: int = 3) -> dict:
    out = config.RESULTS
    out.mkdir(parents=True, exist_ok=True)
    X, y = design(df)
    models = {**main_models(), **reference_models()}

    # ---- repeated stratified 10-fold cross-validation
    cv = RepeatedStratifiedKFold(n_splits=10, n_repeats=n_repeats, random_state=SEED)
    rows = []
    t0 = time.time()
    for fold, (tr, te) in enumerate(cv.split(X, y)):
        for name, model in models.items():
            pred = clone(model).fit(X[tr], y[tr]).predict(X[te])
            rows.append({"fold": fold, "model": name, **classification_summary(y[te], pred)})
        print(f"fold {fold + 1}/{10 * n_repeats} done ({time.time() - t0:.0f}s)", flush=True)
    folds = pd.DataFrame(rows)
    folds.to_csv(out / "classification_folds.csv", index=False)
    summary = folds.drop(columns="fold").groupby("model").agg(["mean", "std"])
    summary.columns = [f"{a}_{b}" for a, b in summary.columns]
    summary = summary.reindex(list(models))
    summary.to_csv(out / "classification_cv.csv")
    six = folds[folds["model"].isin(main_models())].pivot(index="fold", columns="model", values="macro_f1")
    friedman = friedman_nemenyi(six)

    # ---- held-out split: confusion matrices, per-class CIs, McNemar
    Xtr, Xte, ytr, yte = train_test_split(X, y, test_size=0.2, stratify=y, random_state=SEED)
    preds, test = {}, {}
    for name, model in models.items():
        preds[name] = clone(model).fit(Xtr, ytr).predict(Xte)
        s = classification_summary(yte, preds[name])
        cm = confusion_matrix(yte, preds[name], labels=config.RISK_ORDER)
        s["confusion"] = cm.tolist()
        for i, lab in enumerate(config.RISK_ORDER):
            s[f"{lab}_recall_ci"] = clopper_pearson(int(cm[i, i]), int(cm[i].sum()))
        test[name] = s
    mcn = [{"model": name, **mcnemar_exact(yte, preds["Random forest"], preds[name])}
           for name in models if name != "Random forest"]
    pd.DataFrame(mcn).to_csv(out / "mcnemar_vs_random_forest.csv", index=False)
    result = {"cv_summary": summary.round(4).reset_index().to_dict(orient="records"), "friedman": friedman,
              "test_split": test, "test_size": int(len(yte)), "mcnemar": mcn,
              "class_counts": pd.Series(y).value_counts().to_dict()}
    (out / "classification.json").write_text(json.dumps(result, indent=2, default=float))
    return result


if __name__ == "__main__":
    res = run(pd.read_csv(config.DATA / "functions.csv"))
    cols = ["accuracy_mean", "macro_f1_mean", "macro_f1_std", "balanced_accuracy_mean", "mcc_mean",
            "Medium_recall_mean", "High_recall_mean"]
    print(pd.DataFrame(res["cv_summary"]).set_index("model")[cols].round(3))
    print(res["friedman"])

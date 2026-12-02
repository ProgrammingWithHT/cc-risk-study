"""Replication of the text-based approach of Odeh et al. (2024): character-bigram counts of the
source code (CountVectorizer) with a Multinomial Naive Bayes classifier.

Tasks
  A. CC level CC01..CC10 (exact CC of 1-10), as in Odeh et al.
     A1 natural distribution of the corpus; A2 balanced sample (<= 360 functions per level,
     about the size of Odeh et al.'s 3,598-sample curated set).
  B. Three risk levels (Low / Medium / High) on all functions.
Each task is evaluated with stratified 10-fold cross-validation and compared with
(i) a random forest on the size/interface metrics and (ii) a rule-based reference that counts
decision tokens (CC = decisions + 1), which is how static analysers compute CC.
"""
from __future__ import annotations

import gzip
import json

import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.ensemble import RandomForestClassifier
from sklearn.feature_extraction.text import CountVectorizer
from sklearn.metrics import confusion_matrix
from sklearn.model_selection import StratifiedKFold, cross_val_predict, train_test_split
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import make_pipeline

from . import config
from .metrics import risk_level
from .stats_utils import classification_summary

SEED = config.SEED
LEVELS = [f"CC{i:02d}" for i in range(1, 11)]


def load_sources() -> dict:
    with gzip.open(config.INTERIM / "sources.jsonl.gz", "rt", encoding="utf-8") as fh:
        return {r["id"]: r["code"] for r in map(json.loads, fh)}


def mnb() :
    return make_pipeline(CountVectorizer(analyzer="char", ngram_range=(2, 2), lowercase=False),
                         MultinomialNB(alpha=1.0))


def cv_eval(model, X, y, labels) -> tuple[dict, np.ndarray]:
    cv = StratifiedKFold(n_splits=10, shuffle=True, random_state=SEED)
    pred = cross_val_predict(clone(model), X, y, cv=cv, n_jobs=1)
    return classification_summary(y, pred, labels=labels), pred


def per_class(summary: dict, labels) -> dict:
    return {lab: {k: summary[f"{lab}_{k}"] for k in ("precision", "recall", "f1", "support")} for lab in labels}


def run(df: pd.DataFrame) -> dict:
    src = load_sources()
    df = df[df["id"].isin(src)].copy()
    df["code"] = df["id"].map(src)
    df["is_php"] = (df["language"] == "PHP").astype(int)
    df["rule_cc"] = df["decision_tokens"] + 1
    rf = RandomForestClassifier(n_estimators=300, n_jobs=2, random_state=SEED)
    out: dict = {}

    # ---- Task A: exact CC level 1..10
    a = df[df["ccn"] <= 10].copy()
    a["level"] = a["ccn"].map(lambda c: f"CC{c:02d}")
    keep = [i for _, g in a.groupby("level") for i in g.sample(min(len(g), 360), random_state=SEED).index]
    balanced = a.loc[keep]
    for tag, data in [("A1_natural", a), ("A2_balanced", balanced)]:
        y = data["level"].to_numpy()
        s_mnb, p_mnb = cv_eval(mnb(), data["code"].to_numpy(), y, LEVELS)
        s_rf, _ = cv_eval(rf, data[config.FEATURES].to_numpy(float), y, LEVELS)
        rule = data["rule_cc"].clip(1, 10).map(lambda c: f"CC{c:02d}").to_numpy()
        s_rule = classification_summary(y, rule, labels=LEVELS)
        out[tag] = {"n": int(len(data)), "class_counts": data["level"].value_counts().reindex(LEVELS).fillna(0).astype(int).to_dict(),
                    "mnb_bigrams": {k: v for k, v in s_mnb.items() if "_" not in k or k in ("macro_f1", "weighted_f1", "balanced_accuracy")},
                    "mnb_per_class": per_class(s_mnb, LEVELS),
                    "random_forest_metrics": {k: s_rf[k] for k in ("accuracy", "macro_f1", "balanced_accuracy", "mcc")},
                    "rule_reference": {k: s_rule[k] for k in ("accuracy", "macro_f1", "balanced_accuracy", "mcc")},
                    "within_one_level_mnb": float(np.mean(np.abs(data["ccn"].to_numpy() - np.array([int(p[2:]) for p in p_mnb])) <= 1)),
                    "confusion_mnb": confusion_matrix(y, p_mnb, labels=LEVELS).tolist()}

    # Odeh-style single 80/20 split on the balanced sample (the protocol of the original paper)
    tr, te = train_test_split(balanced, test_size=0.2, stratify=balanced["level"], random_state=SEED)
    pred = clone(mnb()).fit(tr["code"], tr["level"]).predict(te["code"])
    out["A2_balanced_holdout"] = {k: v for k, v in classification_summary(te["level"], pred, labels=LEVELS).items()
                                  if k in ("accuracy", "macro_f1", "balanced_accuracy", "mcc")}

    # ---- Task B: three risk levels on all functions
    y = df["risk"].to_numpy()
    s_mnb, _ = cv_eval(mnb(), df["code"].to_numpy(), y, config.RISK_ORDER)
    s_rf, _ = cv_eval(rf, df[config.FEATURES].to_numpy(float), y, config.RISK_ORDER)
    rule_risk = df["rule_cc"].map(risk_level).to_numpy()
    out["B_risk"] = {"n": int(len(df)),
                     "mnb_bigrams": {k: s_mnb[k] for k in s_mnb if not k.endswith("support")},
                     "random_forest_metrics": {k: s_rf[k] for k in s_rf if not k.endswith("support")},
                     "rule_reference": classification_summary(y, rule_risk)}

    # ---- does the bigram model transfer across languages?
    xl = {}
    for train_lang, test_lang in [("JavaScript", "PHP"), ("PHP", "JavaScript")]:
        tr, te = df[df["language"] == train_lang], df[df["language"] == test_lang]
        p = clone(mnb()).fit(tr["code"], tr["risk"]).predict(te["code"])
        xl[f"{train_lang}->{test_lang}"] = {k: v for k, v in classification_summary(te["risk"], p).items()
                                            if k in ("accuracy", "macro_f1", "mcc", "Medium_recall", "High_recall")}
    out["B_cross_language_mnb"] = xl
    (config.RESULTS / "text_model.json").write_text(json.dumps(out, indent=2, default=float))
    return out


if __name__ == "__main__":
    r = run(pd.read_csv(config.DATA / "functions.csv"))
    for t in ("A1_natural", "A2_balanced"):
        print(t, r[t]["n"], {k: round(r[t]["mnb_bigrams"][k], 3) for k in ("accuracy", "macro_f1")},
              "RF", {k: round(v, 3) for k, v in r[t]["random_forest_metrics"].items()},
              "rule", {k: round(v, 3) for k, v in r[t]["rule_reference"].items()})
    print("A2 holdout", {k: round(v, 3) for k, v in r["A2_balanced_holdout"].items()})
    print("B", {k: round(r["B_risk"]["mnb_bigrams"][k], 3) for k in ("accuracy", "macro_f1", "mcc", "Medium_recall", "High_recall")})
    print("xl", r["B_cross_language_mnb"])

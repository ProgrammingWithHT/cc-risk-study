"""Generalisation checks for the metric-based random forest.

  * cross-language: train on all JavaScript functions, test on PHP, and the reverse;
  * leave-one-project-out: train on 15 projects, test on the held-out one.
These test the claim that the size-risk relationship is language-independent and whether it
transfers to unseen codebases.
"""
from __future__ import annotations

import json

import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import StratifiedKFold, cross_val_predict

from . import config
from .stats_utils import classification_summary

KEEP = ["accuracy", "macro_f1", "balanced_accuracy", "mcc", "Medium_recall", "High_recall",
        "Medium_support", "High_support"]


def rf():
    return RandomForestClassifier(n_estimators=300, n_jobs=2, random_state=config.SEED)


def run(df: pd.DataFrame) -> dict:
    df = df.assign(is_php=(df["language"] == "PHP").astype(int))
    rows = []
    for lang in ["JavaScript", "PHP"]:
        part = df[df["language"] == lang]
        cv = StratifiedKFold(n_splits=10, shuffle=True, random_state=config.SEED)
        pred = cross_val_predict(rf(), part[config.FEATURES], part["risk"], cv=cv)
        rows.append({"setting": f"Within {lang} (10-fold CV)",
                     **{k: v for k, v in classification_summary(part["risk"], pred).items() if k in KEEP}})
    for a, b in [("JavaScript", "PHP"), ("PHP", "JavaScript")]:
        tr, te = df[df["language"] == a], df[df["language"] == b]
        pred = rf().fit(tr[config.FEATURES], tr["risk"]).predict(te[config.FEATURES])
        rows.append({"setting": f"Train {a}, test {b}",
                     **{k: v for k, v in classification_summary(te["risk"], pred).items() if k in KEEP}})
    xl = pd.DataFrame(rows)
    xl.to_csv(config.RESULTS / "cross_language.csv", index=False)

    lopo = []
    for proj in sorted(df["project"].unique()):
        tr, te = df[df["project"] != proj], df[df["project"] == proj]
        pred = rf().fit(tr[config.FEATURES], tr["risk"]).predict(te[config.FEATURES])
        s = classification_summary(te["risk"], pred)
        lopo.append({"project": proj, "language": te["language"].iloc[0], "n": len(te),
                     **{k: s[k] for k in KEEP}})
    lp = pd.DataFrame(lopo)
    lp.to_csv(config.RESULTS / "leave_one_project_out.csv", index=False)
    summary = {"lopo_macro_f1_median": float(lp["macro_f1"].median()),
               "lopo_macro_f1_min": float(lp["macro_f1"].min()), "lopo_macro_f1_max": float(lp["macro_f1"].max()),
               "lopo_mcc_median": float(lp["mcc"].median()),
               "lopo_weighted_mcc": float((lp["mcc"] * lp["n"]).sum() / lp["n"].sum())}
    (config.RESULTS / "generalization.json").write_text(json.dumps(summary, indent=2))
    return {"cross_language": xl, "lopo": lp, "summary": summary}


if __name__ == "__main__":
    r = run(pd.read_csv(config.DATA / "functions.csv"))
    print(r["cross_language"].round(3).to_string(index=False))
    print(r["lopo"][["project", "n", "macro_f1", "mcc", "High_recall"]].round(3).to_string(index=False))
    print(r["summary"])

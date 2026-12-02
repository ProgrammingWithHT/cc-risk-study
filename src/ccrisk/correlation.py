"""RQ1: how strongly are size, interface and maintainability metrics associated with CC?

Follows the correlation design of De Silva et al. (Pearson's r between CC and lines of code,
and between CC and the Maintainability Index), and extends it with Spearman's rho, 95%
confidence intervals, three aggregation levels (function, file, project) and a partial
correlation that removes the size terms contained in the Maintainability Index.
"""
from __future__ import annotations

import json

import pandas as pd

from . import config
from .metrics import maintainability_index
from .stats_utils import correlate, partial_spearman

METRICS = {"nloc": "NLOC", "token_count": "Token count", "length": "Length",
           "parameter_count": "PARAM", "halstead_volume": "Halstead volume", "mi": "Maintainability Index"}


def run(df: pd.DataFrame, files: pd.DataFrame) -> dict:
    out_dir = config.RESULTS
    out_dir.mkdir(parents=True, exist_ok=True)

    # 1. Function level, overall and by language
    rows = []
    for scope, part in [("All", df)] + list(df.groupby("language")):
        for col, label in METRICS.items():
            rows.append({"scope": scope, "metric": label, **correlate(part["ccn"], part[col])})
    func = pd.DataFrame(rows)
    func.to_csv(out_dir / "correlation_function.csv", index=False)

    # 2. De Silva replication at three aggregation levels: CC vs LOC and CC vs MI
    proj = files.groupby("project").agg(ccn_total=("ccn_total", "sum"), nloc=("nloc", "sum"),
                                        mi=("mi", "mean")).reset_index()
    levels = []
    for level, data, cc, loc, mi in [("Function", df, "ccn", "nloc", "mi"),
                                     ("File", files[files["n_functions"] > 0], "ccn_total", "nloc", "mi"),
                                     ("Project", proj, "ccn_total", "nloc", "mi")]:
        for pair, col in [("CC vs LOC", loc), ("CC vs MI", mi)]:
            levels.append({"level": level, "pair": pair, **correlate(data[cc], data[col])})
    lev = pd.DataFrame(levels)
    lev.to_csv(out_dir / "correlation_levels.csv", index=False)
    proj.to_csv(out_dir / "project_aggregates.csv", index=False)

    # 3. Inter-metric matrices (for the heatmap)
    cols = ["ccn"] + list(METRICS)
    df[cols].corr("pearson").to_csv(out_dir / "correlation_matrix_pearson.csv")
    df[cols].corr("spearman").to_csv(out_dir / "correlation_matrix_spearman.csv")

    # 4. How much of the CC-MI association is built into the MI formula?
    mi_without_cc = [maintainability_index(v, 0, max(n, 1), 100.0 * c / max(n, 1))
                     for v, n, c in zip(df["halstead_volume"], df["nloc"], df["comment_lines"])]
    extra = {
        "partial_spearman_cc_mi_given_size": partial_spearman(
            df["ccn"], df["mi"], df[["nloc", "halstead_volume"]]),
        "partial_spearman_cc_nloc_given_tokens": partial_spearman(
            df["ccn"], df["nloc"], df[["token_count"]]),
        "spearman_cc_vs_mi_without_cc_term": correlate(df["ccn"], mi_without_cc)["spearman_rho"],
        "share_variance_cc_explained_by_best_size_metric":
            float(max(correlate(df["ccn"], df[c])["pearson_r"] ** 2 for c in ["nloc", "token_count", "length"])),
        "n_functions": int(len(df)), "n_files": int(len(files[files["n_functions"] > 0])),
        "n_projects": int(df["project"].nunique()),
    }
    (out_dir / "correlation_extra.json").write_text(json.dumps(extra, indent=2))
    return {"function": func, "levels": lev, "extra": extra}


if __name__ == "__main__":
    d = pd.read_csv(config.DATA / "functions.csv")
    f = pd.read_csv(config.DATA / "files.csv")
    res = run(d, f)
    print(res["levels"][["level", "pair", "n", "pearson_r", "spearman_rho"]].round(3))
    print(json.dumps(res["extra"], indent=2))

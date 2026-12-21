"""Run the whole study end to end and collect the numbers reported in the paper.

    python -m ccrisk.run_all                       # every step (mining uses cached clones)
    python -m ccrisk.run_all --skip-mine           # reuse data/functions.csv
    python -m ccrisk.run_all --steps summary,figures   # only rebuild summary.json and figures
    python -m ccrisk.run_all --quick               # 1 CV repeat instead of 3 (fast check)

Every number quoted in the manuscript is written to results/summary.json, so the paper can be
checked against a single file.
"""
from __future__ import annotations

import argparse
import json
import platform
import time

import pandas as pd

from . import classify, config, correlation, figures, generalize, importance, mine, synthetic, text_model
from .metrics import risk_level

STEPS = ["mine", "correlation", "classify", "importance", "text", "generalize", "synthetic", "summary", "figures"]


def _step(name: str, fn, *args, **kwargs):
    t0 = time.time()
    print(f"==> {name}", flush=True)
    out = fn(*args, **kwargs)
    print(f"    done in {time.time() - t0:.0f}s", flush=True)
    return out


def describe(df: pd.DataFrame, projects: pd.DataFrame) -> dict:
    risk = pd.crosstab(df["language"], df["risk"]).reindex(columns=config.RISK_ORDER)
    return {
        "n_functions": int(len(df)), "n_projects": int(df["project"].nunique()),
        "functions_by_language": df.groupby("language").size().to_dict(),
        "kloc_total": round(float(projects["kloc"].sum()), 1),
        "kloc_by_language": projects.groupby("language")["kloc"].sum().round(1).to_dict(),
        "files_analysed": int(projects["files_analysed"].sum()),
        "files_by_language": projects.groupby("language")["files_analysed"].sum().to_dict(),
        "files_skipped_generated": int(projects["files_skipped_generated"].sum()),
        "functions_raw": int(projects["functions_raw"].sum()),
        "duplicates_removed": int(projects["functions_raw"].sum() - len(df)),
        "risk_counts": df["risk"].value_counts().reindex(config.RISK_ORDER).to_dict(),
        "risk_share": df["risk"].value_counts(normalize=True).reindex(config.RISK_ORDER).round(4).to_dict(),
        "risk_by_language": risk.to_dict(orient="index"),
        "ccn_median": float(df["ccn"].median()), "ccn_mean": float(df["ccn"].mean()),
        "ccn_max": int(df["ccn"].max()), "nloc_median": float(df["nloc"].median()),
        "nloc_mean": float(df["nloc"].mean()),
        "share_ccn_le_10": float((df["ccn"] <= 10).mean()),
        "rule_cc_exact_agreement": float((df["decision_tokens"] + 1 == df["ccn"]).mean()),
        "rule_cc_within_one": float(((df["decision_tokens"] + 1 - df["ccn"]).abs() <= 1).mean()),
        **lizard_extra_summary(df),
        "metric_summary": df[["nloc", "ccn", "token_count", "parameter_count", "length", "halstead_volume", "mi"]]
        .describe(percentiles=[0.5, 0.9, 0.99]).round(2).to_dict(),
    }


def lizard_extra_summary(df: pd.DataFrame) -> dict:
    """How much the tokens Lizard counts beyond real decisions (PHP nullable types and
    keyword-named methods, JavaScript default parameters) matter for CC and the risk bands."""
    extra = df["lizard_extra_tokens"]
    cc_without = (df["ccn"] - extra).clip(lower=1)
    moved = df["risk"] != cc_without.map(risk_level)
    return {
        "rule_plus_lizard_extra_exact_agreement": float((df["decision_tokens"] + extra + 1 == df["ccn"]).mean()),
        "functions_with_lizard_extra": int((extra > 0).sum()),
        "functions_with_lizard_extra_by_language": df[extra > 0].groupby("language").size().to_dict(),
        "share_with_lizard_extra_by_language": (df.assign(x=extra > 0).groupby("language")["x"].mean()
                                                .round(4).to_dict()),
        "band_changes_without_lizard_extra": int(moved.sum()),
        "spearman_cc_nloc_without_lizard_extra": float(cc_without.corr(df["nloc"], method="spearman")),
    }


def collect_summary() -> dict:
    """Assemble results/summary.json from the files the analysis steps wrote."""
    R = config.RESULTS
    df = pd.read_csv(config.DATA / "functions.csv")
    projects = pd.read_csv(config.DATA / "projects.csv")
    s = {"dataset": describe(df, projects)}
    s["correlation"] = {"levels": pd.read_csv(R / "correlation_levels.csv").round(4).to_dict(orient="records"),
                        "function": pd.read_csv(R / "correlation_function.csv").round(4).to_dict(orient="records"),
                        **json.loads((R / "correlation_extra.json").read_text())}
    s["classification"] = json.loads((R / "classification.json").read_text())
    s["importance"] = {"table": pd.read_csv(R / "importance.csv").round(4).to_dict(orient="records"),
                       **json.loads((R / "importance_extra.json").read_text())}
    s["text_model"] = json.loads((R / "text_model.json").read_text())
    s["generalization"] = {
        "cross_language": pd.read_csv(R / "cross_language.csv").round(4).to_dict(orient="records"),
        "lopo": pd.read_csv(R / "leave_one_project_out.csv").round(4).to_dict(orient="records"),
        **json.loads((R / "generalization.json").read_text())}
    s["synthetic"] = json.loads((R / "synthetic_validation.json").read_text())
    s["environment"] = {"python": platform.python_version(), "seed": config.SEED, "packages": _versions()}
    (R / "summary.json").write_text(json.dumps(s, indent=2, default=float))
    return s


def _versions() -> dict:
    import importlib.metadata as md
    out = {}
    for p in ["lizard", "pandas", "numpy", "scipy", "scikit-learn", "xgboost", "matplotlib"]:
        try:
            out[p] = md.version(p)
        except md.PackageNotFoundError:
            out[p] = None
    return out


def main(argv=None) -> dict:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--skip-mine", action="store_true")
    ap.add_argument("--steps", help=f"comma-separated subset of {','.join(STEPS)}")
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--jobs", type=int, default=2)
    a = ap.parse_args(argv)
    steps = a.steps.split(",") if a.steps else [s for s in STEPS if not (a.skip_mine and s == "mine")]
    unknown = set(steps) - set(STEPS)
    if unknown:
        ap.error(f"unknown steps: {', '.join(sorted(unknown))}")
    config.RESULTS.mkdir(parents=True, exist_ok=True)
    if "mine" in steps:
        _step("mining", mine.main, ["--jobs", str(a.jobs)])
    df = pd.read_csv(config.DATA / "functions.csv")
    if "correlation" in steps:
        _step("RQ1 correlation", correlation.run, df, pd.read_csv(config.DATA / "files.csv"))
    if "classify" in steps:
        _step("RQ2 classification", classify.run, df, n_repeats=1 if a.quick else 3)
    if "importance" in steps:
        _step("RQ3 importance", importance.run, df)
    if "text" in steps:
        if (config.INTERIM / "sources.jsonl.gz").exists():
            _step("RQ4 text model (Odeh et al. replication)", text_model.run, df)
        else:   # function sources are regenerated by `make mine`, not committed (mixed licences)
            print("==> RQ4 text model skipped: data/interim/sources.jsonl.gz not found; run `make mine` "
                  "first. The committed results/text_model.json is kept.", flush=True)
    if "generalize" in steps:
        _step("generalisation", generalize.run, df)
    if "synthetic" in steps:
        _step("synthetic twin validation", synthetic.validate, df)
    summary = _step("summary", collect_summary) if "summary" in steps else {}
    if "figures" in steps:
        _step("figures", figures.main)
    return summary


if __name__ == "__main__":
    main()

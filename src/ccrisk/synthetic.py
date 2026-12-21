"""Privacy-preserving synthetic twin of a function-metrics dataset (Gaussian copula).

Use it on the machine that holds private metrics (for example, Lizard output from proprietary
code). Only the synthetic file and the report leave the organisation:

    python -m ccrisk.synthetic fit --input private_metrics.csv --output synthetic_metrics.csv \
        --report synthetic_report.json

The input needs the columns nloc, ccn, token_count, parameter_count, length and language.

Method. Each numeric column keeps its empirical marginal distribution; the dependence between
columns is modelled with a Gaussian copula (correlation of normal scores), fitted separately
per language and risk band (Low/Medium/High), so language and class proportions and the
class-specific relation between size and CC are preserved. A language whose smallest risk band
has fewer than 50 functions is modelled with one copula for the whole language, and a language
with fewer than 50 functions in total is left out (a report note says so), because so few
records cannot be synthesised without disclosing them. The latent
correlations are calibrated so that the Spearman correlations of the synthetic metrics match
the real ones despite ties in discrete columns. Sampling
is truncated at the (k+1)-th largest and smallest observed values (k = 5 by default): the k most
extreme values of every column are never reproduced, so no synthetic value can disclose an
individual outlying function.

Validation. `python -m ccrisk.synthetic validate` fits the generator on one half of a dataset
(the open-source corpus by default) and compares the synthetic data with the other half:
fidelity (Kolmogorov-Smirnov distances, correlation differences, class proportions), utility
(train on synthetic, test on real versus train on real, test on real) and privacy (distance to
the closest real record, and how often unique real records are reproduced, each compared with
a real holdout as the baseline).
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.neighbors import NearestNeighbors
from sklearn.preprocessing import StandardScaler

from . import config
from .metrics import risk_level
from .stats_utils import classification_summary

COLUMNS = ["nloc", "ccn", "token_count", "parameter_count", "length"]


def _nearest_psd(corr: np.ndarray) -> np.ndarray:
    vals, vecs = np.linalg.eigh((corr + corr.T) / 2)
    fixed = vecs @ np.diag(np.clip(vals, 1e-8, None)) @ vecs.T
    d = np.sqrt(np.diag(fixed))
    return fixed / np.outer(d, d)


class GaussianCopulaTwin:
    """Stratified Gaussian copula.

    One copula is fitted per stratum: per language and, when every risk band of that language
    has at least `min_stratum` functions, per language and risk band. Stratifying by the band
    keeps the class-specific relation between size and CC that a single copula smooths away.
    """

    def __init__(self, columns=COLUMNS, by_risk: bool = True, min_stratum: int = 50, tail_k: int = 5,
                 calibrate: int = 8, seed: int = config.SEED):
        self.columns, self.by_risk, self.min_stratum = list(columns), by_risk, min_stratum
        self.tail_k, self.calibrate, self.seed = tail_k, calibrate, seed

    def _calibrate(self, corr: np.ndarray, sorted_cols: np.ndarray, target: np.ndarray,
                   rng: np.random.Generator) -> np.ndarray:
        """NORTA-style calibration: adjust the latent normal correlation until the Spearman matrix
        of the sampled (discrete, tail-truncated) metrics matches the observed one. Without it,
        ties in discrete metrics such as CC (many functions have CC = 1) attenuate the dependence."""
        m = int(min(max(4000, len(sorted_cols)), 20000))
        d = len(self.columns)
        for _ in range(self.calibrate):
            U = stats.norm.cdf(rng.multivariate_normal(np.zeros(d), corr, size=m))
            X = np.column_stack([self._quantile(sorted_cols[:, j], U[:, j]) for j in range(d)])
            got = np.nan_to_num(stats.spearmanr(X).statistic, nan=0.0)
            step = target - got
            np.fill_diagonal(step, 0.0)
            if np.abs(step).max() < 0.005:
                break
            corr = _nearest_psd(np.clip(corr + step, -0.995, 0.995) * (1 - np.eye(d)) + np.eye(d))
        return corr

    def _strata(self, df: pd.DataFrame) -> pd.Series:
        risk = df["ccn"].map(risk_level)
        keys = pd.Series(list(zip(df["language"], ["*"] * len(df))), index=df.index)
        if self.by_risk:
            for lang, part in df.groupby("language"):
                counts = risk[part.index].value_counts()
                if len(counts) == len(config.RISK_ORDER) and counts.min() >= self.min_stratum:
                    keys[part.index] = list(zip(part["language"], risk[part.index]))
                else:
                    print(f"note: {lang}: a risk band has fewer than {self.min_stratum} functions; "
                          "modelled with one copula for the language")
        return keys

    def fit(self, df: pd.DataFrame) -> "GaussianCopulaTwin":
        df = check_input(df, self.columns)
        self.groups_, self.skipped_ = {}, {}
        rng = np.random.default_rng(self.seed + 1)
        keys = self._strata(df)
        strata = sorted(keys.groupby(keys).groups.items())
        total = sum(len(idx) for key, idx in strata if len(idx) >= self.min_stratum)
        if total == 0:
            raise ValueError(f"too few functions for a synthetic twin: every language has fewer than "
                             f"{self.min_stratum} functions")
        for key, idx in strata:
            if len(idx) < self.min_stratum:
                self.skipped_[f"{key[0]}/{key[1]}"] = len(idx)
                print(f"note: {key[0]} has only {len(idx)} functions; left out of the twin")
                continue
            X = df.loc[idx, self.columns].to_numpy(float)
            n = len(X)
            U = (stats.rankdata(X, axis=0) - 0.5) / n
            corr = _nearest_psd(np.nan_to_num(np.corrcoef(stats.norm.ppf(U), rowvar=False), nan=0.0)
                                + np.eye(len(self.columns)) * 1e-9)
            srt = np.sort(X, axis=0)
            if self.calibrate:
                target = np.nan_to_num(stats.spearmanr(X).statistic, nan=0.0)
                corr = self._calibrate(corr, srt, target, rng)
            self.groups_[key] = {"n": n, "share": n / total, "sorted": srt, "corr": corr}
        return self

    def _quantile(self, col: np.ndarray, u: np.ndarray) -> np.ndarray:
        n = len(col)
        k = min(self.tail_k, max(n // 2 - 1, 0))
        pos = np.clip(u * (n - 1), k, n - 1 - k)          # truncate both tails at the k-th order statistic
        lo = np.floor(pos).astype(int)
        hi = np.minimum(lo + 1, n - 1)
        return np.rint(col[lo] + (col[hi] - col[lo]) * (pos - lo))

    def sample(self, n: int) -> pd.DataFrame:
        rng = np.random.default_rng(self.seed)
        names = list(self.groups_)
        counts = rng.multinomial(n, [self.groups_[g]["share"] for g in names])
        frames = []
        for g, k in zip(names, counts):
            m = self.groups_[g]
            U = stats.norm.cdf(rng.multivariate_normal(np.zeros(len(self.columns)), m["corr"], size=k))
            X = np.column_stack([self._quantile(m["sorted"][:, j], U[:, j]) for j in range(len(self.columns))])
            frames.append(pd.DataFrame(X, columns=self.columns).assign(language=g[0]))
        out = pd.concat(frames, ignore_index=True)
        out["ccn"] = out["ccn"].clip(lower=1)
        out["nloc"] = out["nloc"].clip(lower=1)
        out["token_count"] = out["token_count"].clip(lower=1)
        out["parameter_count"] = out["parameter_count"].clip(lower=0)
        out["length"] = np.maximum(out["length"], out["nloc"])
        out = out.astype({c: int for c in self.columns})
        out["risk"] = out["ccn"].map(risk_level)
        return out.sample(frac=1, random_state=self.seed).reset_index(drop=True)


def check_input(df: pd.DataFrame, columns=COLUMNS) -> pd.DataFrame:
    """Reject inputs the generator cannot model faithfully: missing columns, missing or negative
    values. Rows with a missing value are dropped with a note rather than imputed."""
    missing = [c for c in list(columns) + ["language"] if c not in df.columns]
    if missing:
        raise ValueError(f"input lacks the column(s) {', '.join(missing)}")
    bad = df[list(columns)].isna().any(axis=1) | df["language"].isna()
    if bad.any():
        print(f"note: {int(bad.sum())} rows with missing values dropped")
        df = df[~bad]
    if (df[list(columns)] < 0).any().any():
        raise ValueError("metrics must be non-negative")
    if (df["ccn"] < 1).any():
        raise ValueError("cyclomatic complexity must be at least 1")
    return df


# ---------------------------------------------------------------- evaluation
def fidelity(real: pd.DataFrame, synth: pd.DataFrame) -> dict:
    ks = {c: float(stats.ks_2samp(real[c], synth[c]).statistic) for c in COLUMNS}
    diff = (real[COLUMNS].corr("spearman") - synth[COLUMNS].corr("spearman")).abs().to_numpy()
    off = diff[~np.eye(len(COLUMNS), dtype=bool)]
    rho_cc = {c: (float(stats.spearmanr(real["ccn"], real[c])[0]), float(stats.spearmanr(synth["ccn"], synth[c])[0]))
              for c in COLUMNS if c != "ccn"}
    return {"ks_statistic": ks, "max_abs_spearman_difference": float(off.max()),
            "mean_abs_spearman_difference": float(off.mean()),
            "spearman_with_cc_real_vs_synthetic": rho_cc,
            "risk_share_real": real["risk"].value_counts(normalize=True).reindex(config.RISK_ORDER, fill_value=0.0)
            .round(4).to_dict(),
            "risk_share_synthetic": synth["risk"].value_counts(normalize=True).reindex(config.RISK_ORDER, fill_value=0.0)
            .round(4).to_dict(),
            "language_share_real": real["language"].value_counts(normalize=True).round(4).to_dict(),
            "language_share_synthetic": synth["language"].value_counts(normalize=True).round(4).to_dict()}


def _features(df: pd.DataFrame) -> np.ndarray:
    return df.assign(is_php=(df["language"] == "PHP").astype(int))[config.FEATURES].to_numpy(float)


def utility(train: pd.DataFrame, synth: pd.DataFrame, holdout: pd.DataFrame) -> dict:
    keep = ("accuracy", "macro_f1", "mcc", "Medium_recall", "High_recall")
    res = {}
    for tag, data in [("train_real_test_real", train), ("train_synthetic_test_real", synth)]:
        rf = RandomForestClassifier(n_estimators=300, n_jobs=2, random_state=config.SEED)
        pred = rf.fit(_features(data), data["risk"]).predict(_features(holdout))
        s = classification_summary(holdout["risk"], pred)
        res[tag] = {k: float(s[k]) for k in keep}
    return res


def distances_to_closest_record(train: pd.DataFrame, other: pd.DataFrame) -> np.ndarray:
    """Euclidean distance from each row of `other` to its nearest row of `train`, measured on
    standardized log1p metrics (so a 10-line difference matters more for small functions)."""
    def emb(d):
        return np.log1p(d[COLUMNS].to_numpy(float))
    scaler = StandardScaler().fit(emb(train))
    nn = NearestNeighbors(n_neighbors=1).fit(scaler.transform(emb(train)))
    return nn.kneighbors(scaler.transform(emb(other)))[0].ravel()


def privacy(train: pd.DataFrame, synth: pd.DataFrame, holdout: pd.DataFrame) -> dict:
    d_syn = distances_to_closest_record(train, synth)
    d_hold = distances_to_closest_record(train, holdout)
    key = lambda d: d[COLUMNS + ["language"]].astype(str).agg("|".join, axis=1)  # noqa: E731
    k_train, k_syn, k_hold = key(train), set(key(synth)), set(key(holdout))
    counts = k_train.value_counts()
    unique = set(counts[counts == 1].index)
    return {"median_dcr_synthetic": float(np.median(d_syn)), "median_dcr_holdout": float(np.median(d_hold)),
            "p05_dcr_synthetic": float(np.percentile(d_syn, 5)), "p05_dcr_holdout": float(np.percentile(d_hold, 5)),
            "exact_match_share_synthetic": float(np.mean(d_syn == 0)),
            "exact_match_share_holdout": float(np.mean(d_hold == 0)),
            "unique_train_records": len(unique),
            "unique_records_reproduced_by_synthetic": float(len(unique & k_syn) / max(len(unique), 1)),
            "unique_records_also_in_holdout": float(len(unique & k_hold) / max(len(unique), 1))}


def validate(df: pd.DataFrame, out_dir: Path | None = None) -> dict:
    """Fit on a stratified half of `df`, evaluate against the other half.

    Without `out_dir` (the open-source corpus) the outputs go to results/ and data/synthetic/;
    with `out_dir` (e.g. private metrics) everything is written to that folder only.
    """
    df = check_input(df)[COLUMNS + ["language"]].copy()
    df["risk"] = df["ccn"].map(risk_level)
    strata = df["risk"] + df["language"]
    if strata.value_counts().min() < 2:          # a band with a single function cannot be split
        strata = df["language"] if df["language"].value_counts().min() >= 2 else None
    train, holdout = train_test_split(df, test_size=0.5, stratify=strata, random_state=config.SEED)
    synth = GaussianCopulaTwin().fit(train).sample(len(train))
    report = {"n_train": len(train), "n_holdout": len(holdout), "n_synthetic": len(synth),
              "fidelity": fidelity(train, synth), "utility": utility(train, synth, holdout),
              "privacy": privacy(train, synth, holdout)}
    # ablation: what risk-band strata and correlation calibration contribute
    report["ablation"] = {}
    for name, kw in [("one_copula_per_language_uncalibrated", dict(by_risk=False, calibrate=0)),
                     ("per_risk_band_uncalibrated", dict(by_risk=True, calibrate=0))]:
        alt = GaussianCopulaTwin(**kw).fit(train).sample(len(train))
        report["ablation"][name] = {
            "max_abs_spearman_difference": fidelity(train, alt)["max_abs_spearman_difference"],
            **{f"tstr_{k}": v for k, v in utility(train, alt, holdout)["train_synthetic_test_real"].items()}}
    if out_dir is None:
        res_dir, synth_path = config.RESULTS, config.DATA / "synthetic" / "synthetic_twin_of_open_source_train_half.csv"
        train_path = config.INTERIM / "synthetic_validation_train.csv"
    else:
        res_dir = Path(out_dir)
        synth_path, train_path = res_dir / "synthetic_twin_of_train_half.csv", res_dir / "real_train_half.csv"
    for d in (res_dir, synth_path.parent, train_path.parent):
        d.mkdir(parents=True, exist_ok=True)
    (res_dir / "synthetic_validation.json").write_text(json.dumps(report, indent=2))
    pd.concat([pd.DataFrame({"set": "synthetic", "dcr": distances_to_closest_record(train, synth)}),
               pd.DataFrame({"set": "real holdout", "dcr": distances_to_closest_record(train, holdout)})]
              ).to_csv(res_dir / "synthetic_dcr.csv", index=False)
    synth.to_csv(synth_path, index=False)
    train.to_csv(train_path, index=False)
    return report


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("fit", help="fit on a (private) metrics CSV and write a synthetic twin")
    f.add_argument("--input", required=True)
    f.add_argument("--output", required=True)
    f.add_argument("--report", default="synthetic_report.json")
    f.add_argument("--n", type=int, help="number of synthetic rows (default: same as input)")
    f.add_argument("--tail-k", type=int, default=5)
    f.add_argument("--min-stratum", type=int, default=50,
                   help="smallest risk band for which a separate copula is fitted (default 50)")
    f.add_argument("--no-risk-strata", action="store_true", help="one copula per language only")
    v = sub.add_parser("validate", help="fit on half of a dataset and evaluate on the other half")
    v.add_argument("--input", default=str(config.DATA / "functions.csv"))
    v.add_argument("--out-dir", help="folder for the report and files (default: results/ for the corpus)")
    a = ap.parse_args(argv)
    if a.cmd == "fit":
        real = check_input(pd.read_csv(a.input))
        real["risk"] = real["ccn"].map(risk_level)
        twin = GaussianCopulaTwin(by_risk=not a.no_risk_strata, min_stratum=a.min_stratum, tail_k=a.tail_k)
        synth = twin.fit(real).sample(a.n or len(real))
        synth.to_csv(a.output, index=False)
        kept = real[real["language"].isin({g[0] for g in twin.groups_})]
        rep = {"n_real": len(real), "n_synthetic": len(synth), "left_out": twin.skipped_,
               "fidelity": fidelity(kept, synth),
               "note": "Run `validate --input <private csv>` locally for utility and privacy checks."}
        Path(a.report).write_text(json.dumps(rep, indent=2))
        print(json.dumps(rep["fidelity"], indent=2))
    else:
        rep = validate(pd.read_csv(a.input), a.out_dir)
        print(json.dumps(rep, indent=2))


if __name__ == "__main__":
    main()

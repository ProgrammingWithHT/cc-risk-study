import numpy as np
import pandas as pd
import pytest

from ccrisk.metrics import risk_level
from ccrisk.synthetic import GaussianCopulaTwin, fidelity, validate


def toy(n=3000, seed=0):
    rng = np.random.default_rng(seed)
    nloc = np.rint(rng.lognormal(2.0, 0.9, n)) + 1
    ccn = np.maximum(1, np.rint(nloc / 4 + rng.normal(0, 1.5, n)))
    df = pd.DataFrame({"nloc": nloc, "ccn": ccn, "token_count": np.rint(nloc * rng.uniform(5, 9, n)),
                       "parameter_count": rng.integers(0, 5, n), "length": nloc + rng.integers(0, 4, n),
                       "language": rng.choice(["JavaScript", "PHP"], n)})
    df["risk"] = df["ccn"].map(risk_level)
    return df


def test_twin_preserves_marginals_and_dependence():
    real = toy()
    syn = GaussianCopulaTwin().fit(real).sample(len(real))
    assert (syn["ccn"] >= 1).all() and (syn["length"] >= syn["nloc"]).all()
    fid = fidelity(real, syn)
    assert max(fid["ks_statistic"].values()) < 0.1
    assert fid["max_abs_spearman_difference"] < 0.1


def test_tails_are_truncated():
    real = toy()
    syn = GaussianCopulaTwin(tail_k=5).fit(real).sample(6000)
    for lang, part in real.groupby("language"):
        sixth_largest = np.sort(part["ccn"].to_numpy())[-6]       # the 5 largest are never reproduced
        assert syn.loc[syn["language"] == lang, "ccn"].max() <= sixth_largest


def test_a_language_with_too_few_functions_is_left_out():
    real = toy()
    tiny = real[real["language"] == "PHP"].head(12).assign(language="Python")
    twin = GaussianCopulaTwin().fit(pd.concat([real, tiny], ignore_index=True))
    syn = twin.sample(5000)
    assert "Python" not in set(syn["language"]) and twin.skipped_ == {"Python/*": 12}
    assert abs(syn["language"].value_counts(normalize=True)["PHP"]
               - real["language"].value_counts(normalize=True)["PHP"]) < 0.03


def test_bad_input_is_rejected():
    real = toy()
    with pytest.raises(ValueError):
        GaussianCopulaTwin().fit(real.drop(columns="language"))
    with pytest.raises(ValueError):
        GaussianCopulaTwin().fit(real.assign(nloc=-1))
    with pytest.raises(ValueError):
        GaussianCopulaTwin().fit(real.head(30))
    holes = real.copy()
    holes.loc[:9, "token_count"] = np.nan
    assert len(GaussianCopulaTwin().fit(holes).sample(100)) == 100


def test_validate_runs_when_a_band_has_one_function(tmp_path):
    real = toy(800)
    real = pd.concat([real[real["ccn"] <= 20], real[real["ccn"] > 20].head(1)])
    report = validate(real, out_dir=tmp_path)
    assert report["n_train"] + report["n_holdout"] == len(real)

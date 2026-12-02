import numpy as np
import pandas as pd

from ccrisk.metrics import risk_level
from ccrisk.synthetic import GaussianCopulaTwin, fidelity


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

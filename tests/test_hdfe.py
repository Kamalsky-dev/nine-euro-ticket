"""The fixed-effects engine against brute-force OLS with explicit dummy variables."""
import numpy as np
import pandas as pd
import pytest

from nine_euro import hdfe


def panel(seed=0, n=400):
    rng = np.random.default_rng(seed)
    df = pd.DataFrame({
        "unit": rng.integers(0, 30, n),
        "time": rng.integers(0, 8, n),
    })
    df["region"] = df.unit % 6              # unit is nested in region
    df["x1"] = rng.normal(size=n) + 0.1 * df.unit
    df["x2"] = rng.normal(size=n) + 0.2 * df.time
    df["y"] = 0.5 * df.x1 - 0.3 * df.x2 + 0.05 * df.unit + 0.1 * df.time + rng.normal(size=n)
    return df


def brute_force(df, regressors, fes, cluster, counted_fes):
    """OLS on explicit dummies; K = rank of [X, dummies of the counted FE], at least df_m + 1."""
    dummies = [pd.get_dummies(df[list(fe)].astype(str).agg("_".join, axis=1)).to_numpy(float) for fe in fes]
    x = df[regressors].to_numpy(float)
    full = np.column_stack([x, *dummies])
    beta, *_ = np.linalg.lstsq(full, df.y.to_numpy(), rcond=None)
    resid = df.y.to_numpy() - full @ beta
    # Frisch-Waugh: the sandwich uses X partialled out on the dummies
    d = np.column_stack(dummies)
    xt = x - d @ np.linalg.lstsq(d, x, rcond=None)[0]
    bread = np.linalg.inv(xt.T @ xt)
    n = len(df)
    counted = [dummies[i] for i, fe in enumerate(fes) if fe in counted_fes]
    k = max(np.linalg.matrix_rank(np.column_stack([x, *counted])), x.shape[1] + 1)
    if cluster:
        cl = pd.factorize(df[cluster])[0]
        g = cl.max() + 1
        scores = np.zeros((g, x.shape[1]))
        np.add.at(scores, cl, xt * resid[:, None])
        meat = scores.T @ scores
        factor = (n - 1) / (n - k) * g / (g - 1)
    else:
        meat = (xt * resid[:, None] ** 2).T @ xt
        factor = n / (n - k)
    return beta[: x.shape[1]], np.sqrt(np.diag(bread @ meat @ bread) * factor)


FES = [("unit",), ("time",)]


@pytest.mark.parametrize("cluster, counted", [
    (None, FES),                       # HC1: every fixed effect counts
    ("time", [("unit",)]),             # time is the cluster: it does not count
    ("region", [("time",)]),           # unit is nested in region: it does not count
    ("unit", [("time",)]),
])
def test_matches_dummy_variable_regression(cluster, counted):
    df = panel()
    df = hdfe.drop_singletons(df, FES)
    f = hdfe.fit(df, "y", ["x1", "x2"], FES, cluster)
    beta, se = brute_force(df, ["x1", "x2"], FES, cluster, counted)
    assert np.allclose([f.coef["x1"], f.coef["x2"]], beta, rtol=0, atol=1e-9)
    assert np.allclose([f.se["x1"], f.se["x2"]], se, rtol=1e-9)


def test_constant_counts_when_all_fixed_effects_are_nested():
    # reghdfe's nested_adj: unit is nested in region and is the only fixed effect, so K = df_m + 1
    df = hdfe.drop_singletons(panel(), [("unit",)])
    f = hdfe.fit(df, "y", ["x1", "x2"], [("unit",)], "region")
    assert f.k == 3


def test_singletons_are_dropped_iteratively():
    df = pd.DataFrame({"a": [1, 1, 2, 2, 3], "b": [1, 2, 1, 1, 2], "y": 0.0})
    # a == 3 is a singleton; without it b == 2 is one, and without that a == 1 is one
    out = hdfe.drop_singletons(df, [("a",), ("b",)])
    assert out.index.tolist() == [2, 3]


def test_collinear_regressor_is_omitted_and_earlier_one_kept():
    df = panel()
    df["x3"] = 2 * df.x1                 # collinear with x1
    df["x4"] = df.time * 1.5             # absorbed by the time fixed effect
    f = hdfe.fit(df, "y", ["x1", "x3", "x2", "x4"], FES, None)
    g = hdfe.fit(df, "y", ["x1", "x2"], FES, None)
    assert f.omitted == ["x3", "x4"]
    assert f.coef == pytest.approx(g.coef, rel=1e-12)

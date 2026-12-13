"""The pre-specified background-station analysis (docs/background_prespec.md)."""
import numpy as np
import pandas as pd
import pytest

from nine_euro import PACKAGE, RESULTS

if not (PACKAGE / "dta" / "air_pollution.dta").exists():
    pytest.skip("authors' data not found", allow_module_level=True)

from nine_euro import background, hdfe  # noqa: E402
from nine_euro.targets import load_targets  # noqa: E402

KEY = ["part", "model", "outcome", "quantity"]


@pytest.fixture(scope="module")
def est():
    return background.run().set_index(KEY)


@pytest.fixture(scope="module")
def targets():
    return load_targets().set_index(["table", "column", "term"])


def rounds_to(value, printed):
    return abs(value - printed) <= 0.5e-4 + 1e-12


def test_g0_is_the_archived_pooled_model(est, targets):
    inter = targets.loc[("heterogeneity_inter", 5, "inter")]
    interaction = targets.loc[("heterogeneity_inter", 5, "interheterobackground")]
    traffic = est.loc[("A", "G0", "log index", "traffic")]
    diff = est.loc[("A", "G0", "log index", "difference")]
    assert traffic.nobs == inter.nobs
    assert rounds_to(traffic.estimate, inter.coef) and rounds_to(traffic.std_error, inter.se)
    assert rounds_to(-diff.estimate, interaction.coef) and rounds_to(diff.std_error, interaction.se)


def test_g4_equals_the_separate_regressions(est, targets):
    # fully interacted: coefficients equal Table 1 column 1 (traffic) and Table 2 column 9 (background)
    assert rounds_to(est.loc[("A", "G4", "log index", "traffic")].estimate, targets.loc[("main_day", 1, "inter")].coef)
    assert rounds_to(est.loc[("A", "G4", "log index", "background")].estimate,
                     targets.loc[("heterogeneity", 9, "inter")].coef)


def test_ddd_f_on_the_index_is_g4(est):
    a = est.xs(("A", "G4", "log index"), level=["part", "model", "outcome"])
    b = est.xs(("B", "DDD-F", "log index"), level=["part", "model", "outcome"])
    assert np.allclose(a.estimate, b.estimate, rtol=0, atol=1e-12)
    assert np.allclose(a.std_error, b.std_error, rtol=1e-12, atol=0)


def test_one_primary_result(est):
    primary = est.loc[est.primary]
    assert primary.index.tolist() == [("B", "DDD-S", "log NO2", "difference")]


@pytest.mark.parametrize("model", ["DDD-S", "DDD-F"])
def test_primary_outcome_agrees_with_pyfixest(model):
    import pyfixest as pf
    spec = next(s for s in background.part_b() if s.model == model and s.outcome == "log NO2")
    df, y, x = background.design(spec)
    ours = hdfe.fit(df, y, x, spec.fes, "kreis")
    d = df.copy()
    names = []
    for fe in spec.fes:
        name = "fe_" + "_".join(fe)
        d[name] = d.groupby(list(fe), sort=True).ngroup()
        names.append(name)
    d = d.dropna(subset=[y, *x, "kreis"])
    d["cl"] = pd.factorize(d.kreis)[0]
    fit = pf.feols(f"{y} ~ {' + '.join(x)} | {' + '.join(names)}", data=d, vcov={"CRV1": "cl"},
                   fixef_rm="singleton", ssc=pf.ssc(k_adj=False, G_adj=False))
    assert fit._N == ours.nobs
    assert abs(fit.coef()["treat_t"] - ours.coef["treat_t"]) <= 1e-8
    assert abs(fit.se()["treat_t"] / ours.se_raw["treat_t"] - 1) <= 1e-6


def test_matches_stored_results(est):
    stored = pd.read_csv(RESULTS / "background_estimates.csv").set_index(KEY)
    assert (est.nobs == stored.nobs).all()
    assert np.allclose(est.estimate, stored.estimate, rtol=0, atol=1e-10)
    assert np.allclose(est.std_error, stored.std_error, rtol=1e-9, atol=0)


def test_data_checks_quoted_in_the_plan():
    c = background.checks().set_index(["check", "station_type"]).value
    assert c[("index equals min(100, max of sub-indices)", "traffic")] == 1.0
    assert c[("index equals min(100, max of sub-indices)", "background")] == 1.0
    assert round(c[("share of May-June days set by o3", "background")], 3) == 0.786
    assert c[("non-missing lnno2day, May-June, no school holidays", "background")] == 41874

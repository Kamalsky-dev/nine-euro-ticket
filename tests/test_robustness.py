"""Robustness analysis (docs/prespecification.md, docs/robustness.md): model pieces, stored results, and an
independent check of selected models with pyfixest."""
import numpy as np
import pandas as pd
import pytest

from nine_euro import PACKAGE, RESULTS, hdfe, robustness as rb


def read(name):
    return pd.read_csv(RESULTS / f"robustness_{name}.csv")


# --- model pieces ------------------------------------------------------------------------------

def test_blocks():
    dates = pd.Series(pd.to_datetime(["2022-05-01", "2022-05-10", "2022-05-11", "2022-05-25", "2022-05-31",
                                      "2022-06-01", "2022-06-07", "2022-06-08", "2022-06-28", "2022-06-30"]))
    assert rb.block(dates).tolist() == [-4, -4, -3, -1, -1, 0, 0, 1, 3, 3]


def test_bins():
    t = rb.bins(pd.Series(np.arange(100.0)), "temperature")
    assert t.shape[1] == 9 and (t.sum() == 10).all() and t.iloc[:10].to_numpy().sum() == 0
    p = rb.bins(pd.Series(np.r_[np.zeros(50), np.arange(1.0, 51)]), "niederschlag")
    assert p.shape[1] == 5 and (p.sum() == 10).all() and p.iloc[:50].to_numpy().sum() == 0


def test_balanced_needs_every_year():
    days = pd.date_range("2018-05-01", periods=20)
    d = pd.concat([pd.DataFrame(dict(statid=s, bl=1, year=y, date=days + pd.DateOffset(years=y - 2018), y=1.0))
                   for s in (1, 2) for y in (2018, 2022)], ignore_index=True)
    d.loc[(d.statid == 2) & (d.year == 2022) & (d.date.dt.day > 14), "y"] = np.nan      # 70%
    assert set(rb.balanced(d, "y", (2018, 2022)).statid) == {1}


# --- stored results ----------------------------------------------------------------------------

def test_curve_is_complete_and_holds_the_headline():
    c = read("curve")
    assert len(c) == 864 and not c.duplicated(["outcome", *rb.CHOICES]).any()
    assert c.estimate.notna().all() and (c.std_error > 0).all()
    a = c[c.authors].set_index("outcome")
    assert a.loc["log index", ["estimate", "std_error", "nobs"]].tolist() == pytest.approx([-0.0877, 0.0207, 21926], abs=1e-4)
    assert a.loc["log NO2", ["estimate", "std_error", "nobs"]].tolist() == pytest.approx([-0.1126, 0.0194, 21562], abs=1e-4)


def test_curve_summary_recomputes():
    s = rb.curve_summary(read("curve"))
    stored = read("curve_summary")
    assert (s[["outcome", "choice", "option", "models"]].to_numpy() == stored[["outcome", "choice", "option", "models"]].to_numpy()).all()
    numbers = ["median", "lowest", "highest", "share_negative", "share_ci_below_zero", "share_ci_above_zero"]
    assert np.allclose(s[numbers], stored[numbers], atol=1e-7)


def test_fuel_prices_decide_the_sign_of_the_index_estimate():
    s = read("curve_summary").query("outcome == 'log index' and choice == 'fuel'").set_index("option")
    assert s.loc["by year", "highest"] < 0 and s.loc["none", "lowest"] > 0


def test_one_change_differs_from_the_authors_in_one_choice():
    curve, stored = read("curve"), read("one_change")
    again = rb.one_change(curve).reset_index(drop=True)
    assert (again[["outcome", "choice", "option", "nobs"]].to_numpy() == stored[["outcome", "choice", "option", "nobs"]].to_numpy()).all()
    assert np.allclose(again[["estimate", "std_error", "shift"]], stored[["estimate", "std_error", "shift"]], atol=1e-7)
    others = sum(len(v) - 1 for v in rb.CHOICES.values())
    assert (stored.groupby("outcome").size() == others).all() and not stored.duplicated(["outcome", "choice", "option"]).any()
    headline = curve[curve.authors].set_index("outcome").estimate
    for r in stored.itertuples():
        same = curve[(curve.outcome == r.outcome) & (curve[list(rb.CHOICES)] == pd.Series({**rb.AUTHORS, r.choice: r.option})).all(axis=1)]
        assert len(same) == 1 and same.estimate.iloc[0] - headline[r.outcome] == pytest.approx(r.shift, abs=1e-7)


def test_fuel_contributions_add_up():
    for _, g in read("fuel").groupby("outcome"):
        t = g.set_index("term")
        slopes = t[t.price_shift_cents.notna()]
        assert np.allclose(slopes.slope_per_cent * slopes.price_shift_cents, slopes.contribution, atol=1e-7)
        change = t.contribution["without fuel prices"] - t.contribution["with fuel prices"]
        assert slopes.contribution.sum() == pytest.approx(change, abs=1e-7)


def test_clustering_keeps_the_estimate():
    c = read("clustering")
    assert (c.groupby("outcome").estimate.agg(np.ptp) < 1e-8).all()
    index = c[c.outcome == "log index"].set_index("clustering")
    assert index.loc["district (authors)", "std_error"] == pytest.approx(0.0207, abs=1e-4)
    assert index.loc["date", "ci_high"] > 0 and index.loc["calendar week", "ci_high"] > 0


# --- independent check ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def frames():
    if not (PACKAGE / "dta" / "air_pollution.dta").exists():
        pytest.skip("authors' data not found")
    return {"archived": rb.frame("archived")}


def pyfixest_fit(d, y, x, fes, vcov):
    import pyfixest as pf
    d = d.copy()
    for i, fe in enumerate(fes):
        d[f"fe{i}"] = d.groupby(list(fe)).ngroup()
    d["c_kreis"], d["c_date"] = pd.factorize(d.kreis)[0], pd.factorize(d.date)[0]
    return pf.feols(f"{y} ~ {'+'.join(x)} | {'+'.join(f'fe{i}' for i in range(len(fes)))}", data=d,
                    vcov={"CRV1": vcov}, fixef_rm="singleton")


@pytest.mark.filterwarnings("ignore")
@pytest.mark.parametrize("change", [
    {"fuel": "none"}, {"fuel": "common", "weather": "flexible"}, {"fixed_effects": "station-year, station-month", "reference": "2019"},
    {"fuel": "none", "holidays": "kept", "stations": "balanced", "fixed_effects": "year, month"},
])
def test_curve_models_match_pyfixest(frames, change):
    choice = {**rb.AUTHORS, **change}
    stored = read("curve")
    for outcome, y in rb.OUTCOMES.items():
        d, x, fes = rb.design(frames, outcome, choice)
        m = pyfixest_fit(d, y, x, fes, "c_kreis")
        row = stored[(stored.outcome == outcome) & (stored[list(choice)] == pd.Series(choice)).all(axis=1)].iloc[0]
        assert m.coef()["treat"] == pytest.approx(row.estimate, abs=1e-6)
        assert m.se()["treat"] == pytest.approx(row.std_error, rel=0.01)       # small-sample factors differ slightly
        assert m._N == row.nobs


@pytest.mark.filterwarnings("ignore")
@pytest.mark.parametrize("name, vcov", [("date", "c_date"), ("district and date", "c_kreis+c_date")])
def test_date_clustering_matches_pyfixest(frames, name, vcov):
    d, x, fes = rb.design(frames, "log index", rb.AUTHORS)
    m = pyfixest_fit(d, "y_index", x, fes, vcov)
    stored = read("clustering").query("outcome == 'log index'").set_index("clustering").loc[name]
    assert m.se()["treat"] == pytest.approx(stored.std_error, rel=0.01)


def test_headline_se_equals_the_estimator(frames):
    d, x, fes = rb.design(frames, "log index", rb.AUTHORS)
    f = hdfe.fit(d, "y_index", x, fes, "kreis")
    assert rb.clustered_se(d, "y_index", x, fes, ["kreis"])["std_error"] == pytest.approx(f.se["treat"], rel=1e-9)


@pytest.mark.filterwarnings("ignore")
@pytest.mark.parametrize("outcome", list(rb.OUTCOMES))
def test_fuel_by_week_matches_pyfixest(frames, outcome):
    """June minus May, averaged over station-days, from separately built week dummies."""
    y = rb.OUTCOMES[outcome]
    d, x, fes = rb.design(frames, outcome, rb.AUTHORS)
    day = d.date.dt.dayofyear - pd.to_datetime(d.year.astype(str) + "-06-01").dt.dayofyear
    d["week_block"] = np.select([day < -21, day < -14, day < -7, day < 0, day < 7, day < 14, day < 21], range(7), 7)
    names = [f"b{k}" for k in range(8) if k != 3]                 # 3 is 25-31 May, the reference
    for k in range(8):
        d[f"b{k}"] = ((d.week_block == k) & (d.year == 2022)).astype(float)
    now = d[d.year == 2022]
    share = now.groupby("month").week_block.value_counts(normalize=True)
    stored = read("fuel_by_week").query("outcome == @outcome").set_index("fuel")
    for fuel in ("by year", "none"):
        controls = [v for v in x if v != "treat" and (fuel == "by year" or not v.startswith("fuel_"))]
        m = pyfixest_fit(d, y, [*names, *controls], [*fes, ("week_block",)], "c_kreis")
        b = m.coef().reindex(names).to_dict() | {"b3": 0.0}
        change = sum(share[6, k] * b[f"b{k}"] for k in range(4, 8)) - sum(share[5, k] * b[f"b{k}"] for k in range(4))
        assert change == pytest.approx(stored.loc[fuel, "june_minus_may"], abs=1e-6)
        if fuel == "by year":
            assert m.coef()["fuel_2022"] == pytest.approx(stored.loc[fuel, "slope_2022"], abs=1e-6)
            assert m.se()["fuel_2022"] == pytest.approx(stored.loc[fuel, "slope_2022_se"], rel=0.01)

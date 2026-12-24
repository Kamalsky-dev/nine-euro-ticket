"""Double machine learning for the weather controls (Part 4 of docs/prespecification.md)."""
import numpy as np
import pandas as pd
import pytest

from nine_euro import RESULTS, causal_ml as ml


def synthetic(effect: float, seed: int = 0) -> dict:
    """40 weeks x 200 observations; outcome and treatment both depend on x1 and on x1 squared."""
    rng = np.random.default_rng(seed)
    week = np.repeat(np.arange(40), 200)
    x = rng.normal(size=(len(week), 10))
    f = x[:, 0] + x[:, 0] ** 2 - 1
    d = 0.5 * f + rng.normal(size=len(week))
    y = effect * d + f + rng.normal(size=len(week))
    terms = np.column_stack([x, x ** 2 - 1])
    return dict(y=y - y.mean(), d=d - d.mean(), six=x[:, :6], lasso=terms, trees=x, week=week, kreis=week % 20)


def test_folds_keep_weeks_together():
    fold = ml.assign(28, 5, np.random.default_rng(1))
    assert len(fold) == 28 and set(np.bincount(fold)) <= {5, 6}


def test_lasso_recovers_the_effect_where_the_linear_model_does_not():
    ml._init({("synthetic", "x"): synthetic(-0.3)})
    lasso = ml.draw(("synthetic", "x", "lasso", 0))
    six = ml.draw(("synthetic", "x", "six", 0))
    assert lasso["estimate"] == pytest.approx(-0.3, abs=0.04)
    assert abs(six["estimate"] + 0.3) > 0.2          # misses the squared term
    assert lasso["r2_outcome"] > six["r2_outcome"]


def test_aggregation_takes_medians():
    t = pd.DataFrame(dict(outcome="a", fuel="b", learner="c", estimate=[1.0, 2.0, 6.0], se_district=1.0, se_week=2.0,
                          r2_outcome=0.1, r2_treatment=0.0, nobs=5))
    r = ml.aggregate(t).iloc[0]
    assert r.estimate == 2 and r.se_district == pytest.approx(np.sqrt(2)) and r.highest_draw == 6


def test_stored_results():
    out, draws = pd.read_csv(RESULTS / "causal_ml.csv"), pd.read_csv(RESULTS / "causal_ml_draws.csv")
    assert (draws.groupby(["outcome", "fuel", "learner"]).size() == ml.DRAWS).all() and len(draws) == 2 * 2 * 3 * ml.DRAWS
    m = out.merge(ml.aggregate(draws), on=["outcome", "fuel", "learner"], suffixes=("", "_again"))
    assert len(m) == 12 and np.allclose(m.estimate, m.estimate_again) and np.allclose(m.se_week, m.se_week_again)
    main = out[(out.outcome == "log index") & (out.fuel == "by year")].set_index("learner")
    assert abs(main.loc["lasso", "estimate"] + 0.0877) < 0.0207

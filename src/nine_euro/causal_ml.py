"""Flexible weather controls with double/debiased machine learning: Part 4 of docs/prespecification.md.

Partially linear model (Chernozhukov et al. 2018) with fixed effects removed first (Clarke and Polselli
2026). Outcome, treatment and weather terms are residualised on the authors' fixed effects and on the
linear controls (public holidays, fuel prices by year). A learner then predicts outcome and treatment
from weather, with folds made of whole calendar weeks, and the estimate is the regression of outcome
residuals on treatment residuals.

Learners:
- lasso on spline terms of each variable today and on the three previous days, plus pairwise products.
  The terms enter linearly, so removing the fixed effects first is exact. Main version.
- gradient-boosted trees on raw and residualised weather. Removing the fixed effects first is an
  approximation here.

Implementation details not spelled out in the plan: cubic splines; for precipitation, which is mostly
zero, the knots are at the quantiles of the positive values; the lasso penalty is chosen from 50 values
with five inner folds, again of whole weeks.

Usage (from the repository root, with src/ on the Python path):
    python -m nine_euro.causal_ml    # writes results/causal_ml.csv and results/causal_ml_draws.csv
"""
from __future__ import annotations

import os
from concurrent.futures import ProcessPoolExecutor
from itertools import combinations

for _v in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import warnings

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import lasso_path
from sklearn.preprocessing import SplineTransformer

from . import RESULTS, hdfe, robustness as rb
from .specs import FE_MAIN, WEATHER

LAGS = (1, 2, 3)
FOLDS, DRAWS, ALPHAS, INNER = 5, 20, 50, 5
QUANTILES = (0.2, 0.4, 0.6, 0.8)
TREES = dict(max_iter=300, learning_rate=0.05, max_leaf_nodes=15, min_samples_leaf=200, early_stopping=False)
FUEL = {"by year": True, "none": False}
WORKERS = 8


# --- data ------------------------------------------------------------------------------------

def columns() -> list[str]:
    return [v if k == 0 else f"{v}_{k}" for k in (0, *LAGS) for v in rb.BASIC]


def dictionary(d: pd.DataFrame) -> np.ndarray:
    """Spline terms of all twelve weather columns and the pairwise products of today's and yesterday's."""
    parts = []
    for c in columns():
        x = d[c].to_numpy(float)
        base = x[x > 0] if c.startswith("niederschlag") else x
        knots = np.r_[x.min(), np.quantile(base, QUANTILES), x.max()][:, None]
        parts.append(SplineTransformer(degree=3, knots=knots, include_bias=False).fit_transform(x[:, None]))
    pairs = [v for v in columns() if not v.endswith(("_2", "_3"))]
    z = (d[pairs] - d[pairs].mean()) / d[pairs].std()
    parts.append(np.column_stack([z[a] * z[b] for a, b in combinations(pairs, 2)]))
    return np.column_stack(parts)


def problem(frame: pd.DataFrame, outcome: str, fuel: bool) -> dict:
    """Residualised outcome, treatment and weather terms, with week and district identifiers."""
    y = rb.OUTCOMES[outcome]
    d = frame[frame.ferien != 1]
    d = d.dropna(subset=[y, "kreis", "bl", "feiertag", "meanfuel", *columns()]).copy()
    d = rb.with_week(hdfe.drop_singletons(d, FE_MAIN))
    linear = ["feiertag"]
    if fuel:
        for year in sorted(d.year.unique()):
            d[f"fuel_{year}"] = d.meanfuel * (d.year == year)
            linear.append(f"fuel_{year}")
    raw, terms = d[columns()].to_numpy(float), dictionary(d)
    groups = [hdfe.group_ids(d, fe) for fe in FE_MAIN]
    a = hdfe.demean(np.column_stack([d[[y, "treat", *linear, *WEATHER]].to_numpy(float), raw, terms]), groups)
    controls = a[:, 2:2 + len(linear)]
    a = a - controls @ np.linalg.lstsq(controls, a, rcond=None)[0]
    first = 2 + len(linear)
    six, raw_within, terms = (a[:, first:first + 6], a[:, first + 6:first + 6 + raw.shape[1]],
                              a[:, first + 6 + raw.shape[1]:])
    return dict(y=a[:, 0], d=a[:, 1], six=six, lasso=terms / terms.std(axis=0),
                trees=np.column_stack([raw, raw_within]),
                week=pd.factorize(d.week, sort=True)[0], kreis=pd.factorize(d.kreis)[0])


# --- learners --------------------------------------------------------------------------------

def assign(n_weeks: int, folds: int, rng) -> np.ndarray:
    """Random fold of each week, with fold sizes as equal as possible."""
    return rng.permutation(np.arange(n_weeks) % folds)


def fit_lasso(x: np.ndarray, y: np.ndarray, week: np.ndarray, rng) -> np.ndarray:
    """Lasso without intercept (all inputs are residuals), penalty chosen on held-out weeks."""
    labels = np.unique(week)
    inner = assign(len(labels), INNER, rng)[np.searchsorted(labels, week)]
    gram = [x[inner == k].T @ x[inner == k] for k in range(INNER)]
    cross = [x[inner == k].T @ y[inner == k] for k in range(INNER)]
    total_g, total_c = sum(gram), sum(cross)
    alphas = np.abs(total_c).max() / len(y) * np.geomspace(1, 1e-3, ALPHAS)

    def path(g, c, keep):
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            return lasso_path(x[keep], y[keep], alphas=alphas, precompute=g, Xy=c, max_iter=5000, tol=1e-4)[1]

    error = np.zeros(ALPHAS)
    for k in range(INNER):
        b = path(total_g - gram[k], total_c - cross[k], inner != k)
        error += np.einsum("ij,ik,kj->j", b, gram[k], b) - 2 * cross[k] @ b
    return path(total_g, total_c, np.ones(len(y), bool))[:, error.argmin()]


def predict(learner: str, p: dict, target: str, fold: np.ndarray, seed: int) -> np.ndarray:
    """Out-of-fold predictions of the residualised outcome or treatment."""
    x, y, out = p[learner], p[target], np.empty(len(p["y"]))
    rng = np.random.default_rng(seed)
    for k in range(FOLDS):
        train, test = fold != k, fold == k
        if learner == "six":
            b = np.linalg.lstsq(x[train], y[train], rcond=None)[0]
            out[test] = x[test] @ b
        elif learner == "lasso":
            out[test] = x[test] @ fit_lasso(x[train], y[train], p["week"][train], rng)
        else:
            out[test] = HistGradientBoostingRegressor(**TREES, random_state=seed).fit(x[train], y[train]).predict(x[test])
    return out


def cluster_se(psi: np.ndarray, scale: float, ids: np.ndarray) -> float:
    g = ids.max() + 1
    return float(np.sqrt(g / (g - 1) * (np.bincount(ids, weights=psi) ** 2).sum()) / scale)


_PROBLEMS: dict[tuple, dict] = {}


def _init(problems) -> None:
    _PROBLEMS.update(problems)


def draw(task: tuple[str, str, str, int]) -> dict:
    outcome, fuel, learner, i = task
    p = _PROBLEMS[(outcome, fuel)]
    fold = assign(p["week"].max() + 1, FOLDS, np.random.default_rng(1000 + i))[p["week"]]
    y_hat, d_hat = (predict(learner, p, t, fold, i) for t in ("y", "d"))
    u, v = p["y"] - y_hat, p["d"] - d_hat
    scale = v @ v
    b = v @ u / scale
    psi = v * (u - b * v)
    return dict(outcome=outcome, fuel=fuel, learner=learner, draw=i, estimate=b,
                se_district=cluster_se(psi, scale, p["kreis"]), se_week=cluster_se(psi, scale, p["week"]),
                r2_outcome=1 - u @ u / (p["y"] @ p["y"]), r2_treatment=1 - v @ v / (p["d"] @ p["d"]), nobs=len(u))


def linear(outcome: str, fuel: str) -> dict:
    """The authors' model (six weather terms, no cross-fitting) on the same station-days."""
    p = _PROBLEMS[(outcome, fuel)]
    x = np.column_stack([p["d"], p["six"]])
    b = np.linalg.lstsq(x, p["y"], rcond=None)[0]
    v = p["d"] - p["six"] @ np.linalg.lstsq(p["six"], p["d"], rcond=None)[0]
    psi = v * (p["y"] - x @ b)
    return dict(outcome=outcome, fuel=fuel, learner="authors' six terms, no cross-fitting", estimate=b[0],
                se_district=cluster_se(psi, v @ v, p["kreis"]), se_week=cluster_se(psi, v @ v, p["week"]), nobs=len(v))


def aggregate(t: pd.DataFrame) -> pd.DataFrame:
    """Median estimate; median of se^2 plus squared distance to the median estimate, square-rooted."""
    rows = []
    for keys, g in t.groupby(["outcome", "fuel", "learner"], sort=False):
        b = g.estimate.median()
        adjusted = {c: float(np.sqrt(np.median(g[c] ** 2 + (g.estimate - b) ** 2))) for c in ("se_district", "se_week")}
        rows.append(dict(zip(["outcome", "fuel", "learner"], keys)) | dict(
            estimate=b, **adjusted, lowest_draw=g.estimate.min(), highest_draw=g.estimate.max(),
            r2_outcome=g.r2_outcome.median(), r2_treatment=g.r2_treatment.median(), nobs=g.nobs.iloc[0]))
    return pd.DataFrame(rows)


def problems() -> dict[tuple, dict]:
    frame = rb.frame("archived", lags=()).drop(columns=WEATHER)
    weather = rb.rebuilt_weather()
    frame = rb.add_lags(frame.merge(weather, on=["statid", "date"], how="left"), weather, LAGS)
    return {(o, f): problem(frame, o, keep) for o in rb.OUTCOMES for f, keep in FUEL.items()}


def main() -> None:
    p = problems()
    _init(p)
    tasks = [(o, f, learner, i) for learner in ("trees", "lasso", "six") for (o, f) in p for i in range(DRAWS)]
    with ProcessPoolExecutor(WORKERS, initializer=_init, initargs=(p,)) as pool:
        draws = pd.DataFrame(pool.map(draw, tasks))
    draws["learner"] = draws.learner.replace({"six": "authors' six terms, cross-fitted"})
    draws.to_csv(RESULTS / "causal_ml_draws.csv", index=False, float_format="%.8g")
    out = pd.concat([pd.DataFrame([linear(o, f) for o, f in p]), aggregate(draws)], ignore_index=True)
    out = out.sort_values(["outcome", "fuel"], kind="stable")
    out.to_csv(RESULTS / "causal_ml.csv", index=False, float_format="%.8g")
    pd.set_option("display.width", 220)
    print(out.to_string(index=False, float_format=lambda v: f"{v:.4f}"))


if __name__ == "__main__":
    main()

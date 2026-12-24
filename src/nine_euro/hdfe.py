"""OLS with high-dimensional fixed effects, following Stata's reghdfe conventions.

Generalised from the pilot's engine (pilot/replicate.py):
- observations with a missing outcome, regressor, fixed effect or cluster are dropped;
- singleton groups are dropped iteratively, one fixed effect after another;
- fixed effects are partialled out by alternating projections;
- regressors that are constant or collinear after partialling out are omitted, keeping the
  earlier one in the regressor list (as Stata's _rmcoll does); this leaves the coefficients of
  the remaining regressors unchanged;
- clustered SEs are CR1 with the factor (N-1)/(N-K) * G/(G-1), where fixed effects nested within
  the cluster variable do not count towards K, but the constant does (reghdfe's nested_adj);
  robust SEs are HC1 with N/(N-K).
K is the exact rank of the absorbed fixed effects. reghdfe's default "pairwise" count can differ
from the exact rank with three or more non-nested fixed effects; in all 57 archived models the two agree.
Source checked: reghdfe.mata (v6) and reghdfe5.mata on github.com/sergiocorreia/reghdfe.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

TOL = 1e-11          # convergence of alternating projections (max absolute mean change)
COLLINEAR = 1e-9     # relative norm below which a partialled-out regressor counts as collinear


@dataclass
class Fit:
    coef: dict[str, float]
    se: dict[str, float]
    se_raw: dict[str, float]       # sandwich SE before the small-sample factor
    vcov: pd.DataFrame             # covariance of the kept coefficients, with the small-sample factor
    nobs: int
    n_clusters: int | None
    k: int
    omitted: list[str] = field(default_factory=list)
    sample: pd.DataFrame | None = None


def group_ids(df: pd.DataFrame, cols: tuple[str, ...]) -> np.ndarray:
    return df.groupby(list(cols), sort=True).ngroup().to_numpy()


def drop_singletons(df: pd.DataFrame, fes: list[tuple[str, ...]]) -> pd.DataFrame:
    while True:
        before = len(df)
        for fe in fes:
            size = df.groupby(list(fe))[fe[0]].transform("size")
            df = df.loc[size > 1]
        if len(df) == before:
            return df


def demean(a: np.ndarray, groups: list[np.ndarray]) -> np.ndarray:
    a = a.copy()
    counts = [np.bincount(g)[:, None] for g in groups]
    for _ in range(100_000):
        change = 0.0
        for ids, n in zip(groups, counts):
            means = np.column_stack([np.bincount(ids, weights=col) for col in a.T]) / n
            a -= means[ids]
            change = max(change, float(np.abs(means).max()))
        if change < TOL:
            return a
    raise RuntimeError("Fixed effects did not converge")


def keep_independent(x_raw: np.ndarray, x: np.ndarray, names: list[str]) -> list[int]:
    """Indices of regressors kept after Stata-style collinearity removal (earlier wins)."""
    kept: list[int] = []
    basis = np.zeros((x.shape[0], 0))
    for j in range(x.shape[1]):
        scale = np.linalg.norm(x_raw[:, j] - x_raw[:, j].mean())
        if scale == 0:
            continue
        r = x[:, j] - basis @ (basis.T @ x[:, j]) if basis.shape[1] else x[:, j]
        if np.linalg.norm(r) > COLLINEAR * scale:
            kept.append(j)
            basis = np.column_stack([basis, r / np.linalg.norm(r)])
    return kept


def absorbed_dof(groups: list[np.ndarray]) -> int:
    """Rank of the union of the fixed-effect dummy matrices (includes the intercept)."""
    if not groups:
        return 0
    offsets = np.cumsum([0] + [g.max() + 1 for g in groups])
    total = offsets[-1]
    gram = np.zeros((total, total))
    for a, ga in enumerate(groups):
        for b, gb in enumerate(groups):
            if b < a:
                continue
            na, nb = ga.max() + 1, gb.max() + 1
            block = np.bincount(ga * nb + gb, minlength=na * nb).reshape(na, nb).astype(float)
            gram[offsets[a]:offsets[a + 1], offsets[b]:offsets[b + 1]] = block
            gram[offsets[b]:offsets[b + 1], offsets[a]:offsets[a + 1]] = block.T
    return int(np.linalg.matrix_rank(gram, hermitian=True))      # symmetric: eigenvalues instead of an SVD


def nested(fe_ids: np.ndarray, cluster_ids: np.ndarray) -> bool:
    pairs = pd.DataFrame({"fe": fe_ids, "cl": cluster_ids}).drop_duplicates()
    return pairs.fe.is_unique


def fit(df: pd.DataFrame, outcome: str, regressors: list[str], fes: list[tuple[str, ...]],
        cluster: str | None, keep_sample: bool = False) -> Fit:
    """Estimate outcome ~ regressors | fes, clustered by `cluster` or robust when None."""
    needed = [outcome, *regressors, *{c for fe in fes for c in fe}]
    if cluster:
        needed.append(cluster)
    df = df.dropna(subset=list(dict.fromkeys(needed)))
    df = drop_singletons(df, fes)
    groups = [group_ids(df, fe) for fe in fes]

    raw = df[[outcome, *regressors]].to_numpy(dtype=float)
    a = demean(raw, groups)
    y, x, x_raw = a[:, 0], a[:, 1:], raw[:, 1:]
    kept = keep_independent(x_raw, x, regressors)
    names = [regressors[j] for j in kept]
    omitted = [r for j, r in enumerate(regressors) if j not in kept]
    x = x[:, kept]

    xtx_inv = np.linalg.inv(x.T @ x)
    beta = xtx_inv @ (x.T @ y)
    resid = y - x @ beta
    n = len(y)

    if cluster:
        cl = pd.factorize(df[cluster])[0]
        g = int(cl.max() + 1)
        counted = [ids for ids in groups if not nested(ids, cl)]
        # reghdfe's nested_adj: when some fixed effect is nested within the clusters, the
        # constant still counts once, even if no non-nested fixed effect is left to absorb it.
        any_nested = len(counted) < len(groups)
        k = len(names) + max(absorbed_dof(counted), int(any_nested))
        scores = np.zeros((g, len(names)))
        np.add.at(scores, cl, x * resid[:, None])
        meat = scores.T @ scores
        factor = (n - 1) / (n - k) * g / (g - 1)
    else:
        g = None
        k = len(names) + absorbed_dof(groups)
        meat = (x * resid[:, None] ** 2).T @ x
        factor = n / (n - k)                                   # reghdfe: q = N / (N - df_m - df_a)
    sandwich = xtx_inv @ meat @ xtx_inv
    se_raw = np.sqrt(np.diag(sandwich))
    se = se_raw * np.sqrt(factor)
    return Fit(
        coef=dict(zip(names, beta)), se=dict(zip(names, se)), se_raw=dict(zip(names, se_raw)),
        vcov=pd.DataFrame(sandwich * factor, index=names, columns=names),
        nobs=n, n_clusters=g, k=k, omitted=omitted, sample=df if keep_sample else None,
    )

"""Estimate all 57 archived regressions and compare them with the authors' tables.

Usage (from the repository root, with src/ on the Python path):
    python -m nine_euro.replicate                   # Python engine (nine_euro.hdfe)
    python -m nine_euro.replicate --engine pyfixest

Writes results/<engine>_estimates.csv and prints how many reported values match the archive.

What each implementation checks:
- python (nine_euro.hdfe): everything, including reghdfe's small-sample factor; compared with the
  archive to 4 decimals and with the independent R/fixest implementation (R/) at full precision.
- pyfixest: the estimator core on the same samples, i.e. coefficients, N and the sandwich variance
  before any small-sample factor (`std_error_raw`). pyfixest counts fixed-effect degrees of
  freedom differently from reghdfe (one redundant level per extra fixed effect); with its own count
  the adjusted SEs are up to 0.16% larger. That convention is not what is being tested.
"""
from __future__ import annotations

import argparse
import os
import time

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

import pandas as pd

from . import RESULTS, hdfe, specs
from .targets import load_targets


def run_python(m: specs.Model) -> list[dict]:
    f = hdfe.fit(m.data, m.outcome, m.regressors, m.fes, m.cluster)
    return [dict(table=m.table, column=m.column, term=t, estimate=f.coef[t], std_error=f.se[t],
                 std_error_raw=f.se_raw[t], nobs=f.nobs, n_clusters=f.n_clusters, k=f.k,
                 vcov=m.cluster or "robust", omitted=" ".join(f.omitted)) for t in m.terms]


def run_pyfixest(m: specs.Model) -> list[dict]:
    import pyfixest as pf

    d = m.data.copy()
    fe_names = []
    for fe in m.fes:
        name = "fe_" + "_".join(fe)
        d[name] = d.groupby(list(fe), sort=True).ngroup().where(d[list(fe)].notna().all(axis=1))
        fe_names.append(name)
    needed = [m.outcome, *m.regressors, *fe_names] + ([m.cluster] if m.cluster else [])
    d = d.dropna(subset=needed)
    if m.cluster:
        d["cluster_id"] = pd.factorize(d[m.cluster])[0]
        vcov = {"CRV1": "cluster_id"}
    else:
        vcov = "hetero"
    fml = f"{m.outcome} ~ {' + '.join(m.regressors)} | {' + '.join(fe_names)}"
    fit = pf.feols(fml, data=d, vcov=vcov, fixef_rm="singleton", ssc=pf.ssc(k_adj=False, G_adj=False))
    coef, se = fit.coef(), fit.se()
    return [dict(table=m.table, column=m.column, term=t, estimate=coef[t], std_error=float("nan"),
                 std_error_raw=se[t], nobs=fit._N, n_clusters=d.cluster_id.nunique() if m.cluster else None,
                 k=float("nan"), vcov=m.cluster or "robust", omitted="") for t in m.terms]


ENGINES = {"python": run_python, "pyfixest": run_pyfixest}


def compare(est: pd.DataFrame, targets: pd.DataFrame) -> pd.DataFrame:
    c = targets.merge(est, on=["table", "column", "term"], how="left", suffixes=("_archive", ""))
    c["match_nobs"] = c.nobs == c.nobs_archive
    # The archive prints 4 decimals: a match means the estimate rounds to the printed value.
    c["match_coef"] = (c.estimate - c.coef).abs() <= 0.5e-4 + 1e-12
    c["match_se"] = (c.std_error - c.se).abs() <= 0.5e-4 + 1e-12
    return c


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--engine", choices=list(ENGINES), default="python")
    engine = p.parse_args().engine
    start = time.time()
    rows = []
    for m in specs.all_models():
        rows += ENGINES[engine](m)
    est = pd.DataFrame(rows)
    RESULTS.mkdir(exist_ok=True)
    est.to_csv(RESULTS / f"{engine}_estimates.csv", index=False, float_format="%.12g")
    c = compare(est, load_targets())
    checks = ["match_nobs", "match_coef"] + (["match_se"] if engine == "python" else [])
    c["match"] = c[checks].all(axis=1)
    show = ["table", "column", "term", "nobs_archive", "nobs", "coef", "estimate", "se", "std_error", "match"]
    print(c[show].to_string(index=False, float_format=lambda v: f"{v:.6f}"))
    models = c.groupby(["table", "column"]).match.all()
    print(f"\n{engine}: {models.sum()} of {len(models)} models and {c.match.sum()} of {len(c)} coefficients "
          f"match the archive on {', '.join(x[6:] for x in checks)} ({time.time() - start:.0f} s)")


if __name__ == "__main__":
    main()

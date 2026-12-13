"""All 57 archived regressions of Gohl & Schrauth (2024), in three implementations.

Criteria (docs/replication.md):
- archive, set before any model was run: N is equal, and the coefficient and SE round to the
  printed 4 decimals (|diff| <= 0.5e-4);
- across implementations, set after the first full run, far above the differences observed then:
  N and cluster counts are equal, coefficients agree to 1e-8 and SEs to a relative 1e-6. pyfixest is compared on the sandwich SE before small-sample factors (see
  nine_euro.replicate for why).
The R/fixest estimates are read from results/fixest_estimates.csv, written by R/replicate_fixest.R.
"""
import numpy as np
import pandas as pd
import pytest

from nine_euro import PACKAGE, RESULTS, specs
from nine_euro.replicate import run_pyfixest, run_python
from nine_euro.targets import load_targets

if not (PACKAGE / "dta" / "air_pollution.dta").exists():
    pytest.skip("authors' data not found: download the Mendeley package (doi:10.17632/hvk9hknxcm.1) "
                "into third_party/gohl_schrauth_2024/dta/", allow_module_level=True)

KEY = ["table", "column", "term"]
TARGETS = load_targets()
ROWS = [tuple(r) for r in TARGETS[KEY].itertuples(index=False)]
IDS = [f"{t}-{c}-{term}" for t, c, term in ROWS]


def estimate(engine) -> pd.DataFrame:
    rows = [row for m in specs.all_models() for row in engine(m)]
    return pd.DataFrame(rows).set_index(KEY)


@pytest.fixture(scope="module")
def python():
    return estimate(run_python)


@pytest.fixture(scope="module")
def pyfixest():
    return estimate(run_pyfixest)


@pytest.fixture(scope="module")
def fixest():
    return pd.read_csv(RESULTS / "fixest_estimates.csv").set_index(KEY)


def test_archive_has_57_models_and_62_coefficients():
    assert TARGETS.groupby(["table", "column"]).ngroups == 57
    assert len(TARGETS) == 62


@pytest.mark.parametrize("engine", ["python", "fixest"])
@pytest.mark.parametrize("key", ROWS, ids=IDS)
def test_matches_archive(key, engine, request):
    est = request.getfixturevalue(engine).loc[key]
    target = TARGETS.set_index(KEY).loc[key]
    assert est.nobs == target.nobs
    assert abs(est.estimate - target.coef) <= 0.5e-4 + 1e-12
    assert abs(est.std_error - target.se) <= 0.5e-4 + 1e-12


def test_python_and_fixest_agree(python, fixest):
    a = python.join(fixest, rsuffix="_r", how="outer")
    assert (a.nobs == a.nobs_r).all()
    assert (a.n_clusters.fillna(-1) == a.n_clusters_r.fillna(-1)).all()
    assert np.allclose(a.estimate, a.estimate_r, rtol=0, atol=1e-8)
    assert np.allclose(a.std_error, a.std_error_r, rtol=1e-6, atol=0)


def test_python_and_pyfixest_agree(python, pyfixest):
    a = python.join(pyfixest, rsuffix="_pf", how="outer")
    assert (a.nobs == a.nobs_pf).all()
    assert np.allclose(a.estimate, a.estimate_pf, rtol=0, atol=1e-8)
    assert np.allclose(a.std_error_raw, a.std_error_raw_pf, rtol=1e-6, atol=0)

"""The bridge from the working-paper to the journal specification (docs/wp_vs_jue.md)."""
import numpy as np
import pandas as pd
import pytest

from nine_euro import PACKAGE, RESULTS
from nine_euro.targets import load_targets

if not (PACKAGE / "dta" / "air_pollution.dta").exists():
    pytest.skip("authors' data not found", allow_module_level=True)

from nine_euro import wp_bridge  # noqa: E402


@pytest.fixture(scope="module")
def bridge():
    return wp_bridge.run().set_index("step")


def test_last_step_is_the_journal_main_estimate(bridge):
    target = load_targets().set_index(["table", "column", "term"]).loc[("main_day", 1, "inter")]
    d = bridge.loc["D"]
    assert d.nobs == target.nobs
    assert abs(d.estimate - target.coef) <= 0.5e-4
    assert abs(d.std_error - target.se) <= 0.5e-4


def test_matches_stored_results(bridge):
    stored = pd.read_csv(RESULTS / "wp_bridge.csv").set_index("step")
    assert (bridge.nobs == stored.nobs).all()
    assert np.allclose(bridge.estimate, stored.estimate, rtol=0, atol=1e-10)
    assert np.allclose(bridge.std_error, stored.std_error, rtol=1e-9, atol=0)

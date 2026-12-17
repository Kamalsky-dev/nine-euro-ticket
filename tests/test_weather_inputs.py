"""Weather inputs that need no download: what the archived weather values show about how they were built.

These are the facts quoted in docs/weather_plan.md, section "What the archive shows".
"""
import numpy as np
import pandas as pd
import pytest

from nine_euro import PACKAGE

if not (PACKAGE / "dta" / "air_pollution.dta").exists():
    pytest.skip("authors' data not found", allow_module_level=True)

SQUARES = {"temperature": "tempsq", "windspeed": "windsq", "niederschlag": "rainsq"}
WEATHER = list(SQUARES)
SHARED = 0.95      # a station pair "shares" a series if values are equal on at least 95% of common days
MIN_OVERLAP = 100  # ... and they have at least 100 common days


@pytest.fixture(scope="module")
def air():
    cols = ["statid", "date", "year", "station_altitude", *SQUARES, *SQUARES.values()]
    return pd.read_stata(PACKAGE / "dta" / "air_pollution.dta", columns=cols, convert_categoricals=False)


def on_grid(x: pd.Series) -> np.ndarray:
    """True where a value is a multiple of 0.1 (DWD's reporting unit), up to float32 storage."""
    x = x.astype(np.float64).to_numpy()
    return np.isclose(x * 10, np.round(x * 10), atol=1e-3)


def shared_pairs(air: pd.DataFrame, var: str) -> np.ndarray:
    """Boolean station x station matrix: pairs whose series of `var` are equal on >= 95% of common days."""
    wide = air.pivot(index="date", columns="statid", values=var).astype(np.float64).to_numpy()
    seen = ~np.isnan(wide)
    overlap = seen.T.astype(np.int32) @ seen.astype(np.int32)
    equal = np.zeros_like(overlap)
    for i in range(wide.shape[1]):
        equal[i] = (np.isclose(wide, wide[:, [i]], atol=1e-4) & seen & seen[:, [i]]).sum(axis=0)
    pairs = (overlap >= MIN_OVERLAP) & (equal >= SHARED * overlap)
    np.fill_diagonal(pairs, False)
    return pairs


@pytest.fixture(scope="module")
def pairs(air):
    return {v: shared_pairs(air, v) for v in WEATHER}


@pytest.mark.parametrize("var, sq", SQUARES.items())
def test_squares_are_squares(air, var, sq):
    assert (air[var].isna() == air[sq].isna()).all()
    x = air[[var, sq]].dropna().astype(np.float64)
    assert np.allclose(x[var] ** 2, x[sq], rtol=1e-6, atol=1e-6)


@pytest.mark.parametrize("var, missing, off_grid, off_grid_stations", [
    ("temperature", 3263, 552, 26),
    ("niederschlag", 1689, 1126, 87),
    ("windspeed", 4454, 2125, 185),
])
def test_values_sit_on_the_dwd_grid(air, var, missing, off_grid, off_grid_stations):
    assert air[var].isna().sum() == missing
    x = air.dropna(subset=[var])
    off = ~on_grid(x[var])
    assert off.sum() == off_grid
    assert x.loc[off, "statid"].nunique() == off_grid_stations
    assert off.mean() < 0.007  # at least 99.3% of measured values are multiples of 0.1


def test_negative_precipitation_only_off_grid(air):
    x = air.dropna(subset=["niederschlag"])
    neg = x.niederschlag < 0
    assert neg.sum() == 3
    assert x.niederschlag.min() > -0.002
    assert not on_grid(x.loc[neg, "niederschlag"]).any()


@pytest.mark.parametrize("var, stations", [("temperature", 5), ("niederschlag", 2), ("windspeed", 4)])
def test_stations_without_the_variable_in_any_year(air, var, stations):
    assert air.groupby("statid")[var].apply(lambda s: s.isna().all()).sum() == stations


def test_altitude_missing_only_for_unmatched_station(air):
    assert air.loc[air.station_altitude.isna(), "statid"].unique().tolist() == [300]


@pytest.mark.parametrize("var, n_pairs, n_stations", [
    ("temperature", 369, 266),
    ("niederschlag", 259, 211),
    ("windspeed", 697, 325),
])
def test_stations_sharing_a_series(pairs, var, n_pairs, n_stations):
    assert pairs[var].sum() // 2 == n_pairs
    assert pairs[var].any(axis=1).sum() == n_stations


def test_shared_series_differ_by_variable(pairs):
    t = pairs["temperature"]
    assert (t & pairs["windspeed"]).sum() // 2 == 334
    assert (t & pairs["niederschlag"]).sum() // 2 == 241

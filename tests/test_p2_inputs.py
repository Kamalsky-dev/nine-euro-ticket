"""P2 inputs that need no new download: the station crosswalk and the index construction."""
import numpy as np
import pandas as pd
import pytest

from nine_euro import PACKAGE, RESULTS, caqi

if not (PACKAGE / "dta" / "air_pollution.dta").exists():
    pytest.skip("authors' data not found", allow_module_level=True)

from nine_euro import crosswalk  # noqa: E402

POLLUTANTS = list(caqi.GRID)


@pytest.fixture(scope="module")
def air():
    cols = ["statid", "month", "typeofstation", "aqi", "aqiback"] + [
        f"{a}{p}" for p in POLLUTANTS for a in ("max", "nmax")]
    return pd.read_stata(PACKAGE / "dta" / "air_pollution.dta", columns=cols, convert_categoricals=False)


@pytest.fixture(scope="module")
def xwalk():
    return crosswalk.build()


def test_crosswalk_counts(xwalk):
    assert len(xwalk) == 423
    assert xwalk.match.value_counts().to_dict() == {"name": 417, "candidates": 5, "none": 1}
    assert xwalk.loc[xwalk.match == "none", "statid"].tolist() == [300]
    assert xwalk.loc[xwalk.match == "name", "uba_code"].is_unique
    assert xwalk.loc[xwalk.type_agrees == False, "statid"].tolist() == [316]  # noqa: E712


def test_crosswalk_matches_stored(xwalk):
    stored = pd.read_csv(RESULTS / "station_crosswalk.csv", keep_default_na=False, dtype=str)
    assert stored.uba_code.tolist() == xwalk.uba_code.astype(str).tolist()
    assert stored.candidates.tolist() == xwalk.candidates.astype(str).tolist()


@pytest.mark.parametrize("pollutant", POLLUTANTS)
def test_sub_index_is_caqi_grid_of_daily_max(air, pollutant):
    x = air[[f"max{pollutant}", f"nmax{pollutant}"]].dropna()
    err = np.abs(caqi.sub_index(pollutant, x[f"max{pollutant}"]) - x[f"nmax{pollutant}"].astype(np.float64))
    assert err.max() < 1e-5
    assert not (air[f"nmax{pollutant}"].notna() & air[f"max{pollutant}"].isna()).any()


def test_pm10_sub_index_missing_between_180_and_400(air):
    gap = air.maxpm10.notna() & air.nmaxpm10.isna()
    assert gap.sum() == 553
    assert air.loc[gap, "maxpm10"].between(180, 400).all()
    above = air.maxpm10.ge(180) & air.nmaxpm10.notna()
    assert air.loc[above, "maxpm10"].min() > 400
    for p in ("no2", "pm25", "o3"):
        assert not (air[f"max{p}"].notna() & air[f"nmax{p}"].isna()).any()


@pytest.mark.parametrize("col, pollutants, station_type",
                         [("aqi", caqi.TRAFFIC, 3), ("aqiback", caqi.BACKGROUND, 1)])
def test_station_index_from_sub_indices(air, col, pollutants, station_type):
    x = air[air.typeofstation == station_type]
    pred = caqi.station_index({p: x[f"nmax{p}"] for p in pollutants}, pollutants)
    obs = x[col].astype(np.float64).to_numpy()
    assert not (~np.isnan(pred) & np.isnan(obs)).any()
    # The authors' index is 0 where PM10 is the only pollutant and its sub-index is missing (1 traffic
    # and 5 background station-days); log(0) is missing, so these days leave every log regression.
    zero = np.isnan(pred) & ~np.isnan(obs)
    assert zero.sum() == {3: 1, 1: 5}[station_type]
    assert (obs[zero] == 0).all() and x.loc[zero, "maxpm10"].between(180, 400).all()
    both = ~np.isnan(pred)
    assert np.abs(pred[both] - obs[both]).max() < 1e-5

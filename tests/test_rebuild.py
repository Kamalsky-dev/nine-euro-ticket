"""Daily values rebuilt from UBA hourly data (docs/panel_rebuild_plan.md).

The first test uses the pilot's committed hourly files for two Berlin stations, so it runs without
the full download.
"""
import numpy as np
import pandas as pd
import pytest

from nine_euro import PACKAGE, ROOT

if not (PACKAGE / "dta" / "air_pollution.dta").exists():
    pytest.skip("authors' data not found", allow_module_level=True)

from nine_euro import rebuild  # noqa: E402

PILOT = {"DEBE034": 31, "DEBE065": 38}


@pytest.fixture(scope="module")
def archive():
    return rebuild.archive()


@pytest.mark.parametrize("code", PILOT)
@pytest.mark.parametrize("year", [2019, 2022])
@pytest.mark.parametrize("component, pollutant", [(5, "no2"), (1, "pm10")])
def test_pilot_stations_match_within_rounding(archive, code, year, component, pollutant):
    h = rebuild.read_response(ROOT / "pilot" / "raw" / f"{code}_{component}_{year}.json").dropna(subset=["v"])
    h.insert(0, "uba_code", code)
    cv = rebuild.clock_view(h, "cet")
    d = cv.groupby("date").v.agg(["mean", "max"]).reset_index()
    a = archive[(archive.statid == PILOT[code]) & (archive.year == year)].merge(d, on="date")
    a = a[a[pollutant].notna()]
    assert len(a) >= 270
    assert (a["mean"] - a[pollutant]).abs().max() <= rebuild.TOLERANCE
    assert (a["max"] - a[f"max{pollutant}"]).abs().max() <= rebuild.TOLERANCE


def test_local_clock_shifts_summer_hours_only():
    t = pd.to_datetime(pd.Series(["2022-01-15 05:00", "2022-06-15 05:00", "2022-06-15 23:00"]))
    cv = rebuild.clock_view(pd.DataFrame({"uba_code": "X", "t": t, "v": 1.0}), "local")
    assert cv.hour.tolist() == [5, 6, 0]
    assert cv.date.dt.day.tolist() == [15, 15, 16]

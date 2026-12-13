"""Common Air Quality Index (CAQI) sub-indices, as used in the authors' data.

Each sub-index is the CAQI hourly grid applied to the station's daily maximum hourly concentration
(`max<pollutant>` in air_pollution.dta), interpolated linearly between breakpoints and capped at
100. Because the grid is increasing, this equals the daily maximum of the hourly sub-indices, which
is how the working paper describes the index (CEPA DP 50, footnote 11). The station index is then
min(100, max of the sub-indices): NO2, PM10 and PM2.5 at traffic stations (`aqi`), plus O3 at
background stations (`aqiback`).

Two features of the distributed data differ from this rule (tests/test_p2_inputs.py):
- the PM10 sub-index is missing when the daily maximum lies between 180 and 400 ug/m3 (553
  station-days); above 400 it is 100, as the rule gives;
- where PM10 is then the only pollutant, the index is 0 rather than missing (6 station-days).

The breakpoints are the hourly CAQI grid of the CITEAIR project (concentrations in ug/m3 at index
0, 25, 50, 75 and 100).
"""
from __future__ import annotations

import numpy as np

LEVELS = [0, 25, 50, 75, 100]
GRID = {
    "no2": [0, 50, 100, 200, 400],
    "pm10": [0, 25, 50, 90, 180],
    "pm25": [0, 15, 30, 55, 110],
    "o3": [0, 60, 120, 180, 240],
}
TRAFFIC = ("no2", "pm10", "pm25")
BACKGROUND = ("no2", "pm10", "pm25", "o3")


def sub_index(pollutant: str, conc) -> np.ndarray:
    """Sub-index for concentrations in ug/m3; missing stays missing."""
    c = np.asarray(conc, dtype=np.float64)
    return np.where(np.isnan(c), np.nan, np.interp(c, GRID[pollutant], LEVELS, right=100.0))


def station_index(subs: dict[str, np.ndarray], pollutants) -> np.ndarray:
    """min(100, max over the available sub-indices); missing if all are missing."""
    stack = np.vstack([np.asarray(subs[p], dtype=np.float64) for p in pollutants])
    with np.errstate(all="ignore"):
        out = np.fmin(np.nanmax(np.where(np.isnan(stack), -np.inf, stack), axis=0), 100.0)
    return np.where(np.isinf(out), np.nan, out)

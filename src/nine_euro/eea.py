"""Daily station values from the EEA's hourly data (docs/normal_years_plan.md).

Rules, as fixed in the plan:
- only hourly values that the EEA marks as valid (validity flag of 1 or higher). Some AirBase files also
  hold daily or longer averages; these are left out;
- AirBase up to 2012, the verified data from 2013;
- if a station has several series for a pollutant, the one with the most valid hours in May and June of
  that year (ties: alphabetical order);
- daily values as in the panel rebuild: means over the hours starting 5:00 to 19:00, maxima over 24 hours,
  no minimum number of hours, and the index from the maxima as in the archive;
- the clock offset of each dataset is chosen by the checks in `offsets`.

May and June are read for 2005-2019 and 2022 (with one spare day at each end, for the offsets). For the
archive's years, 2018, 2019 and 2022, January to September are read, for the comparison with the archive.
"""
from __future__ import annotations

import hashlib
import re
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache

import numpy as np
import pandas as pd

from . import caqi, rebuild
from .normal_years_download import MANIFEST, RAW

YEARS = (*range(2005, 2020), 2022)
ARCHIVE_YEARS = (2018, 2019, 2022)
POLLUTANTS = {"NO2": "no2", "PM10": "pm10", "PM2.5": "pm25"}
OFFSETS = (-1, 0, 1)                      # hours added to the EEA's start time to give fixed CET
DAYTIME = range(5, 20)
PROFILE = {"airbase": (2010, 2011, 2012), "verified": (2013, 2014, 2015)}
WORKERS = 6


def wanted(t: pd.Series, part: str) -> np.ndarray:
    y, md = t.dt.year, t.dt.month * 100 + t.dt.day
    period = (md >= 430) & (md <= 701)
    archive = y.isin(ARCHIVE_YEARS) & (((md >= 101) & (md <= 1001)))
    source = y <= 2012 if part == "airbase" else y >= 2013
    return (source & y.isin(YEARS) & (period | archive)).to_numpy()


def read_file(file: str) -> pd.DataFrame:
    """Valid hourly values of one file: code, series, t (start of the hour as stored), v."""
    _, part, _, name = file.split("/")
    d = pd.read_parquet(RAW / file, columns=["Start", "End", "Value", "AggType", "Validity"])
    d = d[(d.AggType == "hour") & (d.Validity >= 1)]
    d = d[wanted(d.Start, part)]
    if not ((d.End - d.Start) == pd.Timedelta(hours=1)).all():
        raise ValueError(f"{file}: an hourly value does not cover one hour")
    d = pd.DataFrame({"t": d.Start.to_numpy(), "v": pd.to_numeric(d.Value).to_numpy(dtype=np.float64)}).dropna()
    repeated = d.duplicated("t", keep=False)
    if repeated.any() and d[repeated].groupby("t").v.nunique().max() > 1:
        raise ValueError(f"{file}: different values for the same hour")
    d = d.drop_duplicates("t")
    d.insert(0, "series", name.removesuffix(".parquet"))
    d.insert(0, "code", re.search(r"DE[A-Z]{2}\d{3}", name).group())
    return d


@lru_cache(maxsize=None)
def hourly(pollutant: str, part: str) -> pd.DataFrame:
    man = pd.read_csv(MANIFEST)
    man = man[man.file.str.startswith(f"eea/{part}/{pollutant}/")].sort_values("file")
    key = hashlib.sha256("".join(man.sha256).encode()).hexdigest()[:16]
    cache = rebuild.DERIVED / f"eea_{part}_{pollutant}_{key}.pkl"
    if cache.exists():
        return pd.read_pickle(cache)
    with ProcessPoolExecutor(WORKERS) as pool:
        out = pd.concat(pool.map(read_file, man.file, chunksize=8), ignore_index=True)
    out[["code", "series"]] = out[["code", "series"]].astype("category")
    rebuild.DERIVED.mkdir(parents=True, exist_ok=True)
    out.to_pickle(cache)
    return out


def one_series(h: pd.DataFrame) -> pd.DataFrame:
    """For each station and year, only the series with the most valid hours in May and June."""
    year = h.t.dt.year
    mj = h[h.t.dt.month.isin([5, 6])]
    n = mj.groupby(["code", mj.t.dt.year.rename("year"), "series"], observed=True).size().rename("n").reset_index()
    n["series"] = n.series.astype(str)
    best = n.sort_values(["n", "series"], ascending=[False, True]).drop_duplicates(["code", "year"])
    chosen = set(zip(best.year, best.series))
    pairs = pd.DataFrame({"y": year, "s": h.series}).drop_duplicates()
    ok = {(y, s): (y, str(s)) in chosen for y, s in zip(pairs.y, pairs.s)}
    code = h.series.cat.codes.to_numpy().astype(np.int64) * 10_000 + year.to_numpy()
    lookup = {h.series.cat.categories.get_loc(s) * 10_000 + y: v for (y, s), v in ok.items()}
    good = np.array([k for k, v in lookup.items() if v])
    return h[np.isin(code, good)]


@lru_cache(maxsize=None)
def daily(pollutant: str, part: str, offset: int) -> pd.DataFrame:
    """uba_code, date, <p>day and max<p> with the given clock offset."""
    p = POLLUTANTS[pollutant]
    h = one_series(hourly(pollutant, part))
    t = h.t + pd.Timedelta(hours=offset)
    x = pd.DataFrame({"uba_code": h.code, "date": t.dt.normalize(), "hour": t.dt.hour, "v": h.v})
    keys = ["uba_code", "date"]
    top = x.groupby(keys, observed=True).v.max().rename(f"max{p}")
    mean = x[x.hour.isin(DAYTIME)].groupby(keys, observed=True).v.mean().rename(f"{p}day")
    out = pd.concat([mean, top], axis=1).reset_index()
    out["uba_code"] = out.uba_code.astype(str)
    return out


# --- clock (check 1) ---------------------------------------------------------------------------

def codes() -> pd.DataFrame:
    resolved = pd.read_csv(rebuild.RESULTS / "rebuild_stations.csv")
    return pd.concat([rebuild.named_codes(), resolved.loc[resolved.accepted, ["statid", "uba_code"]]], ignore_index=True)


def requested(pollutant: str) -> pd.DataFrame:
    """Stations whose EEA data were downloaded for this pollutant."""
    from .normal_years_download import EEA_ROLES, station_roles
    roles = station_roles()
    c = codes()
    return c[c.uba_code.map(roles).isin(EEA_ROLES[pollutant])]


def match(pollutant: str, variable: str, years, values: pd.DataFrame) -> pd.DataFrame:
    """Archived station-days next to other daily values, as in the panel rebuild."""
    u = rebuild.universe(POLLUTANTS[pollutant], requested(pollutant))
    u = u[u.year.isin(years)]
    return rebuild.compare(u, variable, values[["uba_code", "date", variable]].rename(columns={variable: "value"}))


def verified_offsets() -> pd.DataFrame:
    """Share of 2018 and 2019 station-days whose NO2 values match the archive, by offset."""
    rows = []
    for offset in OFFSETS:
        for variable in ("no2day", "maxno2"):
            s = rebuild.summarise(match("NO2", variable, (2018, 2019), daily("NO2", "verified", offset)))
            rows.append(dict(dataset="verified", offset=offset, measure=f"share of station-days matching, {variable}",
                             value=s["share"], n=s["station_days"]))
    return pd.DataFrame(rows)


def airbase_offsets(verified: int) -> pd.DataFrame:
    """For each station, the offset at which its mean daily NO2 profile (May and June) in 2010-2012
    correlates best with its own profile in 2013-2015; number of stations by offset."""
    profiles = {}
    for part, years in PROFILE.items():
        h = one_series(hourly("NO2", part))
        t = h.t + pd.Timedelta(hours=verified if part == "verified" else 0)
        ok = t.dt.year.isin(years) & t.dt.month.isin([5, 6])
        profiles[part] = h.v[ok].groupby([h.code[ok].astype(str), t[ok].dt.hour]).mean().unstack()
    a, v = (p.dropna() for p in (profiles["airbase"], profiles["verified"]))
    both = a.index.intersection(v.index)
    r = pd.DataFrame({o: [np.corrcoef(np.roll(a.loc[s], o), v.loc[s])[0, 1] for s in both] for o in OFFSETS}, index=both)
    best = r.idxmax(axis=1)
    return pd.DataFrame([dict(dataset="airbase", offset=o, measure="stations whose profile fits best", value=int((best == o).sum()),
                              n=len(both)) for o in OFFSETS]
                        + [dict(dataset="airbase", offset=o, measure="median correlation of profiles", value=float(r[o].median()),
                                n=len(both)) for o in OFFSETS])


def offsets() -> tuple[pd.DataFrame, dict[str, int]]:
    v = verified_offsets()
    day = v[v.measure.str.endswith("no2day")]
    chosen = {"verified": int(day.loc[day.value.idxmax(), "offset"])}
    a = airbase_offsets(chosen["verified"])
    count = a[a.measure.str.startswith("stations")]
    chosen["airbase"] = int(count.loc[count.value.idxmax(), "offset"])
    t = pd.concat([v, a], ignore_index=True)
    t["chosen"] = [o == chosen[d] for o, d in zip(t.offset, t.dataset)]
    return t, chosen


# --- panel ---------------------------------------------------------------------------------------

def panel(chosen: dict[str, int]) -> pd.DataFrame:
    """Daily values of all stations and years: statid, uba_code, date, <p>day, max<p>, and the index with
    (`aqi`) and without (`aqi_no_pm25`) PM2.5."""
    out = None
    for pollutant in POLLUTANTS:
        d = pd.concat([daily(pollutant, part, o) for part, o in chosen.items()], ignore_index=True)
        d = d[d.date.dt.year.isin(YEARS)]
        if d.duplicated(["uba_code", "date"]).any():
            raise ValueError("a station-day appears twice")
        out = d if out is None else out.merge(d, on=["uba_code", "date"], how="outer")
    out = codes().merge(out, on="uba_code")
    out["aqi"] = rebuild.indices(out.assign(maxo3=np.nan), grid_throughout=False)["aqi"].to_numpy()
    out["aqi_no_pm25"] = rebuild.indices(out.assign(maxo3=np.nan, maxpm25=np.nan), grid_throughout=False)["aqi"].to_numpy()
    return out

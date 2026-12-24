"""Rebuild the weather controls from DWD daily station data (docs/weather_plan.md).

Steps, as fixed in the plan:
1. Read the downloaded station files (data/raw/dwd/, pinned by data/dwd_manifest.csv).
2. For each monitoring station and variable, keep the ten closest DWD stations within 75 km and 200 m
   of altitude; the primary station is the closest with more than 50% non-missing values; its gaps are
   filled with OLS predictions from the other stations (working paper, footnote 14).
3. Score every candidate definition (day alignment x window x, for precipitation, station network) on
   the archived values that sit on DWD's 0.1 grid, i.e. those that are measurements. A station-day
   matches if the two values differ by at most 0.05 plus 1e-4. Select the highest share (ties: smaller
   median absolute difference); accept the variable if the share is at least 95%.
4. Report fill-ins, non-matching days, the station the archive appears to use, stations without
   weather, and the agreement of the two precipitation products.
5. Rerun the headline regression with rebuilt weather (checks W1-W3).

A station "reports" a variable if it has at least one value in the window that the candidate uses.

Usage (from the repository root, with src/ on the Python path):
    python -m nine_euro.weather
"""
from __future__ import annotations

import hashlib
import io
import re
import zipfile
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from functools import lru_cache

import numpy as np
import pandas as pd

from . import PACKAGE, RESULTS, ROOT, specs
from .crosswalk import uba_stations
from .dwd_download import COLLECTIONS, MANIFEST, RAW

DERIVED = ROOT / "data" / "derived"
KEEP = ("2009-12-31", "2022-10-01")       # days read from each file (one spare day at each end)
KEEP_HISTORY = ("2004-12-31", "2022-10-01")   # the same for the comparison with normal years (history=True)
YEARS = (2018, 2019, 2022)                # the archive's years; days are 1 January to 30 September
VARIABLES = {"temperature": "tempsq", "windspeed": "windsq", "niederschlag": "rainsq"}
PRODUCT = {"temperature": "TMK", "windspeed": "FM"}
SHIFTS = {"D": 0, "D+1": 1, "D-1": -1}
WINDOWS = {"pooled": (YEARS,), "by year": tuple((y,) for y in YEARS)}
SOURCES = {"temperature": ("kl",), "windspeed": ("kl",), "niederschlag": ("kl", "kl+rr")}

MAX_KM, MAX_ALTITUDE, N_CLOSEST = 75.0, 200.0, 10
MIN_SHARE = 0.5                           # a primary station needs more than this share of values
MIN_FIT = 30                              # estimation days a fill regression needs
TOLERANCE = 0.05 + 1e-4
SHARE_VARIABLE = 0.95
SHARE_SOURCE = 0.95


# --- DWD files -------------------------------------------------------------------------------

def verify_manifest() -> pd.DataFrame:
    """Check every manifest entry against its file; return the manifest."""
    man = pd.read_csv(MANIFEST)
    if man.file.duplicated().any():
        raise ValueError("duplicate files in the manifest")

    def bad(r) -> bool:
        return hashlib.sha256((RAW / r.file).read_bytes()).hexdigest() != r.sha256

    with ThreadPoolExecutor(6) as pool:
        wrong = [r.file for r, b in zip(man.itertuples(), pool.map(bad, man.itertuples())) if b]
    if wrong:
        raise ValueError(f"files do not match their manifest hash: {wrong[:5]}")
    return man


def clean(values: pd.DataFrame, name: str) -> pd.DataFrame:
    """-999 is DWD's missing code. Wind and precipitation have no other negative value."""
    out = values.mask(values == -999)
    for c in out.columns.intersection(["FM", "RSK", "RS"]):
        if (out[c] < 0).any():
            raise ValueError(f"negative {c} in {name}")
    return out


def read_station_file(raw: bytes, folder: str, name: str, keep: tuple[str, str] = KEEP) -> pd.DataFrame:
    """Daily values of one station file, restricted to `keep`: station, date and the plan's columns."""
    columns = list(COLLECTIONS[folder][2])
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        data = [n for n in z.namelist() if n.startswith("produkt_")]
        text = z.read(data[0])
    d = pd.read_csv(io.BytesIO(text), sep=";", skipinitialspace=True, encoding="latin-1",
                    usecols=lambda c: c.strip() in {"STATIONS_ID", "MESS_DATUM", *columns})
    d.columns = [c.strip() for c in d.columns]
    d["date"] = pd.to_datetime(d.MESS_DATUM.astype(str), format="%Y%m%d")
    d = d[d.date.between(*keep)]
    values = clean(d[columns].astype(np.float64), name)
    return pd.concat([d[["STATIONS_ID", "date"]].rename(columns={"STATIONS_ID": "station"}), values], axis=1)


def dwd_files(history: bool) -> pd.DataFrame:
    """Station files: file (folder/name), sha256 and path. With `history`, also the files of stations that
    closed before 2018, downloaded for the comparison with normal years."""
    man = pd.read_csv(MANIFEST)
    man["path"] = [RAW / f for f in man.file]
    if history:
        from . import normal_years_download as ny
        more = pd.read_csv(ny.MANIFEST)
        more = more[more.file.str.startswith("dwd/")]
        more["path"] = [ny.RAW / f for f in more.file]
        man = pd.concat([man, more.assign(file=more.file.str.removeprefix("dwd/"))], ignore_index=True)
    return man[man.file.str.endswith(".zip")].sort_values("file")


@lru_cache(maxsize=None)
def dwd_values(history: bool = False) -> dict[str, pd.DataFrame]:
    """TMK, FM, RSK and RS as day x station tables."""
    man, keep = dwd_files(history), KEEP_HISTORY if history else KEEP
    key = hashlib.sha256("".join([*man.sha256, *keep]).encode()).hexdigest()[:16]
    cache = DERIVED / f"dwd_daily_{key}.pkl"
    if cache.exists():
        return pd.read_pickle(cache)

    def read(file: str, path) -> tuple[str, pd.DataFrame]:
        folder, name = file.split("/")
        return folder, read_station_file(path.read_bytes(), folder, name, keep)

    with ThreadPoolExecutor(6) as pool:
        parts = list(pool.map(read, man.file, man.path))
    days = pd.date_range(*keep)
    out = {}
    for folder, (_, _, columns) in COLLECTIONS.items():
        d = pd.concat([x for f, x in parts if f == folder], ignore_index=True)
        if d.duplicated(["station", "date"]).any():
            raise ValueError(f"duplicate station-days in {folder}")
        for c in columns:
            out[c] = d.pivot(index="date", columns="station", values=c).reindex(days).dropna(axis=1, how="all")
    DERIVED.mkdir(parents=True, exist_ok=True)
    pd.to_pickle(out, cache)
    return out


def read_station_list(raw: bytes) -> pd.DataFrame:
    """Station id, altitude (m), latitude and longitude from a DWD station list."""
    line = re.compile(r"\s*(\d+)\s+(\d{8})\s+(\d{8})\s+(-?\d+)\s+(-?[\d.]+)\s+(-?[\d.]+)\s+\S")
    rows = [m.groups() for m in map(line.match, raw.decode("latin-1").splitlines()) if m]
    out = pd.DataFrame(rows, columns=["station", "start", "end", "altitude", "lat", "lon"])
    out = out.astype({"station": int, "altitude": float, "lat": float, "lon": float})
    return out.drop_duplicates("station").set_index("station")


@lru_cache(maxsize=None)
def station_list(folder: str) -> pd.DataFrame:
    return read_station_list((RAW / folder / COLLECTIONS[folder][1]).read_bytes())


@lru_cache(maxsize=None)
def source(variable: str, network: str, history: bool = False) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(day x station values, station list) for one variable and candidate network."""
    v = dwd_values(history)
    kl = station_list("kl")
    if variable != "niederschlag":
        x = v[PRODUCT[variable]]
        return x, kl.loc[x.columns]
    if network == "kl":
        return v["RSK"], kl.loc[v["RSK"].columns]
    only_kl = v["RSK"].columns.difference(v["RS"].columns)
    x = pd.concat([v["RS"], v["RSK"][only_kl]], axis=1)
    return x, pd.concat([station_list("more_precip").loc[v["RS"].columns], kl.loc[only_kl]])


# --- distances -------------------------------------------------------------------------------

def vincenty_km(lat1, lon1, lat2, lon2) -> np.ndarray:
    """Vincenty's inverse formula on the WGS84 ellipsoid (arrays in degrees, result in km)."""
    a, f = 6378137.0, 1 / 298.257223563
    b = (1 - f) * a
    lat1, lon1, lat2, lon2 = np.broadcast_arrays(*(np.radians(np.asarray(x, float)) for x in (lat1, lon1, lat2, lon2)))
    u1, u2 = np.arctan((1 - f) * np.tan(lat1)), np.arctan((1 - f) * np.tan(lat2))
    s1, c1, s2, c2 = np.sin(u1), np.cos(u1), np.sin(u2), np.cos(u2)
    diff = lon2 - lon1
    lam = diff.copy()
    with np.errstate(invalid="ignore", divide="ignore"):
        for _ in range(100):
            sl, cl = np.sin(lam), np.cos(lam)
            sin_s = np.hypot(c2 * sl, c1 * s2 - s1 * c2 * cl)
            cos_s = s1 * s2 + c1 * c2 * cl
            sigma = np.arctan2(sin_s, cos_s)
            sin_a = np.where(sin_s > 0, c1 * c2 * sl / sin_s, 0.0)
            cos2_a = 1 - sin_a ** 2
            cos_2m = np.where(cos2_a > 0, cos_s - 2 * s1 * s2 / cos2_a, 0.0)
            c = f / 16 * cos2_a * (4 + f * (4 - 3 * cos2_a))
            new = diff + (1 - c) * f * sin_a * (
                sigma + c * sin_s * (cos_2m + c * cos_s * (2 * cos_2m ** 2 - 1)))
            done = np.nanmax(np.abs(new - lam)) < 1e-12
            lam = new
            if done:
                break
    u_sq = cos2_a * (a ** 2 - b ** 2) / b ** 2
    big_a = 1 + u_sq / 16384 * (4096 + u_sq * (-768 + u_sq * (320 - 175 * u_sq)))
    big_b = u_sq / 1024 * (256 + u_sq * (-128 + u_sq * (74 - 47 * u_sq)))
    d_sigma = big_b * sin_s * (cos_2m + big_b / 4 * (
        cos_s * (2 * cos_2m ** 2 - 1)
        - big_b / 6 * cos_2m * (4 * sin_s ** 2 - 3) * (4 * cos_2m ** 2 - 3)))
    return b * big_a * (sigma - d_sigma) / 1000


@lru_cache(maxsize=1)
def monitors() -> pd.DataFrame:
    """Monitoring stations with a UBA code: statid, uba_code, lat, lon, altitude."""
    xw = pd.read_csv(RESULTS / "station_crosswalk.csv", keep_default_na=False, dtype={"statid": int})
    resolved = pd.read_csv(RESULTS / "rebuild_stations.csv")
    codes = pd.concat([xw.loc[xw.match == "name", ["statid", "uba_code"]],
                       resolved.loc[resolved.accepted, ["statid", "uba_code"]]])
    u = uba_stations().set_index("station code")
    codes["lat"] = u.loc[codes.uba_code, "station latitude"].astype(float).to_numpy()
    codes["lon"] = u.loc[codes.uba_code, "station longitude"].astype(float).to_numpy()
    altitude = pd.read_stata(PACKAGE / "dta" / "air_pollution.dta", columns=["statid", "station_altitude"],
                             convert_categoricals=False).drop_duplicates("statid").set_index("statid")
    codes["altitude"] = pd.to_numeric(altitude.station_altitude.loc[codes.statid]).to_numpy(dtype=float)
    return codes.sort_values("statid").reset_index(drop=True)


@lru_cache(maxsize=None)
def nearby(variable: str, network: str, history: bool = False) -> dict[int, pd.DataFrame]:
    """DWD stations within 75 km of each monitoring station, closest first: station, km, eligible."""
    _, stations = source(variable, network, history)
    out = {}
    for m in monitors().itertuples(index=False):
        box = stations[(np.abs(stations.lat - m.lat) < 1) & (np.abs(stations.lon - m.lon) < 1.5)]
        km = vincenty_km(m.lat, m.lon, box.lat.to_numpy(), box.lon.to_numpy())
        near = pd.DataFrame({"station": box.index, "km": km,
                             "eligible": (np.abs(box.altitude - m.altitude) <= MAX_ALTITUDE).to_numpy()})
        out[m.statid] = near[near.km <= MAX_KM].sort_values(["km", "station"]).reset_index(drop=True)
    return out


# --- matching rule ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Definition:
    shift: str = "D"
    window: str = "pooled"
    network: str = "kl"


def window_days(years) -> pd.DatetimeIndex:
    return pd.DatetimeIndex(np.concatenate([pd.date_range(f"{y}-01-01", f"{y}-09-30") for y in years]))


def fill(y: np.ndarray, x: np.ndarray) -> np.ndarray:
    """Fill gaps in y with OLS predictions from the columns of x (closest first): all columns at
    first, then without the farthest, down to one. Returns y with the predictions added."""
    out = y.copy()
    for m in range(x.shape[1], 0, -1):
        gaps = np.isnan(out)
        if not gaps.any():
            break
        seen = ~np.isnan(x[:, :m]).any(axis=1)
        use = seen & ~np.isnan(y)
        target = seen & gaps
        if use.sum() < MIN_FIT or not target.any():
            continue
        design = np.column_stack([np.ones(len(y)), x[:, :m]])
        beta = np.linalg.lstsq(design[use], y[use], rcond=None)[0]
        out[target] = design[target] @ beta
    return out


def match_station(values: np.ndarray, position: dict, near: pd.DataFrame) -> tuple[int | None, np.ndarray | None, np.ndarray | None]:
    """Primary station, its values and its filled values for one monitoring station and window.
    `values` is day x station, `position` maps a DWD station to its column."""
    candidates = [s for s in near.station[near.eligible]]
    chosen = []
    for s in candidates:
        if not np.isnan(values[:, position[s]]).all():
            chosen.append(s)
            if len(chosen) == N_CLOSEST:
                break
    for s in chosen:
        y = values[:, position[s]]
        if np.mean(~np.isnan(y)) > MIN_SHARE:
            others = [position[o] for o in chosen if o != s]
            return s, y, fill(y, values[:, others]) if others else y.copy()
    return None, None, None


@lru_cache(maxsize=None)
def rebuild(variable: str, definition: Definition, windows: tuple | None = None, history: bool = False) -> pd.DataFrame:
    """statid, date, primary (DWD station), measured (primary's value) and value (gaps filled)."""
    x, _ = source(variable, definition.network, history)
    near = nearby(variable, definition.network, history)
    position = {s: i for i, s in enumerate(x.columns)}
    parts = []
    for years in windows or WINDOWS[definition.window]:
        days = window_days(years)
        block = x.reindex(days + pd.Timedelta(days=SHIFTS[definition.shift])).to_numpy()
        for statid, n in near.items():
            primary, measured, filled = match_station(block, position, n)
            if primary is not None:
                parts.append(pd.DataFrame(dict(statid=statid, date=days, primary=primary,
                                               measured=measured, value=filled)))
    return pd.concat(parts, ignore_index=True)


# --- comparison with the archive ------------------------------------------------------------

@lru_cache(maxsize=1)
def archive() -> pd.DataFrame:
    cols = ["statid", "date", "year", *VARIABLES]
    d = pd.read_stata(PACKAGE / "dta" / "air_pollution.dta", columns=cols, convert_categoricals=False)
    d[list(VARIABLES)] = d[list(VARIABLES)].astype(np.float64)
    return d[d.statid.isin(monitors().statid)].reset_index(drop=True)


def on_grid(x: pd.Series) -> np.ndarray:
    """True where a value is a multiple of 0.1, up to float32 storage."""
    x = x.to_numpy(dtype=np.float64)
    return np.isclose(x * 10, np.round(x * 10), atol=1e-3)


def candidates(variable: str) -> list[Definition]:
    return [Definition(s, w, n) for n in SOURCES[variable] for s in SHIFTS for w in WINDOWS]


def compare(variable: str, definition: Definition) -> pd.DataFrame:
    """Archived station-days with a value: archived and rebuilt values, grid flag and match."""
    a = archive()[["statid", "date", "year", variable]].dropna().rename(columns={variable: "archived"})
    m = a.merge(rebuild(variable, definition), on=["statid", "date"], how="left")
    m["measurement"] = on_grid(m.archived)
    m["absdiff"] = (m.value - m.archived).abs()
    m["match"] = m.absdiff <= TOLERANCE
    return m


def summarise(m: pd.DataFrame) -> dict:
    return dict(station_days=len(m), matched=int(m.match.sum()), share=float(m.match.mean()),
                median_absdiff=float(m.absdiff.median()), missing=int(m.value.isna().sum()))


def select() -> tuple[pd.DataFrame, dict[str, Definition]]:
    rows, chosen = [], {}
    for variable in VARIABLES:
        scores = []
        for d in candidates(variable):
            m = compare(variable, d)
            scores.append(dict(variable=variable, network=d.network, day=d.shift, window=d.window,
                               **summarise(m[m.measurement])))
        scores = pd.DataFrame(scores).sort_values(["share", "median_absdiff"], ascending=[False, True])
        scores["selected"] = [True] + [False] * (len(scores) - 1)
        best = scores.iloc[0]
        chosen[variable] = Definition(best.day, best.window, best.network)
        rows.append(scores)
    out = pd.concat(rows, ignore_index=True)
    out["accepted"] = out.selected & (out.share >= SHARE_VARIABLE)
    return out, chosen


def fill_ins(chosen: dict[str, Definition]) -> pd.DataFrame:
    """Archived values off the 0.1 grid against the rebuilt values."""
    rows = []
    for variable, d in chosen.items():
        m = compare(variable, d)
        m = m[~m.measurement]
        rows.append(dict(variable=variable, station_days=len(m), rebuilt=int(m.value.notna().sum()),
                         rebuilt_as_fill=int((m.value.notna() & m.measured.isna()).sum()),
                         share_within_tolerance=float(m.match.mean()),
                         median_absdiff=float(m.absdiff.median()), p95_absdiff=float(m.absdiff.quantile(0.95))))
    return pd.DataFrame(rows)


def mismatches(chosen: dict[str, Definition]) -> pd.DataFrame:
    """Measured station-days by year, state network and station (stations only where some day fails)."""
    network = monitors().set_index("statid").uba_code.str[2:4]
    rows = []
    for variable, d in chosen.items():
        m = compare(variable, d)
        m = m[m.measurement].copy()
        m["network"] = m.statid.map(network)
        for level, keys in [("year", ["year"]), ("network", ["network"]), ("station", ["statid"])]:
            t = m.groupby(keys).apply(lambda g: pd.Series(summarise(g)), include_groups=False).reset_index()
            rows.append(t[t.share < 1].assign(variable=variable, level=level) if level == "station"
                        else t.assign(variable=variable, level=level))
    out = pd.concat(rows, ignore_index=True)
    first = ["variable", "level", "year", "network", "statid"]
    out = out[first + [c for c in out.columns if c not in first]]
    for c in ["year", "statid", "station_days", "matched", "missing"]:
        out[c] = out[c].astype("Int64")
    return out


# --- diagnostics -----------------------------------------------------------------------------

def source_stations(chosen: dict[str, Definition]) -> pd.DataFrame:
    """For each monitoring station, variable and year: the DWD station within 75 km (any altitude, any
    coverage) whose values equal the archive on the most measured days, next to the rule's primary."""
    rows = []
    for variable, d in chosen.items():
        network = SOURCES[variable][-1]               # precipitation: search every station
        tables = [source(variable, network)[0]]
        if variable == "niederschlag":
            tables.append(dwd_values()["RSK"])        # climate-station product where both exist
        near = nearby(variable, network)
        a = archive()[["statid", "date", "year", variable]].dropna()
        a = a[on_grid(a[variable])]
        primary = rebuild(variable, d).assign(year=lambda t: t.date.dt.year).groupby(["statid", "year"]).primary.first()
        for (statid, year), g in a.groupby(["statid", "year"]):
            best = (-1, None, np.nan)
            n = near[statid]
            for t in tables:
                cols = [s for s in n.station if s in t.columns]
                if not cols:
                    continue
                v = t.reindex(pd.DatetimeIndex(g.date) + pd.Timedelta(days=SHIFTS[d.shift]))[cols].to_numpy()
                hits = (np.abs(v - g[variable].to_numpy()[:, None]) <= TOLERANCE).sum(axis=0)
                i = int(hits.argmax())
                if hits[i] > best[0]:
                    best = (int(hits[i]), cols[i], float(n.km[n.station == cols[i]].iloc[0]))
            p = primary.get((statid, year))
            rows.append(dict(variable=variable, statid=statid, year=year, station_days=len(g), best_station=best[1],
                             best_km=best[2], best_matched=max(best[0], 0), best_share=max(best[0], 0) / len(g),
                             primary=p, best_is_primary=best[1] == p))
    out = pd.DataFrame(rows)
    for c in ["best_station", "primary"]:
        out[c] = out[c].astype("Int64")
    return out


def source_summary(s: pd.DataFrame) -> pd.DataFrame:
    s = s.assign(found=s.best_share >= SHARE_SOURCE)
    s["found_and_primary"] = s.found & s.best_is_primary
    return s.groupby("variable", sort=False).agg(
        station_years=("found", "size"), share_found=("found", "mean"),
        share_best_is_primary=("best_is_primary", "mean"),
        share_found_and_primary=("found_and_primary", "mean")).reset_index()


def without_weather(chosen: dict[str, Definition]) -> pd.DataFrame:
    """Stations with no archived value of a variable in any year, and what the rule finds for them."""
    rows = []
    for variable, d in chosen.items():
        have = archive().groupby("statid")[variable].count()
        for statid in have.index[have == 0]:
            n = nearby(variable, d.network)[statid]
            r = rebuild(variable, d)
            rows.append(dict(variable=variable, statid=statid, dwd_within_75km=len(n), eligible=int(n.eligible.sum()),
                             rule_finds_station=bool((r.statid == statid).any())))
    return pd.DataFrame(rows)


def precipitation_products() -> pd.DataFrame:
    """RSK and RS at stations with both files, on the archive's days."""
    v = dwd_values()
    both = v["RS"].columns.intersection(v["RSK"].columns)
    days = window_days(YEARS)
    a, b = v["RS"].loc[days, both].to_numpy(), v["RSK"].loc[days, both].to_numpy()
    seen = ~np.isnan(a) & ~np.isnan(b)
    return pd.DataFrame([dict(stations=len(both), station_days=int(seen.sum()),
                              share_equal=float((np.abs(a - b)[seen] <= 1e-6).mean()),
                              only_rs=int((~np.isnan(a) & np.isnan(b)).sum()),
                              only_rsk=int((np.isnan(a) & ~np.isnan(b)).sum()))])


# --- checks W1-W3 ----------------------------------------------------------------------------

def weather_panel(chosen: dict[str, Definition], filled: bool = True, windows: tuple | None = None,
                  history: bool = False) -> pd.DataFrame:
    """statid, date and the six weather terms, stored as float like the authors' variables."""
    out = None
    for variable, square in VARIABLES.items():
        r = rebuild(variable, chosen[variable], windows, history)
        t = r[["statid", "date"]].assign(**{variable: specs.f32(r.value if filled else r.measured)})
        t[square] = specs.f32(t[variable] ** 2)
        out = t if out is None else out.merge(t, on=["statid", "date"], how="outer")
    return out


def with_weather(m: specs.Model, weather: pd.DataFrame) -> specs.Model:
    d = m.data.drop(columns=specs.WEATHER).merge(weather, on=["statid", "date"], how="left")
    return specs.Model(m.table, m.column, d, m.outcome, m.regressors, m.fes, m.cluster, m.terms)


def checks(chosen: dict[str, Definition]) -> pd.DataFrame:
    from . import rebuild as panel

    definitions = pd.read_csv(RESULTS / "rebuild_selected.csv")
    rebuilt = panel.panel({r.variable: (r.window, r.clock, r.completeness) for r in definitions.itertuples()},
                          pd.read_csv(RESULTS / "rebuild_stations.csv"))
    index = panel.indices(rebuilt, grid_throughout=False)
    full, measured = weather_panel(chosen), weather_panel(chosen, filled=False)
    rows = [panel._estimate(panel.headline(None), "archived index, archived weather"),
            panel._estimate(with_weather(panel.headline(None), full), "W1 archived index, rebuilt weather"),
            panel._estimate(with_weather(panel.headline(None), measured), "W2 as W1, gaps not filled"),
            panel._estimate(panel.headline(index), "R1 rebuilt index, archived weather"),
            panel._estimate(with_weather(panel.headline(index), full), "W3 rebuilt index, rebuilt weather")]
    rows += [panel._estimate(m, "archived pollutant, archived weather") for m in panel.pollutant_models(None)]
    rows += [panel._estimate(with_weather(m, full), "W3 rebuilt pollutant, rebuilt weather")
             for m in panel.pollutant_models(rebuilt)]
    return pd.DataFrame(rows)


def main() -> None:
    verify_manifest()
    scores, chosen = select()

    def save(t: pd.DataFrame, name: str, show: bool = True) -> None:
        t.to_csv(RESULTS / f"weather_{name}.csv", index=False, float_format="%.6g")
        if show:
            print(f"\n{name}\n{t.to_string(index=False)}", flush=True)

    pd.set_option("display.width", 200)
    save(scores, "candidates")
    save(fill_ins(chosen), "fillins")
    miss = mismatches(chosen)
    save(miss, "mismatches", show=False)
    print(miss[miss.level != "station"].to_string(index=False))
    s = source_stations(chosen)
    save(s, "source_stations", show=False)
    save(source_summary(s), "source_summary")
    save(without_weather(chosen), "without")
    save(precipitation_products(), "precipitation_products")
    save(checks(chosen), "checks")


if __name__ == "__main__":
    main()

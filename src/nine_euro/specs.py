"""The 57 regressions in the authors' archived tables, translated section by section from Tables.do.

Each section function mirrors the do-file's data steps, including state carried over between
sections and Stata semantics that change results:
- variables stored as `float` are rounded to single precision when Stata writes them
  (`replace meanfuel=meanfuel*100`, `replace aqi=log(aqi)`);
- log(x) is missing for x <= 0;
- missing numeric values compare as larger than any number (`x > r(p75)` is true when x is missing);
- empty strings are missing (the cluster variable `kreis` is a string);
- `summarize, detail` uses Stata's own percentile definition.
Line references are to third_party/gohl_schrauth_2024/Tables.do.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

import numpy as np
import pandas as pd

from . import PACKAGE

WEATHER = ["windspeed", "temperature", "niederschlag", "rainsq", "tempsq", "windsq"]
POLLUTANTS = ["lnpm10day", "lnpm25day", "lnno2day", "pm10day", "pm25day", "no2day"]
FE_MAIN = [("year", "bl"), ("month", "bl"), ("dow",), ("statid",)]
AIR_COLS = (
    "statid date year day month dow typeofstation aqi aqiback feiertag meanfuel treatgroup post "
    "placebo ferien kreis bl weekend fua fua_core kr_shfahrl".split() + WEATHER + POLLUTANTS
)
TRAFFIC_COLS = "statid year month dow hour ferien feiertag treatgroup post lkfz_vol meanfuel".split() + WEATHER


@dataclass
class Model:
    table: str
    column: int
    data: pd.DataFrame
    outcome: str
    regressors: list[str]
    fes: list[tuple[str, ...]]
    cluster: str | None            # None means vce(robust)
    terms: tuple[str, ...] = ("inter",)


# --- Stata semantics -------------------------------------------------------------------------

def f32(x: pd.Series) -> pd.Series:
    """Round to single precision, as when Stata stores a result in a `float` variable."""
    return x.astype(np.float32).astype(np.float64)


def stata_log(x: pd.Series) -> pd.Series:
    return np.log(x.where(x > 0))


def stata_p75(x: pd.Series) -> float:
    """r(p75) from `summarize, detail`: x_(floor(np)+1), or the mean of x_(np) and x_(np+1) if np is whole."""
    v = np.sort(x.dropna().to_numpy())
    h = len(v) * 0.75
    i = int(np.floor(h))
    return float((v[i - 1] + v[i]) / 2) if h == i else float(v[i])


def stata_gt(x: pd.Series, c: float) -> pd.Series:
    """Stata's `x > c`: missing counts as +infinity, so it is true for missing x."""
    return (x > c) | x.isna()


def fuel_slopes(df: pd.DataFrame) -> list[str]:
    """`i.year#c.meanfuel meanfuel` spans the same space as one fuel slope per year."""
    names = []
    for year in sorted(df.year.unique()):
        name = f"fuel_{year}"
        df[name] = df.meanfuel * (df.year == year)
        names.append(name)
    return names


# --- Data ------------------------------------------------------------------------------------

@lru_cache(maxsize=1)
def _air_raw() -> pd.DataFrame:
    df = pd.read_stata(PACKAGE / "dta" / "air_pollution.dta", columns=AIR_COLS, convert_categoricals=False)
    for c in df.select_dtypes(include=["float32"]):
        df[c] = df[c].astype(np.float64)
    df["kreis"] = df.kreis.where(df.kreis.str.strip() != "")
    return df


@lru_cache(maxsize=1)
def _traffic_raw() -> pd.DataFrame:
    df = pd.read_stata(PACKAGE / "dta" / "traffic_berlin.dta", columns=TRAFFIC_COLS, convert_categoricals=False)
    for c in df.select_dtypes(include=["float32"]):
        df[c] = df[c].astype(np.float64)
    return df


def air() -> pd.DataFrame:
    return _air_raw().copy()


def prepare(df: pd.DataFrame, traffic_only: bool = True, drop_holidays: bool = True) -> pd.DataFrame:
    """The common opening of most sections (e.g. lines 16-28)."""
    df["meanfuel"] = f32(df.meanfuel * 100)
    df["inter"] = ((df.treatgroup == 1) & (df.post == 1)).astype(float)
    if traffic_only:
        df = df.loc[df.typeofstation == 3]
    if drop_holidays:
        df = df.loc[df.ferien != 1]
    return df.copy()


def months(df: pd.DataFrame, *ms: int) -> pd.DataFrame:
    return df.loc[df.month.isin(ms)].copy()


def model(table, column, df, outcome, regressors, fes, cluster, terms=("inter",)) -> Model:
    return Model(table, column, df, outcome, regressors, fes, cluster, tuple(terms))


WINDOWS = [(5, 6), (5, 6, 7), (5, 6, 7, 8)]


def _did(df, table, start, outcome, controls, cluster, add_ferien_from=None):
    """Columns for May-June, May-July and May-August with inter = treatgroup*post."""
    out = []
    for j, ms in enumerate(WINDOWS):
        d = months(df, *ms)
        extra = ["ferien"] if add_ferien_from is not None and j >= add_ferien_from else []
        x = ["inter", *fuel_slopes(d), *controls, *extra]
        out.append(model(table, start + j, d, outcome, x, FE_MAIN, cluster))
    return out


def _placebo(df, table, start, outcome, cluster, add_ferien_from=None):
    out = []
    for j, ms in enumerate(WINDOWS):
        d = months(df, *ms)
        d = d.loc[d.year != 2022].copy()
        d["inter"] = d.placebo * d.post
        extra = ["ferien"] if add_ferien_from is not None and j >= add_ferien_from else []
        x = ["feiertag", *WEATHER, "post", "inter", *fuel_slopes(d), *extra]
        out.append(model(table, start + j, d, outcome, x, FE_MAIN, cluster))
    return out


def _aug_sep(df, table, column, outcome, cluster, flag="treatgroup", extra=("ferien",)):
    d = months(df, 8, 9)
    treated = (d.treatgroup == 1) if flag == "treatgroup" else (d.year == 2022)
    d["inter"] = (treated & (d.month == 9)).astype(float)
    x = ["inter", *fuel_slopes(d), "feiertag", *WEATHER, *extra]
    return model(table, column, d, outcome, x, FE_MAIN, cluster)


# --- Sections of Tables.do -------------------------------------------------------------------

def section2_absolute():
    """Lines 16-100: Table A.3, levels of the AQI. Columns 2-4 add `ferien` (all zero here)."""
    df = prepare(air())
    out = _did(df, "main_day_absolute", 1, "aqi", ["feiertag", *WEATHER], "kreis", add_ferien_from=1)
    out.append(_aug_sep(df, "main_day_absolute", 4, "aqi", "kreis"))
    return out, df


def section3_main(df):
    """Lines 106-227: Table 1. Continues on section 2's data after `replace aqi=log(aqi)`."""
    df = df.copy()
    df["aqi"] = f32(stata_log(df.aqi))
    out = _did(df, "main_day", 1, "aqi", ["feiertag", *WEATHER], "kreis")
    out += _placebo(df, "main_day", 4, "aqi", "kreis", add_ferien_from=1)
    out.append(_aug_sep(df, "main_day", 7, "aqi", "kreis"))
    return out


def section4a_berlin():
    """Lines 236-310: Table A.1 (air). Berlin traffic stations; school holidays kept and controlled for."""
    df = prepare(air(), drop_holidays=False)
    df["aqi"] = f32(stata_log(df.aqi))
    df["interferien"] = df.inter * df.ferien
    df = df.loc[df.bl == 11]
    out = []
    for j, ms in enumerate(WINDOWS):
        d = months(df, *ms)
        x = ["inter", *fuel_slopes(d), "feiertag", *WEATHER, "ferien", "interferien"]
        out.append(model("Berlin_air", j + 1, d, "aqi", x, FE_MAIN, None))
    return out


def section4b_traffic():
    """Lines 317-392: Table A.1 (traffic). Hourly car volumes in Berlin, 6 a.m. to 8 p.m."""
    df = _traffic_raw().copy()
    df = df.loc[df.ferien != 1].copy()
    df["meanfuel"] = f32(df.meanfuel * 100)
    df = df.loc[(df.hour >= 6) & (df.hour <= 20)]
    fes = [("dow",), ("statid",), ("month",), ("year",)]
    out = []
    for j, ms in enumerate(WINDOWS):
        d = months(df, *ms)
        d["inter"] = ((d.treatgroup == 1) & (d.post == 1)).astype(float)
        x = ["inter", *fuel_slopes(d), "feiertag", *WEATHER]
        out.append(model("traffic_berlin", j + 1, d, "lkfz_vol", x, fes, None))
    return out


def section5_statid():
    """Lines 400-466: Table A.6, station-specific year, month and weekday effects."""
    df = prepare(air())
    df["aqi"] = f32(stata_log(df.aqi))
    df["inter_x_ferien"] = df.inter * df.ferien      # i.inter#ferien: ferien is 0 here, so omitted
    fes = [("year", "statid"), ("month", "statid"), ("dow", "statid"), ("statid",)]
    out = []
    for j, ms in enumerate(WINDOWS):
        d = months(df, *ms)
        x = ["inter", *fuel_slopes(d), "feiertag", *WEATHER, "ferien", "inter_x_ferien"]
        out.append(model("statidinter", j + 1, d, "aqi", x, fes, "kreis"))
    return out, df


def section6_7_cluster(df):
    """Lines 472-755: Tables A.4 and A.5. Same models as Table 1 on section 5's data, clustered
    by station and by station-year. Column 7 defines the treatment as year==2022 & month==9."""
    df = df.copy()
    # Line 618: arithmetic product, computed by Stata in double precision and stored as float
    # (exact here). Cast first: statid and year are int16, and their product overflows int16.
    df["clusteryear"] = f32(df.statid.astype(np.float64) * df.year.astype(np.float64))
    out = []
    for table, cluster in [("clusterstation", "statid"), ("clusterstationyear", "clusteryear")]:
        out += _did(df, table, 1, "aqi", ["feiertag", *WEATHER], cluster)
        out += _placebo(df, table, 4, "aqi", cluster)
        out.append(_aug_sep(df, table, 7, "aqi", cluster, flag="year2022", extra=()))
    return out, df


HETERO_X = ["ferien", "weekend", "feiertag", *WEATHER, "post"]
FE_HET = [("statid",), ("year", "bl"), ("month", "bl"), ("dow",)]


def section8_heterogeneity(df):
    """Lines 761-836: Table 2. Continues on section 7's data restricted to May-June."""
    df = months(df, 5, 6)
    df["inter"] = df.treatgroup * df.post                       # line 745
    df["high_trans"] = stata_gt(df.kr_shfahrl, stata_p75(df.kr_shfahrl)).astype(float)
    out = []
    col = 1
    for var in ["fua_core", "fua", "high_trans", "weekend"]:
        for value in (1, 0):
            d = df.loc[df[var] == value].copy()
            x = ["inter", *HETERO_X, *fuel_slopes(d)]
            out.append(model("heterogeneity", col, d, "aqi", x, FE_HET, "kreis"))
            col += 1
    # Lines 803-828: background stations, background index.
    b = air()
    b = b.loc[(b.ferien == 0) & b.month.isin([5, 6])]
    b = prepare(b, traffic_only=False, drop_holidays=False)
    b = b.loc[b.typeofstation == 1].copy()
    b["aqiback"] = f32(stata_log(b.aqiback))
    x = ["ferien", "weekend", "feiertag", *WEATHER, "post", "inter", *fuel_slopes(b)]
    out.append(model("heterogeneity", 9, b, "aqiback", x, FE_HET, "kreis"))
    return out


def section9_interactions():
    """Lines 842-924: Table A.2. Interaction models; column 5 pools traffic and background stations."""
    df = prepare(months(air(), 5, 6))
    df["aqi"] = f32(stata_log(df.aqi))
    df["high_trans"] = stata_gt(df.kr_shfahrl, stata_p75(df.kr_shfahrl)).astype(float)
    out = []
    for col, var in enumerate(["fua_core", "fua", "high_trans", "weekend"], start=1):
        d = df.copy()
        term = f"interhetero{var}"
        d[term] = d[var] * d.inter
        x = ["inter", term, var, "weekend", "feiertag", *WEATHER, "post", *fuel_slopes(d)]
        out.append(model("heterogeneity_inter", col, d, "aqi", x, FE_HET, "kreis", ("inter", term)))
    p = air()
    p = p.loc[(p.ferien == 0) & p.month.isin([5, 6])]
    p = prepare(p, traffic_only=False, drop_holidays=False)
    p["background"] = (p.typeofstation == 1).astype(float)
    p["aqi"] = f32(stata_log(p.aqi))
    p.loc[p.typeofstation == 1, "aqi"] = f32(stata_log(p.aqiback))
    p["interheterobackground"] = p.background * p.inter
    x = ["inter", "interheterobackground", "background", "weekend", "feiertag", *WEATHER, "post", *fuel_slopes(p)]
    out.append(model("heterogeneity_inter", 5, p, "aqi", x, FE_HET, "kreis", ("inter", "interheterobackground")))
    return out


def section10_pollutants():
    """Lines 931-965: Table A.8, individual pollutants."""
    df = prepare(months(air(), 5, 6))
    out = []
    for col, y in enumerate(POLLUTANTS, start=1):
        d = df.copy()
        x = [*HETERO_X[:-1], "post", "inter", *fuel_slopes(d)]
        out.append(model("main_pollutant", col, d, y, x, FE_HET, "kreis"))
    return out


def section11_dropdays():
    """Lines 974-1019: dropping 0, 1 and 2 days on each side of 1 June 2022, cumulatively."""
    df = prepare(months(air(), 5, 6))
    df["aqi"] = f32(stata_log(df.aqi))
    out = []
    for i in range(3):
        y22 = df.year == 2022
        df = df.loc[~((df.day > 31 - i) & (df.month == 5) & y22) & ~((df.day <= i) & (df.month == 6) & y22)].copy()
        d = df.copy()
        x = [*HETERO_X[:-1], "post", "inter", *fuel_slopes(d)]
        out.append(model("dropobs", i + 1, d, "aqi", x, FE_HET, "kreis"))
    return out


def all_models() -> list[Model]:
    s2, after2 = section2_absolute()
    s5, after5 = section5_statid()
    s67, after7 = section6_7_cluster(after5)
    models = [
        *s2, *section3_main(after2), *section4a_berlin(), *section4b_traffic(), *s5, *s67,
        *section8_heterogeneity(after7), *section9_interactions(), *section10_pollutants(),
        *section11_dropdays(),
    ]
    return models

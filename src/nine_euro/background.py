"""Background stations: the analysis pre-specified in docs/background_prespec.md (commit 9cd608f).

Part A separates the two archived background-station estimates (Table 2 column 9 and Table A.2
column 5) with a cumulative path G0-G4 and three one-at-a-time variants. Part B compares traffic
and background stations on pollutants measured at both (triple differences DDD-S and DDD-F, and
a 2019 placebo). The data checks quoted in the plan are reproduced by `checks()`.

Usage (from the repository root, with src/ on the Python path):
    python -m nine_euro.background    # writes results/background_estimates.csv and _checks.csv
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy import stats

from . import PACKAGE, RESULTS, hdfe
from .specs import WEATHER, air, f32, fuel_slopes, stata_log

TYPE = "typeofstation"           # 3 = traffic, 1 = background
OUTCOMES = {"log NO2": "lnno2day", "log PM10": "lnpm10day", "log PM2.5": "lnpm25day", "log index": "aqi"}
PRIMARY = ("DDD-S", "log NO2")


# --- Samples ---------------------------------------------------------------------------------

def base_sample(years=(2018, 2019, 2022)) -> pd.DataFrame:
    """Tables.do lines 884-903: May-June, no school holidays, both station types.

    `aqi` becomes the authors' log index: log(aqi) at traffic and log(aqiback) at background
    stations, stored as float as in Stata.
    """
    df = air()
    df = df.loc[(df.ferien == 0) & df.month.isin([5, 6]) & df.year.isin(years)].copy()
    df["meanfuel"] = f32(df.meanfuel * 100)
    df["aqi"] = f32(stata_log(df.aqi))
    df.loc[df[TYPE] == 1, "aqi"] = f32(stata_log(df.aqiback))
    df["traffic"] = (df[TYPE] == 3).astype(float)
    df["background"] = (df[TYPE] == 1).astype(float)
    df["june"] = (df.month == 6).astype(float)
    treated_year = 2022 if 2022 in years else 2019
    df["treat"] = ((df.year == treated_year) & (df.month == 6)).astype(float)
    df["treat_t"] = df.treat * df.traffic
    df["treat_b"] = df.treat * df.background
    df["bg_june"] = df.background * df.june
    df["bg_year"] = df.background * (df.year == treated_year)
    return df


def covariates(df: pd.DataFrame) -> list[str]:
    """The authors' covariates: public holidays, weather in levels and squares, fuel by year."""
    return ["feiertag", *WEATHER, *fuel_slopes(df)]


def by_type(df: pd.DataFrame, names: list[str]) -> tuple[list[str], list[str]]:
    t, b = [], []
    for c in names:
        df[c + "_t"] = df[c] * df.traffic
        df[c + "_b"] = df[c] * df.background
        t.append(c + "_t")
        b.append(c + "_b")
    return t, b


# --- Model definitions -----------------------------------------------------------------------

FE_COMMON = [("statid",), ("year", "bl"), ("month", "bl"), ("dow",)]
FE_TYPE_TIME = [("statid",), (TYPE, "year", "bl"), (TYPE, "month", "bl"), ("dow",)]
FE_TYPE_DOW = [("statid",), ("year", "bl"), ("month", "bl"), (TYPE, "dow")]
FE_FULL = [("statid",), (TYPE, "year", "bl"), (TYPE, "month", "bl"), (TYPE, "dow")]
FE_STATE_DAY = [("statid",), ("bl", "year", "month", "day"), (TYPE, "bl", "year"), (TYPE, "bl", "month"),
                (TYPE, "dow")]


@dataclass
class Spec:
    part: str
    model: str
    outcome: str                 # label in OUTCOMES
    fes: list
    typed_covariates: bool       # covariate slopes specific to the station type
    two_way: bool                # add background x June and background x treated year
    state_day: bool = False      # DDD-S: only the traffic-minus-background difference is identified
    placebo: bool = False


def part_a() -> list[Spec]:
    y = "log index"
    return [
        Spec("A", "G0", y, FE_COMMON, False, False),
        Spec("A", "G1", y, FE_COMMON, False, True),
        Spec("A", "G2", y, FE_TYPE_TIME, False, True),
        Spec("A", "G3", y, FE_FULL, False, True),
        Spec("A", "G4", y, FE_FULL, True, True),
        Spec("A", "G1-fe", y, FE_TYPE_TIME, False, True),
        Spec("A", "G1-dow", y, FE_TYPE_DOW, False, True),
        Spec("A", "G1-cov", y, FE_COMMON, True, True),
    ]


def part_b() -> list[Spec]:
    out = []
    for y in OUTCOMES:
        out.append(Spec("B", "DDD-S", y, FE_STATE_DAY, True, False, state_day=True))
        out.append(Spec("B", "DDD-F", y, FE_FULL, True, False))
        out.append(Spec("B", "placebo", y, FE_STATE_DAY, True, False, state_day=True, placebo=True))
    return out


# --- Estimation ------------------------------------------------------------------------------

def design(spec: Spec) -> tuple[pd.DataFrame, str, list[str]]:
    """Sample, outcome and regressors of a model."""
    df = base_sample((2018, 2019) if spec.placebo else (2018, 2019, 2022))
    cov = covariates(df)
    if spec.typed_covariates:
        cov_t, cov_b = by_type(df, cov)
        cov = [*cov_t, *cov_b]
        if spec.state_day:                     # public holidays are state-day: only the difference
            cov.remove("feiertag_b")
    if spec.state_day:
        x = ["treat_t", *cov]
    else:
        x = ["treat_t", "treat_b", *(["bg_june", "bg_year"] if spec.two_way else []), *cov]
    return df, OUTCOMES[spec.outcome], x


def estimate(spec: Spec) -> list[dict]:
    df, y, x = design(spec)
    f = hdfe.fit(df, y, x, spec.fes, "kreis", keep_sample=True)
    if "treat_t" not in f.coef or (not spec.state_day and "treat_b" not in f.coef):
        raise RuntimeError(f"{spec.model} {spec.outcome}: treatment omitted ({f.omitted})")

    quantities = {}
    if spec.state_day:
        quantities["difference"] = (f.coef["treat_t"], f.vcov.loc["treat_t", "treat_t"])
    else:
        v = f.vcov
        quantities["traffic"] = (f.coef["treat_t"], v.loc["treat_t", "treat_t"])
        quantities["background"] = (f.coef["treat_b"], v.loc["treat_b", "treat_b"])
        quantities["difference"] = (f.coef["treat_t"] - f.coef["treat_b"],
                                    v.loc["treat_t", "treat_t"] + v.loc["treat_b", "treat_b"]
                                    - 2 * v.loc["treat_t", "treat_b"])
    crit = stats.t.ppf(0.975, f.n_clusters - 1)          # reghdfe: t with G - 1 df when clustered
    s = f.sample
    rows = []
    for q, (b, var) in quantities.items():
        se = float(np.sqrt(var))
        rows.append(dict(
            part=spec.part, model=spec.model, outcome=spec.outcome, quantity=q, estimate=b,
            std_error=se, ci_low=b - crit * se, ci_high=b + crit * se, nobs=f.nobs,
            n_clusters=f.n_clusters, traffic_stations=s.loc[s.traffic == 1, "statid"].nunique(),
            background_stations=s.loc[s.background == 1, "statid"].nunique(),
            primary=(spec.model, spec.outcome) == PRIMARY and q == "difference",
            omitted=" ".join(f.omitted),
        ))
    return rows


def run() -> pd.DataFrame:
    return pd.DataFrame([row for spec in [*part_a(), *part_b()] for row in estimate(spec)])


# --- Data checks quoted in the plan ----------------------------------------------------------

def checks() -> pd.DataFrame:
    cols = ["statid", "year", "month", TYPE, "ferien", "aqi", "aqiback", "max_aqi", "max_aqiback",
            "nmaxno2", "nmaxpm10", "nmaxpm25", "nmaxo3", "lnno2day", "lnpm10day", "lnpm25day", "lno3day"]
    d = pd.read_stata(PACKAGE / "dta" / "air_pollution.dta", columns=cols, convert_categoricals=False)
    num = [c for c in cols if d[c].dtype == np.float32]
    d[num] = d[num].astype(np.float64)
    rows = []
    subs = {3: ("traffic", "aqi", "max_aqi", ["nmaxno2", "nmaxpm10", "nmaxpm25"]),
            1: ("background", "aqiback", "max_aqiback", ["nmaxno2", "nmaxpm10", "nmaxpm25", "nmaxo3"])}
    for code, (name, index, argmax, parts) in subs.items():
        s = d.loc[(d[TYPE] == code) & d[index].notna()]
        rebuilt = np.minimum(s[parts].max(axis=1), 100)
        has_part = s[parts].notna().any(axis=1)
        rows.append(dict(check="index equals min(100, max of sub-indices)", station_type=name,
                         value=float(np.isclose(s.loc[has_part, index], rebuilt[has_part]).mean()),
                         n=int(has_part.sum())))
        mj = s.loc[s.month.isin([5, 6])]
        for pollutant, share in mj[argmax].value_counts(normalize=True).items():
            if pollutant:
                rows.append(dict(check=f"share of May-June days set by {pollutant[4:]}", station_type=name,
                                 value=float(share), n=len(mj)))
    a = d.loc[d.month.isin([5, 6]) & (d.ferien == 0) & d.year.isin([2018, 2019, 2022])]
    for code, name in [(3, "traffic"), (1, "background")]:
        x = a.loc[a[TYPE] == code]
        for c in ["lnno2day", "lnpm10day", "lnpm25day", "lno3day"]:
            rows.append(dict(check=f"non-missing {c}, May-June, no school holidays", station_type=name,
                             value=float(x[c].notna().sum()), n=len(x)))
    return pd.DataFrame(rows)


def main() -> None:
    RESULTS.mkdir(exist_ok=True)
    c = checks()
    c.to_csv(RESULTS / "background_checks.csv", index=False, float_format="%.12g")
    est = run()
    est.to_csv(RESULTS / "background_estimates.csv", index=False, float_format="%.12g")
    pd.set_option("display.width", 200)
    print(c.to_string(index=False, float_format=lambda v: f"{v:.4f}"))
    show = ["part", "model", "outcome", "quantity", "estimate", "std_error", "ci_low", "ci_high", "nobs",
            "traffic_stations", "background_stations"]
    print(est[show].to_string(index=False, float_format=lambda v: f"{v:.4f}"))


if __name__ == "__main__":
    main()

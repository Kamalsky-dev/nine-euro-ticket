"""Bridge from the working-paper specification to the journal specification.

Working paper: Gohl and Schrauth (2022), CEPA Discussion Paper 50, Table 1 column 4.
Journal package: Table 1 column 1 (main_day.tex). Six regressions, all reported in docs/wp_vs_jue.md:

W3 working-paper Table 1 column 3: station, year and day-of-week fixed effects, a June dummy and
   fuel prices, no other covariates (a check on how close the distributed data are);
A  working-paper specification: station, year and day-of-week fixed effects, a June dummy,
   school-holiday days kept, with indicators for weekends, public holidays and school holidays;
A2 A without the school-holiday indicator (the paper's covariate list is ambiguous on this);
B  A without school-holiday days;
C  A with state-by-year and state-by-month fixed effects in place of the year fixed effects
   (the June dummy is then absorbed);
D  both changes, which is the journal specification.

All six use traffic stations in May and June of 2018, 2019 and 2022, log AQI, weather in levels
and squares, year-specific fuel-price slopes, and district-clustered SEs. The distributed data are
not exactly the working paper's data, so A approximates the working paper's estimate.

Usage (from the repository root, with src/ on the Python path):
    python -m nine_euro.wp_bridge      # writes results/wp_bridge.csv
"""
from __future__ import annotations

import pandas as pd

from . import RESULTS, hdfe
from .specs import FE_MAIN, WEATHER, air, f32, fuel_slopes, months, stata_log

FE_WP = [("statid",), ("year",), ("dow",)]

COVARIATES = ["weekend", "feiertag", "ferien", *WEATHER]

STEPS = [  # step, description, drop school-holiday days, fixed effects, covariates
    ("W3", "working-paper Table 1 column 3", False, FE_WP, []),
    ("A", "working-paper specification (Table 1 column 4)", False, FE_WP, COVARIATES),
    ("A2", "A without the school-holiday indicator", False, FE_WP, [c for c in COVARIATES if c != "ferien"]),
    ("B", "A without school-holiday days", True, FE_WP, COVARIATES),
    ("C", "A with state-by-year and state-by-month fixed effects", False, FE_MAIN, COVARIATES),
    ("D", "B and C combined: journal specification", True, FE_MAIN, COVARIATES),
]


def sample(drop_school_holidays: bool) -> pd.DataFrame:
    df = months(air(), 5, 6)
    df = df.loc[df.typeofstation == 3].copy()
    if drop_school_holidays:
        df = df.loc[df.ferien != 1].copy()
    df["meanfuel"] = f32(df.meanfuel * 100)
    df["aqi"] = f32(stata_log(df.aqi))
    df["june"] = (df.month == 6).astype(float)
    df["inter"] = ((df.year == 2022) & (df.month == 6)).astype(float)
    return df


def run() -> pd.DataFrame:
    rows = []
    for step, label, drop, fes, covariates in STEPS:
        df = sample(drop)
        x = ["inter", "june", *covariates, *fuel_slopes(df)]
        f = hdfe.fit(df, "aqi", x, fes, "kreis")
        rows.append(dict(step=step, specification=label, estimate=f.coef["inter"],
                         std_error=f.se["inter"], nobs=f.nobs, n_clusters=f.n_clusters,
                         omitted=" ".join(f.omitted)))
    return pd.DataFrame(rows)


def main() -> None:
    out = run()
    RESULTS.mkdir(exist_ok=True)
    out.to_csv(RESULTS / "wp_bridge.csv", index=False, float_format="%.12g")
    print(out.to_string(index=False, float_format=lambda v: f"{v:.4f}"))


if __name__ == "__main__":
    main()

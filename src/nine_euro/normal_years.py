"""2022 next to years without a ticket: the analysis planned in docs/normal_years_plan.md (0b88e25, amended 7c74750).

Inputs: daily pollution from the EEA (eea.py), weather from DWD by the rule that reproduced the archive, school
holidays from the KMK calendars, public holidays computed from Easter, and national fuel prices from the
European Commission's Weekly Oil Bulletin (for A-fuel only).

Comparison A: the authors' design with every year from 2007 to 2019 as the treatment year and the two years
before it as reference years; for 2022 the reference years are 2018 and 2019. No fuel prices.
A-fuel: the same with one fuel-price slope per year.
Comparison B: one weather-adjusted May-to-June change per year.
S1-S4: sensitivity checks for the log index in comparison A.
Not in the plan, added after the results were known: the traffic-minus-background comparison with fuel prices,
and its reconciliation with the archive-based estimate in docs/background_stations.md (`reconcile`).

Details the plan leaves open, fixed before any estimate was computed:
- the plan's minimum of 30 traffic stations counts the stations in the estimation sample of a model. In
  comparison B, which pools all years, it is applied to each year;
- S3 uses the coverage rule of the specification curve (at least 75% of the eligible days in every year used);
- the trend check in B extrapolates a line fitted to the normal years; its interval is the usual prediction
  interval, with (number of normal years - 2) degrees of freedom;
- a station's daily NO2 profile, used for the AirBase clock, is taken over May and June;
- outcomes and weather are stored in single precision, as in the authors' files.

Usage (from the repository root, with src/ on the Python path):
    python -m nine_euro.normal_years --inputs    # input checks only
    python -m nine_euro.normal_years             # everything; writes results/normal_years_*.csv
"""
from __future__ import annotations

import argparse
import hashlib
import os
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

import numpy as np
import pandas as pd
from scipy import stats

from . import RESULTS, background, eea, hdfe, rebuild, robustness as rb, school_holidays, weather
from .normal_years_download import RAW
from .specs import FE_MAIN, WEATHER, air, f32, stata_log

NORMAL = tuple(range(2005, 2020))
TREATED = (*range(2007, 2020), 2022)
MIN_STATIONS = 30
TYPE = background.TYPE
OUTCOMES = {"log index": "y_index", "log NO2": "y_no2", "log PM10": "y_pm10", "log PM2.5": "y_pm25"}
DIFFERENCE = "log NO2, traffic minus background"
CORPUS_CHRISTI = (5, 6, 7, 8, 9, 10, 14, 16)      # states where the archive marks it
WHIT_SUNDAY = (12,)
WORKERS = 8
UNPLANNED = "not planned: A-fuel for the difference"


# --- calendar --------------------------------------------------------------------------------

def easter(year: int) -> pd.Timestamp:
    """Easter Sunday, Gregorian calendar (Meeus, Jones and Butcher)."""
    a, b, c = year % 19, year // 100, year % 100
    d, e = b // 4, b % 4
    g = (b - (b + 8) // 25 + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    k = (32 + 2 * e + 2 * (c // 4) - h - c % 4) % 7
    m = (a + 11 * h + 22 * k) // 451
    return pd.Timestamp(year, (h + k - 7 * m + 114) // 31, (h + k - 7 * m + 114) % 31 + 1)


def public_holidays(year: int, state: int) -> set[pd.Timestamp]:
    """Public holidays in May and June, with the archive's state rules."""
    e = easter(year)
    after = [39, 50] + ([49] if state in WHIT_SUNDAY else []) + ([60] if state in CORPUS_CHRISTI else [])
    return {pd.Timestamp(year, 5, 1)} | {e + pd.Timedelta(days=k) for k in after}


# --- fuel prices -----------------------------------------------------------------------------

@lru_cache(maxsize=1)
def bulletin() -> pd.Series:
    """Weekly German pump price in cents per litre: two thirds Euro-super 95, one third diesel."""
    x = pd.read_excel(RAW / "oil" / "weekly_oil_bulletin_history.xlsx", sheet_name="Prices with taxes", header=None)
    name = x.iloc[0].astype(str)
    petrol, diesel = (x.columns[name == f"DE_price_with_tax_{k}"][0] for k in ("euro95", "diesel"))
    date = pd.to_datetime(x[0].iloc[3:], errors="coerce", format="%Y-%m-%d %H:%M:%S")
    d = pd.DataFrame({"date": date, "petrol": pd.to_numeric(x[petrol].iloc[3:], errors="coerce"),
                      "diesel": pd.to_numeric(x[diesel].iloc[3:], errors="coerce")}).dropna()
    price = ((2 * d.petrol + d.diesel) / 3 / 10).set_axis(d.date).sort_index()       # euros per 1,000 l to cents per l
    if price.index.duplicated().any() or not (price.index.dayofweek == 0).all():
        raise ValueError("unexpected dates in the Bulletin")
    return price


def daily_price(rule: str) -> pd.Series:
    """National price on every day: that of the latest Monday, or a straight line between Mondays."""
    p = bulletin()
    days = pd.date_range(p.index[0], p.index[-1])
    p = p.reindex(days)
    return p.ffill() if rule == "latest Monday" else p.interpolate("time")


def price_rules() -> tuple[pd.DataFrame, str]:
    """Within-year correlation of each rule with the archive's daily national mean, May and June."""
    a = air()
    a = a[a.month.isin([5, 6])]
    archive = (a.assign(date=pd.to_datetime(a.date)).groupby("date").meanfuel.mean() * 100).dropna()
    within = lambda s: s - s.groupby(s.index.year).transform("mean")  # noqa: E731
    rows = []
    for rule in ("latest Monday", "straight line"):
        p = daily_price(rule).loc[archive.index]
        rows.append(dict(rule=rule, correlation=float(np.corrcoef(within(p), within(archive))[0, 1]),
                         mean_difference=float((p - archive).mean()), days=len(archive)))
    t = pd.DataFrame(rows)
    best = t.rule[t.correlation.idxmax()]
    t["chosen"] = t.rule == best
    return t, best


def price_check(rule: str) -> pd.DataFrame:
    """The headline model on the archive, with the authors' district prices and with the Bulletin's price."""
    frames = {"archived": rb.frame("archived")}
    rows = []
    for outcome, y in rb.OUTCOMES.items():
        d, x, fes = rb.design(frames, outcome, rb.AUTHORS)
        for source in ("authors, by district and day", "Bulletin, national"):
            if source.startswith("Bulletin"):
                price = daily_price(rule).reindex(d.date).to_numpy()
                for year in d.year.unique():
                    d[f"fuel_{year}"] = f32(pd.Series(price, index=d.index)) * (d.year == year)
            f = hdfe.fit(d, y, x, fes, "kreis")
            rows.append(dict(outcome=outcome, price=source, **rb.interval(f.coef["treat"], f.se["treat"], f.n_clusters),
                             slope_2022=f.coef["fuel_2022"], nobs=f.nobs))
    t = pd.DataFrame(rows)
    t["shift"] = t.estimate - t.groupby("outcome").estimate.transform("first")
    return t


# --- data ------------------------------------------------------------------------------------

def _weather(year: int) -> pd.DataFrame:
    c = pd.read_csv(RESULTS / "weather_candidates.csv")
    chosen = {r.variable: weather.Definition(r.day, r.window, r.network) for r in c[c.selected].itertuples()}
    w = weather.weather_panel(chosen, windows=((year,),), history=True)
    return w[w.date.dt.month.isin([5, 6])]


def weather_history() -> pd.DataFrame:
    """The six weather terms in May and June of every year, matched within each year as in the archive."""
    c = (RESULTS / "weather_candidates.csv").read_bytes()
    parts = [hashlib.sha256(c).hexdigest(), *weather.dwd_files(True).sha256, *map(str, eea.YEARS)]
    cache = rebuild.DERIVED / f"weather_history_{hashlib.sha256(''.join(parts).encode()).hexdigest()[:16]}.pkl"
    if cache.exists():
        return pd.read_pickle(cache)
    weather.dwd_values(True)                                  # build the shared cache once
    with ProcessPoolExecutor(4) as pool:
        out = pd.concat(pool.map(_weather, eea.YEARS), ignore_index=True)
    out.to_pickle(cache)
    return out


def frame(offsets: dict[str, int], rule: str) -> pd.DataFrame:
    """All station-days in May and June, 2005-2019 and 2022, school holidays included."""
    a = air().sort_values("statid")
    station = a.groupby("statid")[["kreis", "bl", TYPE]].first().reset_index()
    p = eea.panel(offsets)
    p = p[p.date.dt.month.isin([5, 6])]
    d = p.merge(station, on="statid").merge(weather_history(), on=["statid", "date"], how="left")
    d["year"], d["month"], d["day"], d["dow"] = d.date.dt.year, d.date.dt.month, d.date.dt.day, d.date.dt.dayofweek
    for y, v in {"y_index": "aqi", "y_index_no_pm25": "aqi_no_pm25", "y_no2": "no2day", "y_pm10": "pm10day",
                 "y_pm25": "pm25day"}.items():
        d[y] = f32(stata_log(f32(d[v])))
    free = school_holidays.days()
    public = {(b, t) for y in eea.YEARS for b in range(1, 17) for t in public_holidays(y, b)}
    keys = list(zip(d.bl.astype(int), d.date))
    d["ferien"] = [float(k in free) for k in keys]
    d["feiertag"] = [float(k in public) for k in keys]
    d["price"] = f32(daily_price(rule).reindex(d.date).set_axis(d.index))
    return d.sort_values(["statid", "date"]).reset_index(drop=True)


# --- input checks (2-4) ------------------------------------------------------------------------

def value_checks(offsets: dict[str, int]) -> pd.DataFrame:
    """Checks 2 and 3: share of station-days within 0.5 ug/m3 of the archive, and in 2022 of UBA's current data."""
    rows = []
    for pollutant, p in eea.POLLUTANTS.items():
        values = eea.daily(pollutant, "verified", offsets["verified"])
        for variable in (f"{p}day", f"max{p}"):
            for years in ((2018, 2019), (2022,)):
                m = eea.match(pollutant, variable, years, values)
                both = m[m.absdiff.notna()]
                rows.append(dict(compared_with="archive", variable=variable, years="-".join(map(str, years)), **rebuild.summarise(m),
                                 share_where_both=float(both.match.mean())))
        uba = rebuild.candidate_values(p, "day")[("5-19", "cet", "any")]
        year = values[values.date.dt.year == 2022][["uba_code", "date", f"{p}day"]]
        year = year[year.uba_code.isin(eea.requested(pollutant).uba_code)]
        both = year.dropna().merge(uba, on=["uba_code", "date"])
        gap = (both[f"{p}day"] - both.value).abs()
        rows.append(dict(compared_with="UBA, current", variable=f"{p}day", years="2022", station_days=len(both),
                         matched=int((gap <= rebuild.TOLERANCE).sum()), median_absdiff=float(gap.median()),
                         share_where_both=float((gap <= rebuild.TOLERANCE).mean())))
    return pd.DataFrame(rows)


def holiday_checks() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Check 4: state-days on which the archive's holiday indicators differ from the ones used here."""
    a = air()
    a = a[a.month.isin([5, 6])].drop_duplicates(["bl", "date"])[["date", "bl", "ferien", "feiertag"]]
    a = a.assign(date=pd.to_datetime(a.date), bl=a.bl.astype(int))
    free = school_holidays.days()
    a["kmk"] = [int((b, t) in free) for b, t in zip(a.bl, a.date)]
    a["computed"] = [int(t in public_holidays(t.year, b)) for b, t in zip(a.bl, a.date)]
    school = a[a.kmk != a.ferien]
    summary = pd.DataFrame([
        dict(indicator="public holidays", state_days=len(a), differ=int((a.computed != a.feiertag).sum())),
        dict(indicator="school holidays", state_days=len(a), differ=len(school),
             only_archive=int((school.ferien == 1).sum()), only_kmk=int((school.kmk == 1).sum()))])
    listing = school.sort_values(["bl", "date"])[["bl", "date", "ferien", "kmk"]].rename(columns={"ferien": "archive"})
    return summary, listing.reset_index(drop=True)


def coverage(d: pd.DataFrame) -> pd.DataFrame:
    """Stations with a usable value outside school holidays, by year."""
    t = d[(d.ferien == 0) & d[WEATHER].notna().all(axis=1)]
    out = {}
    for name, y in OUTCOMES.items():
        g = t[t[y].notna() & (t[TYPE] == 3)].groupby("year")
        out[f"{name}, traffic stations"] = g.statid.nunique()
        out[f"{name}, station-days"] = g.size()
    out["log NO2, background stations"] = t[t.y_no2.notna() & (t[TYPE] == 1)].groupby("year").statid.nunique()
    return pd.DataFrame(out).fillna(0).astype(int).reset_index()


# --- comparison A ------------------------------------------------------------------------------

_FRAME: list[pd.DataFrame] = []


def _init(d) -> None:
    _FRAME[:] = [d]


def references(year: int) -> tuple[int, ...]:
    return (2018, 2019) if year == 2022 else (year - 2, year - 1)


def design(d: pd.DataFrame, y: str, year: int, years: tuple[int, ...], fuel: bool = False, holidays: str = "dropped",
           balanced: bool = False, difference: bool = False) -> tuple[pd.DataFrame, list[str], list]:
    """Sample, regressors and fixed effects with `year` as the treatment year and `years` as reference years."""
    used = (*years, year)
    d = d[d.year.isin(used)]
    if not difference:
        d = d[d[TYPE] == 3]
    if holidays == "dropped":
        d = d[d.ferien != 1]
    if balanced:
        d = rb.balanced(d, y, used)
    d = d.dropna(subset=[y, "kreis", *WEATHER, *(["price"] if fuel else [])]).copy()
    d["treat"] = ((d.year == year) & (d.month == 6)).astype(float)
    x = ["feiertag", *WEATHER, *(["ferien"] if holidays == "kept" else [])]
    if fuel:
        for v in used:
            d[f"fuel_{v}"] = d.price * (d.year == v)
            x.append(f"fuel_{v}")
    if not difference:
        return d, ["treat", *x], FE_MAIN
    d["traffic"], d["background"] = (d[TYPE] == 3).astype(float), (d[TYPE] == 1).astype(float)
    d["treat"] *= d.traffic
    t, b = background.by_type(d, x)
    return d, ["treat", *t, *[v for v in b if v != "feiertag_b"]], background.FE_STATE_DAY


def specifications() -> list[dict]:
    index = dict(outcome="log index", y="y_index")
    out = [dict(comparison="A", outcome=o, y=y) for o, y in OUTCOMES.items()]
    out.append(dict(comparison="A", outcome=DIFFERENCE, y="y_no2", difference=True))
    out += [dict(comparison="A-fuel", outcome=o, y=y, fuel=True) for o, y in OUTCOMES.items()]
    out += [dict(comparison="S1 index without PM2.5", outcome="log index", y="y_index_no_pm25"),
            dict(comparison="S2 school holidays kept", **index, holidays="kept"),
            dict(comparison="S3 stations with 75% coverage", **index, balanced=True),
            dict(comparison="S4 all other normal years", **index, all_years=True),
            dict(comparison=UNPLANNED, outcome=DIFFERENCE, y="y_no2", difference=True, fuel=True)]
    return out


def estimate(task: tuple[dict, int]) -> dict:
    s, year = task
    options = {k: v for k, v in s.items() if k not in ("comparison", "outcome", "y", "all_years")}
    years = tuple(v for v in NORMAL if v != year) if s.get("all_years") else references(year)
    row = dict(comparison=s["comparison"], outcome=s["outcome"], year=year, reference=f"{years[0]}-{years[-1]}")
    d, x, fes = design(_FRAME[0], s["y"], year, years, **options)
    if (d.month == 6).sum() == 0 or d.loc[d[TYPE] == 3, "statid"].nunique() < MIN_STATIONS or set(d.year) != {*years, year}:
        return row | dict(traffic_stations=d.loc[d[TYPE] == 3, "statid"].nunique(), included=False)
    f = hdfe.fit(d, s["y"], x, fes, "kreis", keep_sample=True)
    stations = f.sample.loc[f.sample[TYPE] == 3, "statid"].nunique()
    date = rb.clustered_se(d, s["y"], x, fes, ["date"])
    assert abs(date["estimate"] - f.coef["treat"]) < 1e-9
    return row | dict(traffic_stations=stations, included=stations >= MIN_STATIONS,
                      **rb.interval(f.coef["treat"], f.se["treat"], f.n_clusters), se_date=date["std_error"], nobs=f.nobs)


def compare_years(t: pd.DataFrame) -> pd.DataFrame:
    """2022 among all years, for each comparison and outcome (years with enough stations only)."""
    rows = []
    for (c, o), g in t[t.included].groupby(["comparison", "outcome"], sort=False):
        b = g.set_index("year").estimate
        normal, now = b.drop(2022), b[2022]
        lower = normal[normal <= now]
        rows.append(dict(
            comparison=c, outcome=o, estimate_2022=now, normal_years=len(normal), first_year=normal.index.min(),
            normal_mean=normal.mean(), normal_sd=normal.std(ddof=1), normal_lowest=normal.min(), normal_highest=normal.max(),
            rank_from_lowest=len(lower) + 1, p_two_sided=(b.abs() >= abs(now)).mean(), p_one_sided=(b <= now).mean(),
            years_at_least_as_low=" ".join(map(str, lower.index)),
            mean_se_district=g.std_error[g.year != 2022].mean(), mean_se_date=g.se_date[g.year != 2022].mean()))
    return pd.DataFrame(rows)


# --- comparison B ------------------------------------------------------------------------------

FE_SERIES = [("statid", "year"), ("bl", "month"), ("dow",)]


def series(task: tuple[str, str]) -> pd.DataFrame:
    """One May-to-June change per year, relative to the mean of the normal years."""
    outcome, y = task
    d = _FRAME[0]
    d = d[(d[TYPE] == 3) & (d.ferien != 1)].dropna(subset=[y, "kreis", *WEATHER]).copy()
    n = d.groupby("year").statid.nunique()
    years = sorted(n.index[n >= MIN_STATIONS])
    d = d[d.year.isin(years)]
    names = {v: f"june_{v}" for v in years[1:]}
    for v, name in names.items():
        d[name] = ((d.year == v) & (d.month == 6)).astype(float)
    f = hdfe.fit(d, y, [*names.values(), "feiertag", *WEATHER], FE_SERIES, "kreis")
    b = pd.Series({years[0]: 0.0} | {v: f.coef[name] for v, name in names.items()})
    b -= b[b.index != 2022].mean()
    return pd.DataFrame(dict(outcome=outcome, year=b.index, change=b.to_numpy(), traffic_stations=n[b.index].to_numpy()))


def deviation(g: pd.DataFrame, trend: bool) -> dict:
    """2022 against the normal years as draws from one normal distribution, with or without a linear trend."""
    n = g[g.year != 2022]
    x, y, k = n.year.to_numpy(float), n.change.to_numpy(), len(n)
    now = float(g.change[g.year == 2022].iloc[0])
    z = np.column_stack([np.ones(k), x - x.mean()]) if trend else np.ones((k, 1))
    beta = np.linalg.lstsq(z, y, rcond=None)[0]
    dof = k - z.shape[1]
    s = np.sqrt(((y - z @ beta) ** 2).sum() / dof)
    at = np.array([1.0, 2022 - x.mean()]) if trend else np.array([1.0])
    se = s * np.sqrt(1 + at @ np.linalg.inv(z.T @ z) @ at)
    gap, crit = now - at @ beta, stats.t.ppf(0.975, dof)
    return dict(outcome=g.outcome.iloc[0], trend_removed=trend, normal_years=k, first_year=int(x.min()), deviation_2022=gap,
                std_error=se, ci_low=gap - crit * se, ci_high=gap + crit * se, sd_normal=s,
                trend_per_year=float(beta[1]) if trend else np.nan)


# --- not in the plan ---------------------------------------------------------------------------

def reconcile() -> pd.DataFrame:
    """The archive-based DDD-S for log NO2 (docs/background_stations.md) with and without fuel prices."""
    spec = next(s for s in background.part_b() if (s.model, s.outcome) == background.PRIMARY)
    d, y, x = background.design(spec)
    d["fuel_t"] = d.meanfuel * d.traffic
    plain = [v for v in x if not v.startswith("fuel_")]
    rows = []
    for name, regressors in {"one slope per year and station type": x, "one slope for traffic stations, all years": [*plain, "fuel_t"],
                             "none": plain}.items():
        f = hdfe.fit(d, y, regressors, spec.fes, "kreis")
        rows.append(dict(fuel_prices=name, **rb.interval(f.coef["treat_t"], f.se["treat_t"], f.n_clusters), nobs=f.nobs))
    return pd.DataFrame(rows)


# --- run ---------------------------------------------------------------------------------------

def save(t: pd.DataFrame, name: str, show: bool = True) -> None:
    t.to_csv(RESULTS / f"normal_years_{name}.csv", index=False, float_format="%.8g", date_format="%Y-%m-%d", lineterminator="\n")
    if show:
        print(f"\n{name}\n{t.to_string(index=False, float_format=lambda v: f'{v:.4f}')}", flush=True)


def inputs() -> tuple[dict[str, int], str]:
    t, offsets = eea.offsets()
    save(t, "clock")
    save(value_checks(offsets), "values")
    summary, listing = holiday_checks()
    save(summary, "holidays")
    save(listing, "school_holiday_differences", show=False)
    t, rule = price_rules()
    save(t, "price_rules")
    save(price_check(rule), "price_check")
    return offsets, rule


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--inputs", action="store_true", help="input checks only, no estimates for other years")
    args = parser.parse_args()
    pd.set_option("display.width", 230)
    offsets, rule = inputs()
    d = frame(offsets, rule)
    save(coverage(d), "coverage")
    if args.inputs:
        return
    tasks = [(s, year) for s in specifications() for year in TREATED]
    with ProcessPoolExecutor(WORKERS, initializer=_init, initargs=(d,)) as pool:
        yearly = pool.map(estimate, tasks, chunksize=1)
        pooled = pool.map(series, OUTCOMES.items())
        t, b = pd.DataFrame(yearly), pd.concat(pooled, ignore_index=True)
    save(reconcile(), "reconcile")
    save(t, "estimates", show=False)
    save(compare_years(t), "summary")
    save(b, "series")
    save(pd.DataFrame([deviation(g, trend) for _, g in b.groupby("outcome", sort=False) for trend in (False, True)]), "series_summary")


if __name__ == "__main__":
    main()

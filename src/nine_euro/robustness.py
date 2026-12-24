"""Robustness of the headline estimate: Parts 1-3 of docs/prespecification.md (commit 0b88e25).

Part 1: specification curve (432 models for each of two outcomes).
Part 2: standard errors of the headline under other clusterings.
Part 3: leaving out states, the same station-days for every pollutant, and the week-by-week path.
Not in the plan: how the fuel-price control moves the estimate (`fuel_decomposition`, `fuel_by_week`).

Usage (from the repository root, with src/ on the Python path):
    python -m nine_euro.robustness    # writes results/robustness_*.csv
"""
from __future__ import annotations

import itertools
import os
from concurrent.futures import ProcessPoolExecutor

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

import numpy as np
import pandas as pd
from scipy import stats

from . import RESULTS, hdfe
from .specs import FE_MAIN, WEATHER, air, f32, stata_log

BASIC = ["temperature", "windspeed", "niederschlag"]
OUTCOMES = {"log index": "y_index", "log NO2": "y_no2"}
MIN_COVERAGE = 0.75
WORKERS = 6

CHOICES = {
    "fuel": ["by year", "common", "none"],
    "weather": ["quadratic", "flexible"],
    "holidays": ["dropped", "kept"],
    "fixed_effects": ["state-year, state-month", "year, month", "station-year, station-month"],
    "reference": ["2018 and 2019", "2018", "2019"],
    "stations": ["all", "balanced"],
    "data": ["archived", "rebuilt"],
}
AUTHORS = {k: v[0] for k, v in CHOICES.items()}
FIXED = {
    "state-year, state-month": FE_MAIN,
    "year, month": [("statid",), ("year",), ("month",), ("dow",)],
    "station-year, station-month": [("statid", "year"), ("statid", "month"), ("dow",)],
}
REFERENCE = {"2018 and 2019": (2018, 2019), "2018": (2018,), "2019": (2019,)}


# --- data ------------------------------------------------------------------------------------

def add_lags(d: pd.DataFrame, weather: pd.DataFrame, lags) -> pd.DataFrame:
    """Previous days' weather (temperature_1 is yesterday's temperature)."""
    for k in lags:
        lagged = weather[["statid", "date", *BASIC]].rename(columns={v: f"{v}_{k}" for v in BASIC})
        lagged["date"] = lagged.date + pd.Timedelta(days=k)
        d = d.merge(lagged, on=["statid", "date"], how="left")
    return d


def frame(data: str, lags=(1,)) -> pd.DataFrame:
    """Traffic stations, May and June of 2018, 2019 and 2022, school holidays included."""
    a = air()
    a = a.loc[a.typeofstation == 3].copy()
    a["date"] = pd.to_datetime(a.date)
    keep = ["statid", "date", "year", "month", "day", "dow", "bl", "kreis", "ferien", "feiertag", "meanfuel"]
    if data == "archived":
        weather = a[["statid", "date", *WEATHER]]
        a["y_index"], a["y_no2"] = f32(stata_log(a.aqi)), a.lnno2day
        a["y_pm10"], a["y_pm25"] = a.lnpm10day, a.lnpm25day
    else:
        from . import rebuild, weather as w
        selected = pd.read_csv(RESULTS / "rebuild_selected.csv")
        p = rebuild.panel({r.variable: (r.window, r.clock, r.completeness) for r in selected.itertuples()},
                          pd.read_csv(RESULTS / "rebuild_stations.csv"))
        index = rebuild.indices(p, grid_throughout=False)[["statid", "date", "aqi"]].rename(columns={"aqi": "rebuilt"})
        a = a.merge(index, on=["statid", "date"], how="left")
        a = a.merge(p[["statid", "date", "no2day"]].rename(columns={"no2day": "rebuilt_no2"}), on=["statid", "date"], how="left")
        a["y_index"], a["y_no2"] = f32(stata_log(f32(a.rebuilt))), f32(stata_log(f32(a.rebuilt_no2)))
        a["y_pm10"] = a["y_pm25"] = np.nan
        weather = rebuilt_weather()
    a = a[a.month.isin([5, 6])]
    d = a[keep + ["y_index", "y_no2", "y_pm10", "y_pm25"]].merge(weather, on=["statid", "date"], how="left")
    d = add_lags(d, weather, lags)
    d["meanfuel"] = f32(d.meanfuel * 100)
    d["treat"] = ((d.year == 2022) & (d.month == 6)).astype(float)
    d["feiertag"], d["ferien"] = d.feiertag.astype(float), d.ferien.astype(float)
    return d.sort_values(["statid", "date"]).reset_index(drop=True)


def rebuilt_weather() -> pd.DataFrame:
    from . import weather as w
    c = pd.read_csv(RESULTS / "weather_candidates.csv")
    c = c[c.selected]
    return w.weather_panel({r.variable: w.Definition(r.day, r.window, r.network) for r in c.itertuples()})


# --- model pieces ----------------------------------------------------------------------------

def bins(x: pd.Series, name: str) -> pd.DataFrame:
    """Ten equal-count bins; for precipitation: zero (or below) and quintiles of the positive values.
    The first bin is the reference."""
    if name == "niederschlag":
        wet = x > 0
        code = pd.Series(0, index=x.index)
        code[wet] = pd.qcut(x[wet], 5, labels=False, duplicates="drop") + 1
    else:
        code = pd.qcut(x, 10, labels=False, duplicates="drop")
    return pd.DataFrame({f"{name}_bin{b}": (code == b).astype(float) for b in sorted(code.unique())[1:]})


def balanced(d: pd.DataFrame, outcome: str, years) -> pd.DataFrame:
    """Stations with the outcome on at least 75% of the eligible days in every year used."""
    eligible = d.groupby(["bl", "year"]).date.nunique()
    seen = d[d[outcome].notna()].groupby(["statid", "bl", "year"]).size()
    share = seen / eligible.reindex(pd.MultiIndex.from_arrays(
        [seen.index.get_level_values(1), seen.index.get_level_values(2)])).to_numpy()
    good = (share >= MIN_COVERAGE).groupby(level=0).sum()
    return d[d.statid.isin(good.index[good == len(years)])]


def design(frames: dict[str, pd.DataFrame], outcome: str, c: dict) -> tuple[pd.DataFrame, list[str], list]:
    y = OUTCOMES[outcome]
    years = (*REFERENCE[c["reference"]], 2022)
    d = frames[c["data"]]
    d = d[d.year.isin(years)]
    if c["holidays"] == "dropped":
        d = d[d.ferien != 1]
    if c["stations"] == "balanced":
        d = balanced(d, y, years)
    x = ["treat", "feiertag"]
    if c["holidays"] == "kept":
        x.append("ferien")
    lagged = [f"{v}_1" for v in BASIC]
    needed = [y, "kreis", "bl", "feiertag", *WEATHER]
    if c["fuel"] != "none":
        needed.append("meanfuel")
    if c["weather"] == "flexible":
        needed += lagged
    d = d.dropna(subset=needed).copy()
    if c["fuel"] == "by year":
        for year in years:
            d[f"fuel_{year}"] = d.meanfuel * (d.year == year)
            x.append(f"fuel_{year}")
    elif c["fuel"] == "common":
        x.append("meanfuel")
    if c["weather"] == "quadratic":
        x += WEATHER
    else:
        for v in BASIC:
            b = bins(d[v], v)
            d = d.join(b)
            x += list(b.columns)
        for v in lagged:
            d[f"{v}_sq"] = d[v] ** 2
            x += [v, f"{v}_sq"]
    return d, x, FIXED[c["fixed_effects"]]


def interval(b: float, se: float, clusters: int) -> dict:
    t = stats.t.ppf(0.975, clusters - 1)
    return dict(estimate=b, std_error=se, ci_low=b - t * se, ci_high=b + t * se)


# --- Part 1 ----------------------------------------------------------------------------------

_FRAMES: dict[str, pd.DataFrame] = {}


def _init(frames) -> None:
    _FRAMES.update(frames)


def curve_model(task: tuple[str, dict]) -> dict:
    outcome, c = task
    d, x, fes = design(_FRAMES, outcome, c)
    f = hdfe.fit(d, OUTCOMES[outcome], x, fes, "kreis")
    return dict(outcome=outcome, **c, **interval(f.coef["treat"], f.se["treat"], f.n_clusters),
                nobs=f.nobs, n_clusters=f.n_clusters, authors=c == AUTHORS)


def tasks() -> list[tuple[str, dict]]:
    return [(o, dict(zip(CHOICES, combo))) for o in OUTCOMES for combo in itertools.product(*CHOICES.values())]


def curve(frames: dict[str, pd.DataFrame]) -> pd.DataFrame:
    with ProcessPoolExecutor(WORKERS, initializer=_init, initargs=(frames,)) as pool:
        return pd.DataFrame(pool.map(curve_model, tasks(), chunksize=12))


def curve_summary(t: pd.DataFrame) -> pd.DataFrame:
    """Whole set and, for every option of every choice, the models that use it."""
    rows = []
    for outcome, g in t.groupby("outcome", sort=False):
        sets = [("all", "all", g)] + [(k, v, g[g[k] == v]) for k, options in CHOICES.items() for v in options]
        for choice, option, s in sets:
            rows.append(dict(outcome=outcome, choice=choice, option=option, models=len(s), median=s.estimate.median(),
                             lowest=s.estimate.min(), highest=s.estimate.max(), share_negative=(s.estimate < 0).mean(),
                             share_ci_below_zero=(s.ci_high < 0).mean(), share_ci_above_zero=(s.ci_low > 0).mean()))
    return pd.DataFrame(rows)


# --- Part 2 ----------------------------------------------------------------------------------

CLUSTERINGS = {
    "district (authors)": ["kreis"], "state": ["bl"], "date": ["date"], "calendar week": ["week"],
    "district and date": ["kreis", "date"], "district and calendar week": ["kreis", "week"],
}


def clustered_se(d: pd.DataFrame, y: str, x: list[str], fes: list, clusters: list[str], term: str = "treat") -> dict:
    """CR1 standard error of one coefficient with one- or two-way clustering (Cameron, Gelbach and
    Miller 2011): V = V1 + V2 - V12, each with its own G/(G-1), all with (N-1)/(N-K). Fixed effects
    nested in a cluster variable do not count towards K, as in reghdfe."""
    d = d.dropna(subset=[y, *x, *clusters]).copy()
    d = hdfe.drop_singletons(d, fes)
    groups = [hdfe.group_ids(d, fe) for fe in fes]
    a = hdfe.demean(d[[y, *x]].to_numpy(float), groups)
    kept = hdfe.keep_independent(d[x].to_numpy(float), a[:, 1:], x)
    names, z = [x[j] for j in kept], a[:, 1:][:, kept]
    inverse = np.linalg.inv(z.T @ z)
    beta = inverse @ (z.T @ a[:, 0])
    scores = z * (a[:, 0] - z @ beta)[:, None]
    ids = [pd.factorize(d[c])[0] for c in clusters]
    count = [g for g in groups if not any(hdfe.nested(g, i) for i in ids)]
    k = len(names) + max(hdfe.absorbed_dof(count), int(len(count) < len(groups)))
    sets = [(1, i) for i in ids]
    if len(ids) == 2:
        sets.append((-1, pd.factorize(pd.Series(list(zip(*ids))))[0]))
    meat = np.zeros((len(names), len(names)))
    for sign, i in sets:
        g = i.max() + 1
        s = np.zeros((g, len(names)))
        np.add.at(s, i, scores)
        meat += sign * g / (g - 1) * (s.T @ s)
    j = names.index(term)
    n = len(d)
    variance = (inverse @ meat @ inverse)[j, j] * (n - 1) / (n - k)
    smallest = min(i.max() + 1 for i in ids)
    treated = min(d.loc[d.treat == 1, c].nunique() for c in clusters)
    return dict(**interval(beta[j], np.sqrt(variance), smallest), nobs=n, smallest_cluster_count=smallest,
                fewest_treated_clusters=treated)


def with_week(d: pd.DataFrame) -> pd.DataFrame:
    iso = d.date.dt.isocalendar()
    return d.assign(week=iso.year.astype(int) * 100 + iso.week.astype(int))


def clusterings(frames) -> pd.DataFrame:
    rows = []
    for outcome, y in OUTCOMES.items():
        d, x, fes = design(frames, outcome, AUTHORS)
        d = with_week(d)
        for name, clusters in CLUSTERINGS.items():
            rows.append(dict(outcome=outcome, clustering=name, **clustered_se(d, y, x, fes, clusters)))
    return pd.DataFrame(rows)


# --- Part 3 ----------------------------------------------------------------------------------

def leave_one_state_out(frames) -> pd.DataFrame:
    rows = []
    d, x, fes = design(frames, "log index", AUTHORS)
    for state in sorted(d.bl.unique()):
        f = hdfe.fit(d[d.bl != state], "y_index", x, fes, "kreis")
        rows.append(dict(left_out=int(state), **interval(f.coef["treat"], f.se["treat"], f.n_clusters), nobs=f.nobs))
    return pd.DataFrame(rows)


def common_station_days(frames) -> pd.DataFrame:
    """Every outcome on the station-days on which NO2, PM10 and PM2.5 are all measured."""
    d, x, fes = design(frames, "log index", AUTHORS)
    d = d.dropna(subset=["y_no2", "y_pm10", "y_pm25"])
    rows = []
    for name, y in {"log index": "y_index", "log NO2": "y_no2", "log PM10": "y_pm10", "log PM2.5": "y_pm25"}.items():
        f = hdfe.fit(d, y, x, fes, "kreis", keep_sample=True)
        rows.append(dict(outcome=name, **interval(f.coef["treat"], f.se["treat"], f.n_clusters), nobs=f.nobs,
                         stations=f.sample.statid.nunique()))
    return pd.DataFrame(rows)


def block(date: pd.Series) -> pd.Series:
    """Seven-day blocks from 1 June: 0 is 1-7 June, -1 is 25-31 May; the short ends join their neighbours."""
    june = pd.to_datetime(date.dt.year.astype(str) + "-06-01")
    return ((date - june).dt.days // 7).clip(-4, 3)


BLOCK_LABEL = {-4: "1-10 May", -3: "11-17 May", -2: "18-24 May", -1: "25-31 May", 0: "1-7 June", 1: "8-14 June",
               2: "15-21 June", 3: "22-30 June"}


def weekly_path(frames) -> pd.DataFrame:
    rows = []
    for outcome, y in OUTCOMES.items():
        d, x, fes = design(frames, outcome, AUTHORS)
        d["block"] = block(d.date)
        terms = {b: f"block{b}" for b in BLOCK_LABEL if b != -1}
        for b, name in terms.items():
            d[name] = ((d.block == b) & (d.year == 2022)).astype(float)
        f = hdfe.fit(d, y, [*terms.values(), *[v for v in x if v != "treat"]], [*fes, ("block",)], "kreis")
        for b, label in BLOCK_LABEL.items():
            est = interval(f.coef[terms[b]], f.se[terms[b]], f.n_clusters) if b != -1 else dict(
                estimate=0.0, std_error=np.nan, ci_low=np.nan, ci_high=np.nan)
            days = d[(d.year == 2022) & (d.block == b)]
            rows.append(dict(outcome=outcome, block=b, days=label, **est, station_days_2022=len(days)))
    return pd.DataFrame(rows)


# --- not in the plan ----------------------------------------------------------------------------

def fuel_decomposition(frames) -> pd.DataFrame:
    """Why the estimate changes when fuel prices are left out (added after the results were known).

    With b the estimate that controls for prices and b0 the one that does not, on the same sample,
    b0 = b + sum over years of (slope of the year) x (coefficient of the treatment in a regression of
    that year's price term on all other regressors). This is the omitted-variable formula, term by term."""
    rows = []
    for outcome, y in OUTCOMES.items():
        d, x, fes = design(frames, outcome, AUTHORS)
        d = with_week(d)
        fuel = [v for v in x if v.startswith("fuel_")]
        rest = [v for v in x if v not in fuel]
        full, none = hdfe.fit(d, y, x, fes, "kreis"), hdfe.fit(d, y, rest, fes, "kreis")
        total = 0.0
        for v in fuel:
            shift = hdfe.fit(d, v, rest, fes, "kreis").coef["treat"]
            total += full.coef[v] * shift
            rows.append(dict(outcome=outcome, term=v, slope_per_cent=full.coef[v], se_district=full.se[v],
                             se_date=clustered_se(d, y, x, fes, ["date"], v)["std_error"],
                             price_shift_cents=shift, contribution=full.coef[v] * shift))
        assert abs(full.coef["treat"] + total - none.coef["treat"]) < 1e-8
        rows.append(dict(outcome=outcome, term="sum", contribution=total))
        rows.append(dict(outcome=outcome, term="with fuel prices", contribution=full.coef["treat"], se_district=full.se["treat"],
                         se_date=clustered_se(d, y, x, fes, ["date"])["std_error"]))
        rows.append(dict(outcome=outcome, term="without fuel prices", contribution=none.coef["treat"], se_district=none.se["treat"],
                         se_date=clustered_se(d, y, rest, fes, ["date"])["std_error"]))
    return pd.DataFrame(rows)


def fuel_by_week(frames) -> pd.DataFrame:
    """The weekly path averaged into one June-minus-May change, with and without fuel prices.

    Common effects for each seven-day block leave only price differences within a block to estimate the
    fuel-price slopes, so this shows whether the slopes behind the headline hold within weeks."""
    rows = []
    for outcome, y in OUTCOMES.items():
        d, x, fes = design(frames, outcome, AUTHORS)
        d["block"] = block(d.date)
        terms = {b: f"block{b}" for b in BLOCK_LABEL if b != -1}
        for b, name in terms.items():
            d[name] = ((d.block == b) & (d.year == 2022)).astype(float)
        n = d[d.year == 2022].groupby("block").size()
        weight = {b: (n[b] / n[n.index >= 0].sum() if b >= 0 else -n[b] / n[n.index < 0].sum()) for b in terms}
        rest = [v for v in x if v != "treat"]
        for label, controls in {"by year": rest, "none": [v for v in rest if not v.startswith("fuel_")]}.items():
            f = hdfe.fit(d, y, [*terms.values(), *controls], [*fes, ("block",)], "kreis")
            rows.append(dict(outcome=outcome, fuel=label, june_minus_may=sum(w * f.coef[terms[b]] for b, w in weight.items()),
                             slope_2022=f.coef.get("fuel_2022", np.nan), slope_2022_se=f.se.get("fuel_2022", np.nan), nobs=f.nobs))
    return pd.DataFrame(rows)


def one_change(t: pd.DataFrame) -> pd.DataFrame:
    """The models of the curve that differ from the authors' in exactly one choice."""
    keys = list(CHOICES)
    out = t[(t[keys] != pd.Series(AUTHORS)).sum(axis=1) == 1].copy()
    out["choice"] = [next(k for k in keys if r[k] != AUTHORS[k]) for _, r in out.iterrows()]
    out["option"] = [r[r.choice] for _, r in out.iterrows()]
    out["shift"] = out.estimate - out.outcome.map(t[t.authors].set_index("outcome").estimate)
    return out[["outcome", "choice", "option", "estimate", "std_error", "ci_low", "ci_high", "nobs", "shift"]]


def main() -> None:
    frames = {k: frame(k) for k in CHOICES["data"]}
    pd.set_option("display.width", 220)

    def save(t: pd.DataFrame, name: str, show: bool = True) -> None:
        t.to_csv(RESULTS / f"robustness_{name}.csv", index=False, float_format="%.8g")
        if show:
            print(f"\n{name}\n{t.to_string(index=False, float_format=lambda v: f'{v:.4f}')}", flush=True)

    save(clusterings(frames), "clustering")
    save(leave_one_state_out(frames), "states")
    save(common_station_days(frames), "common_days")
    save(weekly_path(frames), "weekly_path")
    save(fuel_decomposition(frames), "fuel")
    save(fuel_by_week(frames), "fuel_by_week")
    t = curve(frames)
    save(t, "curve", show=False)
    print(t[t.authors].to_string(index=False))
    save(curve_summary(t), "curve_summary")
    save(one_change(t), "one_change")


if __name__ == "__main__":
    main()

"""Rebuild the authors' daily station values from UBA hourly data (docs/panel_rebuild_plan.md).

Steps, as fixed in the plan:
1. Read the downloaded hourly responses (data/raw/uba/, pinned by data/uba_manifest.csv).
2. For every candidate definition (window x clock x completeness), compute daily values.
3. On the 417 name-matched stations, compare each candidate with the archived variable. A station-day
   matches if both values are present and differ by at most 0.5 ug/m3 plus 1e-4. The match share is
   taken over the station-days on which at least one of the two values is present, so that a
   candidate is penalised both for values the archive lacks and for values it misses.
4. Select, per variable, the candidate with the highest share (ties: smaller median absolute
   difference); accept the variable if the share is at least 95%.
   Break the non-matching station-days down by year, month and station (and, descriptively, by state
   network), and list the requests for which UBA returned no data.
5. Resolve the five stations matched only to candidates (accepted if one candidate reaches 90%).
6. Rebuild the sub-indices and indices from the rebuilt daily maxima, and run checks R1-R3.

Usage (from the repository root, with src/ on the Python path):
    python -m nine_euro.rebuild
"""
from __future__ import annotations

import gzip
import hashlib
import json
import math
from functools import lru_cache

import numpy as np
import pandas as pd

from . import PACKAGE, RESULTS, ROOT, caqi, specs
from .uba_download import COMPONENT, MANIFEST, RAW

DERIVED = ROOT / "data" / "derived"
TOLERANCE = 0.5 + 1e-4
SHARE_VARIABLE = 0.95
SHARE_STATION = 0.90
POLLUTANTS = list(COMPONENT)                      # pm10, o3, no2, pm25
WINDOWS = {"24h": range(0, 24), "5-19": range(5, 20), "5-20": range(5, 21), "4-19": range(4, 20)}
DAY_WINDOWS = ["5-19", "5-20", "4-19"]
CLOCKS = ["cet", "local"]
COMPLETENESS = {"any": 0.0, "75%": 0.75}
# variable family -> (archived name pattern, statistic, candidate windows)
FAMILIES = {
    "max": ("max{p}", "max", ["24h", *DAY_WINDOWS]),
    "day": ("{p}day", "mean", DAY_WINDOWS),
    "mean24": ("{p}", "mean", ["24h"]),
}


# --- hourly data -----------------------------------------------------------------------------

def verify_manifest() -> pd.DataFrame:
    """Check every manifest entry against its file; return the manifest."""
    man = pd.read_csv(MANIFEST)
    if man.file.duplicated().any():
        raise ValueError("duplicate files in the manifest")
    for r in man.itertuples(index=False):
        raw = gzip.decompress((RAW / r.file).read_bytes())
        if hashlib.sha256(raw).hexdigest() != r.sha256:
            raise ValueError(f"{r.file} does not match its manifest hash")
    return man


def read_response(path) -> pd.DataFrame:
    """Hourly values of one API response (gzip-compressed or plain JSON): t, v."""
    raw = path.read_bytes()
    response = json.loads(gzip.decompress(raw) if path.suffix == ".gz" else raw)
    series = response.get("data") or {}
    rows = [(t, v[2]) for values in series.values() for t, v in values.items()]
    out = pd.DataFrame(rows, columns=["t", "v"])
    out["t"] = pd.to_datetime(out.t)
    out["v"] = pd.to_numeric(out.v, errors="coerce").astype(np.float64)
    return out


@lru_cache(maxsize=None)
def hourly(pollutant: str) -> pd.DataFrame:
    """All hourly values of one pollutant: uba_code, t (start of the hour, fixed CET), v."""
    DERIVED.mkdir(parents=True, exist_ok=True)
    man = pd.read_csv(MANIFEST)
    man = man[man.file.str.split("_").str[1].astype(int) == COMPONENT[pollutant]].sort_values("file")
    key = hashlib.sha256("".join(man.sha256).encode()).hexdigest()[:16]
    cache = DERIVED / f"hourly_{pollutant}_{key}.pkl"
    if cache.exists():
        return pd.read_pickle(cache)
    parts = []
    for f in man.file:
        x = read_response(RAW / f)
        x.insert(0, "uba_code", f.split("_")[0])
        parts.append(x.dropna(subset=["v"]))
    out = pd.concat(parts, ignore_index=True)
    out["uba_code"] = out.uba_code.astype("category")
    out.to_pickle(cache)
    return out


def clock_view(h: pd.DataFrame, clock: str) -> pd.DataFrame:
    """Calendar date and hour of each hourly value in the given clock."""
    t = h.t
    if clock == "local":
        t = (t - pd.Timedelta(hours=1)).dt.tz_localize("UTC").dt.tz_convert("Europe/Berlin").dt.tz_localize(None)
    return pd.DataFrame({"uba_code": h.uba_code, "date": t.dt.normalize(), "hour": t.dt.hour, "v": h.v})


@lru_cache(maxsize=None)
def daily(pollutant: str) -> pd.DataFrame:
    """Daily mean, maximum and count of hours for every window and clock (long format)."""
    h = hourly(pollutant)
    parts = []
    for clock in CLOCKS:
        cv = clock_view(h, clock)
        for window, hours in WINDOWS.items():
            g = cv[cv.hour.isin(list(hours))].groupby(["uba_code", "date"], observed=True).v
            d = g.agg(["mean", "max", "count"]).reset_index()
            d["clock"], d["window"] = clock, window
            parts.append(d)
    return pd.concat(parts, ignore_index=True)


@lru_cache(maxsize=None)
def candidate_values(pollutant: str, family: str) -> dict[tuple, pd.DataFrame]:
    """(window, clock, completeness) -> uba_code, date, value."""
    d = daily(pollutant)
    _, stat, windows = FAMILIES[family]
    out = {}
    for window in windows:
        for clock in CLOCKS:
            x = d[(d.window == window) & (d.clock == clock)]
            for comp, share in COMPLETENESS.items():
                need = max(1, math.ceil(share * len(WINDOWS[window])))
                y = x[x["count"] >= need]
                out[(window, clock, comp)] = y[["uba_code", "date", stat]].rename(columns={stat: "value"})
    return out


# --- comparison with the archive ------------------------------------------------------------

@lru_cache(maxsize=1)
def archive() -> pd.DataFrame:
    cols = ["statid", "date", "year", "typeofstation"] + [
        name.format(p=p) for p in POLLUTANTS for name, _, _ in FAMILIES.values()]
    d = pd.read_stata(PACKAGE / "dta" / "air_pollution.dta", columns=cols, convert_categoricals=False)
    for c in d.select_dtypes(include=["float32"]):
        d[c] = d[c].astype(np.float64)
    return d


@lru_cache(maxsize=1)
def crosswalk() -> pd.DataFrame:
    return pd.read_csv(RESULTS / "station_crosswalk.csv", keep_default_na=False, dtype={"statid": int})


def universe(pollutant: str, codes: pd.DataFrame) -> pd.DataFrame:
    """Archived station-days of the given (statid, uba_code) pairs, in station-years with any value."""
    a = archive()
    var = f"max{pollutant}"
    years = a.groupby(["statid", "year"])[var].agg(lambda s: s.notna().any()).rename("has").reset_index()
    u = a.merge(years[years.has], on=["statid", "year"]).merge(codes, on="statid")
    return u


def compare(u: pd.DataFrame, archived: str, values: pd.DataFrame) -> pd.DataFrame:
    """Per station-day: archived value, rebuilt value, presence and match."""
    m = u[["statid", "uba_code", "date", archived]].rename(columns={archived: "archived"})
    m = m.merge(values, on=["uba_code", "date"], how="left")
    a, r = m.archived.to_numpy(), m.value.to_numpy()
    both = ~np.isnan(a) & ~np.isnan(r)
    m["either"] = ~np.isnan(a) | ~np.isnan(r)
    m["absdiff"] = np.where(both, np.abs(a - r), np.nan)
    m["match"] = both & (np.nan_to_num(m.absdiff.to_numpy(), nan=np.inf) <= TOLERANCE)
    return m


def summarise(m: pd.DataFrame) -> dict:
    n = int(m.either.sum())
    return dict(station_days=n, matched=int(m.match.sum()), share=m.match.sum() / n if n else np.nan,
                median_absdiff=float(np.nanmedian(m.absdiff)) if m.absdiff.notna().any() else np.nan,
                archived_only=int((m.archived.notna() & m.value.isna()).sum()),
                rebuilt_only=int((m.archived.isna() & m.value.notna()).sum()))


def named_codes() -> pd.DataFrame:
    xw = crosswalk()
    return xw.loc[xw.match == "name", ["statid", "uba_code"]]


def select() -> tuple[pd.DataFrame, dict]:
    """Score every candidate; return the scores and the selected definition per variable."""
    rows, chosen = [], {}
    codes = named_codes()
    for p in POLLUTANTS:
        u = universe(p, codes)
        for family, (pattern, _, _) in FAMILIES.items():
            archived = pattern.format(p=p)
            scores = []
            for (window, clock, comp), values in candidate_values(p, family).items():
                s = summarise(compare(u, archived, values))
                scores.append(dict(variable=archived, pollutant=p, family=family, window=window,
                                   clock=clock, completeness=comp, **s))
            scores = pd.DataFrame(scores).sort_values(["share", "median_absdiff"], ascending=[False, True])
            scores["selected"] = False
            scores.iloc[0, scores.columns.get_loc("selected")] = True
            rows.append(scores)
            best = scores.iloc[0]
            chosen[archived] = (best.window, best.clock, best.completeness)
    return pd.concat(rows, ignore_index=True), chosen


def resolve(chosen: dict) -> pd.DataFrame:
    """Match share of each candidate station for the stations matched only to candidates."""
    xw = crosswalk()
    rows = []
    for x in xw[xw.match == "candidates"].itertuples(index=False):
        for code in x.candidates.split(";"):
            pair = pd.DataFrame({"statid": [x.statid], "uba_code": [code]})
            ms = []
            for p in POLLUTANTS:
                u = universe(p, pair)
                for family, (pattern, _, _) in FAMILIES.items():
                    archived = pattern.format(p=p)
                    values = candidate_values(p, family)[chosen[archived]]
                    ms.append(compare(u, archived, values))
            m = pd.concat(ms, ignore_index=True)
            rows.append(dict(statid=x.statid, station_name=x.station_name, uba_code=code, **summarise(m)))
    out = pd.DataFrame(rows)
    out["passes"] = out.share >= SHARE_STATION
    n_pass = out.groupby("statid").passes.transform("sum")
    out["accepted"] = out.passes & (n_pass == 1)
    return out


# --- rebuilt panel and checks ------------------------------------------------------------------

def panel(chosen: dict, resolved: pd.DataFrame, chosen_override: dict | None = None) -> pd.DataFrame:
    """Rebuilt daily values on the archive's station-days (statid, date)."""
    codes = pd.concat([named_codes(), resolved.loc[resolved.accepted, ["statid", "uba_code"]]])
    base = archive()[["statid", "date"]].merge(codes, on="statid")
    out = base.copy()
    for p in POLLUTANTS:
        for family, (pattern, _, _) in FAMILIES.items():
            archived = pattern.format(p=p)
            definition = (chosen_override or {}).get(archived, chosen[archived])
            values = candidate_values(p, family)[definition].rename(columns={"value": archived})
            out = out.merge(values, on=["uba_code", "date"], how="left")
    return out


def indices(p: pd.DataFrame, grid_throughout: bool) -> pd.DataFrame:
    """Sub-indices and station indices from rebuilt daily maxima."""
    subs = {}
    for pol in caqi.GRID:
        conc = p[f"max{pol}"].to_numpy(dtype=np.float64)
        s = caqi.sub_index(pol, conc)
        if pol == "pm10" and not grid_throughout:
            s = np.where((conc >= 180) & (conc <= 400), np.nan, s)
        subs[pol] = s
    out = p[["statid", "date"]].copy()
    for name, pols in [("aqi", caqi.TRAFFIC), ("aqiback", caqi.BACKGROUND)]:
        idx = caqi.station_index(subs, pols)
        if not grid_throughout:   # archive: 0 where PM10 is present but has no sub-index, nothing else
            idx = np.where(np.isnan(idx) & ~np.isnan(p.maxpm10.to_numpy(dtype=np.float64)), 0.0, idx)
        out[name] = idx
    return out


def _estimate(m: specs.Model, label: str) -> dict:
    from .replicate import run_python
    r = run_python(m)[0]
    return dict(check=label, table=m.table, column=m.column, outcome=m.outcome,
                estimate=r["estimate"], std_error=r["std_error"], nobs=r["nobs"])


def headline(aqi: pd.DataFrame | None) -> specs.Model:
    """Table 1, column 1, with the archived index or a rebuilt one on the same station-days."""
    _, df = specs.section2_absolute()
    if aqi is not None:
        df = df.drop(columns="aqi").merge(aqi[["statid", "date", "aqi"]], on=["statid", "date"], how="left")
        df["aqi"] = specs.f32(df.aqi)
    return specs.section3_main(df)[0]


def pollutant_models(p: pd.DataFrame | None) -> list[specs.Model]:
    """Table A.8 columns 1-3 (log pollutants), with archived or rebuilt 5 a.m.-8 p.m. means."""
    models = specs.section10_pollutants()[:3]
    if p is None:
        return models
    out = []
    for m in models:
        var = m.outcome[2:]          # lnno2day -> no2day
        d = m.data.drop(columns=[var, m.outcome]).merge(p[["statid", "date", var]], on=["statid", "date"], how="left")
        d[var] = specs.f32(d[var])
        d[m.outcome] = specs.f32(specs.stata_log(d[var]))
        out.append(specs.Model(m.table, m.column, d, m.outcome, m.regressors, m.fes, m.cluster, m.terms))
    return out


def checks(chosen: dict, resolved: pd.DataFrame) -> pd.DataFrame:
    p = panel(chosen, resolved)
    other = {k: (w, "local" if c == "cet" else "cet", comp) for k, (w, c, comp) in chosen.items()}
    q = panel(chosen, resolved, chosen_override=other)
    other_clock = "local time" if next(iter(chosen.values()))[1] == "cet" else "fixed CET"
    rows = [_estimate(headline(None), "archived index")]
    rows.append(_estimate(headline(indices(p, grid_throughout=False)), "R1 rebuilt index"))
    rows.append(_estimate(headline(indices(p, grid_throughout=True)), "R2 rebuilt index, CAQI grid throughout"))
    rows.append(_estimate(headline(indices(q, grid_throughout=False)), f"R3 rebuilt index, {other_clock}"))
    for m in pollutant_models(None):
        rows.append(_estimate(m, "archived pollutant"))
    for m in pollutant_models(p):
        rows.append(_estimate(m, "rebuilt pollutant, selected clock (reference for R3)"))
    for m in pollutant_models(q):
        rows.append(_estimate(m, f"R3 rebuilt pollutant, {other_clock}"))
    return pd.DataFrame(rows)


def index_agreement(chosen: dict, resolved: pd.DataFrame) -> pd.DataFrame:
    p = panel(chosen, resolved)
    idx = indices(p, grid_throughout=False).merge(
        archive()[["statid", "date", "typeofstation"]], on=["statid", "date"])
    a = pd.read_stata(PACKAGE / "dta" / "air_pollution.dta", columns=["statid", "date", "aqi", "aqiback"],
                      convert_categoricals=False)
    rows = []
    for name, t in [("aqi", 3), ("aqiback", 1)]:
        m = idx[idx.typeofstation == t].merge(a[["statid", "date", name]], on=["statid", "date"], suffixes=("_r", "_a"))
        r, o = m[f"{name}_r"].to_numpy(), m[f"{name}_a"].to_numpy(dtype=np.float64)
        both = ~np.isnan(r) & ~np.isnan(o)
        diff = np.abs(r - o)[both]
        rows.append(dict(index=name, archived=int((~np.isnan(o)).sum()), rebuilt=int((~np.isnan(r)).sum()),
                         both=int(both.sum()), median_absdiff=float(np.median(diff)),
                         share_within_1=float(np.mean(diff <= 1)), share_within_2=float(np.mean(diff <= 2))))
    return pd.DataFrame(rows)


def _tally(m: pd.DataFrame) -> pd.Series:
    signed = m.value - m.archived
    return pd.Series(dict(
        station_days=len(m), matched=int(m.match.sum()), share=m.match.mean(),
        archived_only=int((m.archived.notna() & m.value.isna()).sum()),
        rebuilt_only=int((m.archived.isna() & m.value.notna()).sum()),
        differ=int((m.archived.notna() & m.value.notna() & ~m.match).sum()),
        median_absdiff=float(np.nanmedian(m.absdiff)) if m.absdiff.notna().any() else np.nan,
        mean_signed_diff=float(np.nanmean(signed)) if signed.notna().any() else np.nan))


def mismatches(chosen: dict) -> pd.DataFrame:
    """Where the selected definitions fail to match, on the name-matched stations (plan: by station,
    month and year). Levels: year; year x month; year x state network (the two letters after 'DE' in
    the UBA code, a descriptive grouping not named in the plan); year x station, kept only where some
    station-day does not match. 'differ' counts days with both values present but more than the
    tolerance apart; 'archived_only' and 'rebuilt_only' count days with one value missing."""
    codes = named_codes()
    rows = []
    for p in POLLUTANTS:
        u = universe(p, codes)
        for family, (pattern, _, _) in FAMILIES.items():
            archived = pattern.format(p=p)
            m = compare(u, archived, candidate_values(p, family)[chosen[archived]])
            m = m[m.either].copy()
            m["year"], m["month"] = m.date.dt.year, m.date.dt.month
            m["network"] = m.uba_code.astype(str).str[2:4]
            for level, keys in [("year", ["year"]), ("month", ["year", "month"]),
                                ("network", ["year", "network"]), ("station", ["year", "statid", "uba_code"])]:
                t = m.groupby(keys, observed=True)[["archived", "value", "absdiff", "match"]].apply(_tally).reset_index()
                if level == "station":
                    t = t[t.share < 1]
                rows.append(t.assign(variable=archived, level=level))
    out = pd.concat(rows, ignore_index=True)
    first = ["variable", "level", "year", "month", "network", "statid", "uba_code"]
    for c in first:
        if c not in out:
            out[c] = np.nan
    for c in ["month", "statid", "station_days", "matched", "archived_only", "rebuilt_only", "differ"]:
        out[c] = out[c].astype("Int64")
    return out[first + [c for c in out.columns if c not in first]]


def empty_responses() -> pd.DataFrame:
    """Requests for which UBA returned no hourly value."""
    from .uba_download import plan
    man = pd.read_csv(MANIFEST)
    e = plan().merge(man[["file", "n_values"]], on="file")
    return e[e.n_values == 0].drop(columns="n_values").sort_values(["role", "uba_code", "year", "component"])


def main() -> None:
    verify_manifest()
    scores, chosen = select()
    scores.to_csv(RESULTS / "rebuild_candidates.csv", index=False, float_format="%.6g")
    sel = scores[scores.selected].drop(columns="selected").assign(accepted=lambda x: x.share >= SHARE_VARIABLE)
    sel.to_csv(RESULTS / "rebuild_selected.csv", index=False, float_format="%.6g")
    print(sel[["variable", "window", "clock", "completeness", "share", "median_absdiff", "accepted"]].to_string(index=False))
    miss = mismatches(chosen)
    miss.to_csv(RESULTS / "rebuild_mismatches.csv", index=False, float_format="%.6g")
    print(miss[miss.level == "year"][["variable", "year", "station_days", "share", "archived_only",
                                      "rebuilt_only", "differ"]].to_string(index=False))
    empty_responses().to_csv(RESULTS / "rebuild_empty_responses.csv", index=False)
    resolved = resolve(chosen)
    resolved.to_csv(RESULTS / "rebuild_stations.csv", index=False, float_format="%.6g")
    print(resolved[["statid", "station_name", "uba_code", "station_days", "share", "accepted"]].to_string(index=False))
    agreement = index_agreement(chosen, resolved)
    agreement.to_csv(RESULTS / "rebuild_index_agreement.csv", index=False, float_format="%.6g")
    print(agreement.to_string(index=False))
    est = checks(chosen, resolved)
    est.to_csv(RESULTS / "rebuild_checks.csv", index=False, float_format="%.6g")
    print(est.to_string(index=False))


if __name__ == "__main__":
    main()

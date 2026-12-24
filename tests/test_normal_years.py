"""Comparison of 2022 with years without a ticket (docs/normal_years_plan.md, docs/normal_years.md)."""
import shutil
import subprocess

import numpy as np
import pandas as pd
import pytest

from nine_euro import PACKAGE, RESULTS, background, eea, normal_years as ny, robustness as rb, school_holidays as sh
from nine_euro.normal_years_download import RAW


def read(name):
    return pd.read_csv(RESULTS / f"normal_years_{name}.csv")


# --- calendar and definitions ----------------------------------------------------------------------

def test_easter():
    known = {2005: "03-27", 2008: "03-23", 2011: "04-24", 2018: "04-01", 2019: "04-21", 2022: "04-17"}
    assert {y: ny.easter(y).strftime("%m-%d") for y in known} == known


def test_school_holiday_rows():
    row = " (3) 22.12. - 02.01. 23.12.2004 01.04. - 11.04. 30.04. / 10.05. und 17. 05. - 21.05. 19./20.06. - 02.08.3)"
    found = [(a.strftime("%d.%m"), b.strftime("%d.%m")) for a, b in sh.entries(row, 2013)]
    assert found == [("10.05", "10.05"), ("17.05", "21.05"), ("19.06", "02.08")]


def test_stored_school_holidays():
    t = pd.read_csv(sh.STORED, parse_dates=["first", "last"])
    assert set(t.year) == set(range(2005, 2023)) and (t["first"] <= t["last"]).all()
    assert (11, pd.Timestamp("2022-05-27")) in sh.days() and (11, pd.Timestamp("2022-05-28")) not in sh.days()


@pytest.mark.skipif(shutil.which("pdftotext") is None or not (RAW / "kmk").exists(), reason="needs pdftotext and the calendars")
def test_calendars_parse_to_the_stored_file():
    version = subprocess.run(["pdftotext", "-v"], capture_output=True, text=True).stderr
    if "version 4.00" not in version:
        pytest.skip("another version of pdftotext")
    pd.testing.assert_frame_equal(sh.parse(), pd.read_csv(sh.STORED, parse_dates=["first", "last"]), check_dtype=False)


def test_one_series_takes_the_most_complete():
    t = pd.date_range("2010-05-01", periods=48, freq="h")
    h = pd.concat([pd.DataFrame(dict(code="DEXX001", series="b", t=t, v=1.0)), pd.DataFrame(dict(code="DEXX001", series="a", t=t[:40], v=2.0)),
                   pd.DataFrame(dict(code="DEXX002", series="d", t=t, v=3.0)), pd.DataFrame(dict(code="DEXX002", series="c", t=t, v=4.0))])
    h[["code", "series"]] = h[["code", "series"]].astype("category")
    kept = eea.one_series(h).groupby("code", observed=True).series.unique()
    assert [list(k) for k in kept] == [["b"], ["c"]]          # most hours; ties in alphabetical order


def test_reference_years():
    assert ny.references(2022) == (2018, 2019) and ny.references(2007) == (2005, 2006)


def test_deviation_without_trend_is_the_textbook_formula():
    g = pd.DataFrame(dict(outcome="x", year=[2015, 2016, 2017, 2018, 2022], change=[1.0, 2.0, 3.0, 6.0, 5.0]))
    r = ny.deviation(g, trend=False)
    s = np.std([1, 2, 3, 6], ddof=1)
    assert r["deviation_2022"] == pytest.approx(2.0) and r["std_error"] == pytest.approx(s * np.sqrt(1 + 1 / 4))
    line = ny.deviation(g.assign(change=[1.0, 2.0, 3.0, 4.0, 8.0]), trend=True)
    assert line["deviation_2022"] == pytest.approx(0.0, abs=1e-9) and line["trend_per_year"] == pytest.approx(1.0)


# --- stored results ------------------------------------------------------------------------------------

def test_input_checks():
    clock = read("clock")
    assert set(clock[clock.chosen].offset) == {0}
    v = read("values").set_index(["compared_with", "variable", "years"]).share
    assert v["archive", "no2day", "2018-2019"] >= 0.95 and v["archive", "pm10day", "2018-2019"] >= 0.95
    assert v["archive", "pm25day", "2018-2019"] < 0.95                                         # reported as failing
    h = read("holidays").set_index("indicator").differ
    assert h["public holidays"] == 0 and h["school holidays"] == len(read("school_holiday_differences"))


def test_estimates_are_complete():
    t = read("estimates")
    assert len(t) == len(ny.specifications()) * len(ny.TREATED) and not t.duplicated(["comparison", "outcome", "year"]).any()
    assert (t.included == (t.traffic_stations >= ny.MIN_STATIONS)).all()
    assert t[t.included].estimate.notna().all()
    assert set(t[~t.included].outcome) == {"log PM2.5"}


def test_summaries_recompute():
    t, stored = read("estimates"), read("summary")
    again = ny.compare_years(t)
    numbers = again.select_dtypes("number").columns
    assert np.allclose(again[numbers], stored[numbers], atol=1e-6)
    b, stored = read("series"), read("series_summary")
    again = pd.DataFrame([ny.deviation(g, trend) for _, g in b.groupby("outcome", sort=False) for trend in (False, True)])
    assert np.allclose(again[["deviation_2022", "ci_low", "ci_high"]], stored[["deviation_2022", "ci_low", "ci_high"]], atol=1e-6)
    assert (b[b.year != 2022].groupby("outcome").change.mean().abs() < 1e-6).all()


def test_the_primary_reading():
    s = read("summary").query("comparison == 'A' and outcome == 'log index'").iloc[0]
    assert s.normal_years == 13 and len(s.years_at_least_as_low.split()) >= 3


def test_reconciliation_starts_from_the_published_note():
    r = read("reconcile").set_index("fuel_prices")
    b = pd.read_csv(RESULTS / "background_estimates.csv").query("model == 'DDD-S' and outcome == 'log NO2'").iloc[0]
    assert r.loc["one slope per year and station type", "estimate"] == pytest.approx(b.estimate, abs=1e-7)


# --- independent checks ----------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def frame():
    if not (RAW / "eea").exists() or not (PACKAGE / "dta" / "air_pollution.dta").exists():
        pytest.skip("raw data not found")
    clock, rule = read("clock"), read("price_rules")
    offsets = clock[clock.chosen].groupby("dataset").offset.first().to_dict()
    return ny.frame(offsets, rule.rule[rule.chosen].iloc[0])


def test_weather_equals_the_earlier_rebuild(frame):
    a = rb.rebuilt_weather()
    m = frame[["statid", "date", *rb.BASIC]].merge(a, on=["statid", "date"], suffixes=("", "_a"))
    assert set(m.date.dt.year) == {2018, 2019, 2022}
    for v in rb.BASIC:
        assert m[v].equals(m[f"{v}_a"])


def pyfixest_fit(d, y, x, fes):
    import pyfixest as pf
    d = d.copy()
    for i, fe in enumerate(fes):
        d[f"fe{i}"] = d.groupby(list(fe)).ngroup()
    d["c"] = pd.factorize(d.kreis)[0]
    return pf.feols(f"{y} ~ {'+'.join(x)} | {'+'.join(f'fe{i}' for i in range(len(fes)))}", data=d, vcov={"CRV1": "c"},
                    fixef_rm="singleton")


@pytest.mark.filterwarnings("ignore")
@pytest.mark.parametrize("comparison, outcome, year", [
    ("A", "log index", 2011), ("A", "log index", 2022), ("A-fuel", "log NO2", 2016), ("S2 school holidays kept", "log index", 2008),
    ("S3 stations with 75% coverage", "log index", 2013), ("A", ny.DIFFERENCE, 2022)])
def test_yearly_models_match_pyfixest(frame, comparison, outcome, year):
    s = next(s for s in ny.specifications() if (s["comparison"], s["outcome"]) == (comparison, outcome))
    options = {k: v for k, v in s.items() if k not in ("comparison", "outcome", "y")}
    d, x, fes = ny.design(frame, s["y"], year, ny.references(year), **options)
    m = pyfixest_fit(d, s["y"], x, fes)
    t = read("estimates").set_index(["comparison", "outcome", "year"]).loc[(comparison, outcome, year)]
    assert m.coef()["treat"] == pytest.approx(t.estimate, abs=1e-6)
    assert m.se()["treat"] == pytest.approx(t.std_error, rel=0.02) and m._N == t.nobs


@pytest.mark.filterwarnings("ignore")
def test_yearly_series_matches_pyfixest(frame):
    """Another normalisation: 2019 instead of the first year as the omitted June effect."""
    d = frame[(frame[background.TYPE] == 3) & (frame.ferien != 1)].dropna(subset=["y_no2", "kreis", *ny.WEATHER]).copy()
    names = [f"june{v}" for v in eea.YEARS if v != 2019]
    for v in eea.YEARS:
        d[f"june{v}"] = ((d.year == v) & (d.month == 6)).astype(float)
    b = pyfixest_fit(d, "y_no2", [*names, "feiertag", *ny.WEATHER], ny.FE_SERIES).coef()
    b = pd.Series({v: b.get(f"june{v}", 0.0) for v in eea.YEARS})
    stored = read("series").query("outcome == 'log NO2'").set_index("year").change
    assert np.allclose(b - b.drop(2022).mean(), stored.loc[b.index], atol=1e-6)

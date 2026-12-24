"""Weather rebuild (docs/weather_rebuild.md): unit tests of the matching rule, consistency of the stored
results, and one recomputation from the DWD files (skipped when data/raw/dwd/, not in Git, is absent)."""
import numpy as np
import pandas as pd
import pytest

from nine_euro import RESULTS, weather as w

NAN = np.nan


def read(name):
    return pd.read_csv(RESULTS / f"weather_{name}.csv")


# --- unit tests --------------------------------------------------------------------------------

def test_vincenty_reference_line():
    # Flinders Peak to Buninyong, the textbook example (54 972.271 m on GRS80, equal to WGS84 to < 1 mm)
    d = w.vincenty_km(-(37 + 57 / 60 + 3.72030 / 3600), 144 + 25 / 60 + 29.52440 / 3600,
                      -(37 + 39 / 60 + 10.15610 / 3600), 143 + 55 / 60 + 35.38390 / 3600)
    assert d == pytest.approx(54.972271, abs=1e-5)


def test_vincenty_zero_and_equator():
    assert w.vincenty_km(50.0, 8.0, 50.0, 8.0) == 0
    assert w.vincenty_km(0.0, 0.0, 0.0, 1.0) == pytest.approx(111.319491, abs=1e-5)   # a * pi / 180


def test_clean_missing_code_and_negative_values():
    d = pd.DataFrame({"TMK": [-999.0, -5.0], "FM": [2.0, -999.0]})
    out = w.clean(d, "x")
    assert np.isnan(out.TMK[0]) and out.TMK[1] == -5 and np.isnan(out.FM[1])
    with pytest.raises(ValueError):
        w.clean(pd.DataFrame({"RS": [-1.0]}), "x")


def test_station_list_with_spaces_in_names():
    raw = ("Stations_id von_datum bis_datum Stationshoehe geoBreite geoLaenge Stationsname Bundesland Abgabe\n"
           "----------- --------- --------- ------------- --------- --------- ------------ ---------- ------\n"
           "00003 18910101 20110331            202     50.7827    6.0941 Bad Aachen (Kurort) Nordrhein-Westfalen Frei\n"
           ).encode("latin-1")
    s = w.read_station_list(raw)
    assert s.loc[3, ["altitude", "lat", "lon"]].tolist() == [202, 50.7827, 6.0941]


def test_fill_uses_all_predictors_then_drops_the_farthest():
    rng = np.random.default_rng(0)
    x = rng.normal(size=(100, 2))
    truth = 1 + 2 * x[:, 0] - x[:, 1]
    y = truth.copy()
    y[[5, 6]] = NAN
    x[6, 1] = NAN                              # day 6: only the closest predictor is available
    out = w.fill(y, x)
    assert out[5] == pytest.approx(truth[5])
    seen = ~np.isnan(y)
    b = np.polyfit(x[seen, 0], y[seen], 1)
    assert out[6] == pytest.approx(np.polyval(b, x[6, 0]))
    assert np.array_equal(out[seen], y[seen])


def test_fill_needs_enough_days():
    y = np.r_[np.arange(w.MIN_FIT - 1, dtype=float), NAN]
    x = np.arange(w.MIN_FIT, dtype=float)[:, None]
    assert np.isnan(w.fill(y, x)[-1])


def test_primary_is_closest_eligible_with_more_than_half():
    values = np.column_stack([np.arange(10.0), np.r_[np.arange(5.0), [NAN] * 5], np.arange(10.0) + 1])
    near = pd.DataFrame({"station": [7, 8, 9], "km": [1.0, 2.0, 3.0], "eligible": [False, True, True]})
    primary, measured, _ = w.match_station(values, {7: 0, 8: 1, 9: 2}, near)
    assert primary == 9                        # 7 fails the altitude rule, 8 has exactly 50%
    assert np.array_equal(measured, values[:, 2])
    assert w.match_station(values, {7: 0, 8: 1, 9: 2}, near.assign(eligible=False))[0] is None


# --- stored results ----------------------------------------------------------------------------

def test_candidates_and_selection():
    c = read("candidates")
    assert c.groupby("variable").size().to_dict() == {"temperature": 6, "windspeed": 6, "niederschlag": 12}
    assert np.allclose(c.share, c.matched / c.station_days, atol=1e-5)
    best = c.sort_values(["share", "median_absdiff"], ascending=[False, True]).groupby("variable").head(1)
    assert best.selected.all() and c.selected.sum() == 3
    s = c[c.selected].set_index("variable")
    assert (s.day == "D").all() and (s.window == "by year").all()
    assert s.loc["niederschlag", "network"] == "kl+rr"
    assert s.accepted.all() and (s.share >= w.SHARE_VARIABLE).all()


def test_mismatch_levels_add_up():
    m = read("mismatches")
    s = read("candidates").query("selected").set_index("variable")
    for level in ["year", "network"]:
        t = m[m.level == level].groupby("variable")[["station_days", "matched"]].sum()
        assert (t.station_days == s.loc[t.index, "station_days"]).all()
        assert (t.matched == s.loc[t.index, "matched"]).all()


def test_source_summary_matches_detail():
    d, s = read("source_stations"), read("source_summary").set_index("variable")
    assert (d.groupby("variable").size() == s.station_years.loc[["niederschlag", "temperature", "windspeed"]]).all()
    share = (d.best_share >= w.SHARE_SOURCE).groupby(d.variable).mean()
    assert np.allclose(share, s.share_found.loc[share.index], atol=1e-5)
    assert (s.share_found >= 0.99).all()


def test_checks_against_the_archive():
    k = read("checks").set_index(["check", "outcome"])
    arch = k.loc[("archived index, archived weather", "aqi")]
    assert arch.estimate == pytest.approx(-0.0877, abs=1e-4)
    for check in ["W1 archived index, rebuilt weather", "W2 as W1, gaps not filled", "W3 rebuilt index, rebuilt weather"]:
        assert abs(k.loc[(check, "aqi")].estimate - arch.estimate) < 0.25 * arch.std_error
    r1 = pd.read_csv(RESULTS / "rebuild_checks.csv").set_index("check").loc["R1 rebuilt index"]
    assert k.loc[("R1 rebuilt index, archived weather", "aqi")].estimate == pytest.approx(r1.estimate, abs=1e-5)


@pytest.mark.skipif(not (w.RAW / "kl").exists(), reason="DWD download not present")
def test_temperature_recomputes_from_dwd_files():
    if not (w.PACKAGE / "dta" / "air_pollution.dta").exists():
        pytest.skip("authors' data not found")
    m = w.compare("temperature", w.Definition("D", "by year", "kl"))
    got = w.summarise(m[m.measurement])
    s = read("candidates").query("selected").set_index("variable").loc["temperature"]
    assert (got["station_days"], got["matched"]) == (s.station_days, s.matched)

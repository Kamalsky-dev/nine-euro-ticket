"""Stored results of the panel rebuild (results/rebuild_*.csv, docs/panel_rebuild.md).

Most tests check the committed CSV files against each other and against the facts stated in the
write-up. The last test recomputes one variable from the downloaded hourly data and is skipped when
the download (data/raw/uba/, not in Git) is absent.
"""
import numpy as np
import pandas as pd
import pytest

from nine_euro import PACKAGE, RESULTS

if not (PACKAGE / "dta" / "air_pollution.dta").exists():
    pytest.skip("authors' data not found", allow_module_level=True)

from nine_euro import rebuild  # noqa: E402
from nine_euro.uba_download import MANIFEST, RAW  # noqa: E402


def read(name):
    return pd.read_csv(RESULTS / f"rebuild_{name}.csv")


def test_candidate_scores_are_consistent():
    c = read("candidates")
    assert np.allclose(c.share, c.matched / c.station_days)
    assert (c.groupby("variable").selected.sum() == 1).all()
    best = c.sort_values(["share", "median_absdiff"], ascending=[False, True]).groupby("variable").head(1)
    assert best.selected.all()
    # 4 pollutants x (16 max + 12 day + 4 mean24) candidates
    assert len(c) == 4 * (16 + 12 + 4)


def test_selected_definitions():
    s = read("selected").set_index("variable")
    assert (s.clock == "cet").all() and (s.completeness == "any").all()
    assert (s.loc[s.family != "day", "window"] == "24h").all()
    assert (s.loc[s.family == "day", "window"] == "5-19").all()
    assert (s.accepted == (s.share >= rebuild.SHARE_VARIABLE)).all()
    assert set(s.index[s.accepted]) == {"maxno2", "no2day", "no2", "maxo3", "o3day", "o3"}


def test_candidate_stations():
    r = read("stations")
    accepted = r[r.accepted].set_index("statid").uba_code.to_dict()
    assert accepted == {36: "DEBE063", 42: "DEBE069", 133: "DEBY122", 166: "DEHE042", 306: "DERP013"}
    assert (r.groupby("statid").accepted.sum() == 1).all()
    rejected = r[~r.accepted]
    assert (rejected.matched == 0).all() and (rejected.archived_only == rejected.station_days).all()


def test_empty_responses():
    e = read("empty_responses")
    assert len(e) == 57
    assert (e.role == "name").sum() == 12
    rejected = set(read("stations").query("not accepted").uba_code)
    assert set(e.loc[e.role == "candidate", "uba_code"]) == rejected
    m = pd.read_csv(MANIFEST)
    assert set(m.loc[m.n_values == 0, "file"]) == set(e.file)


def test_mismatch_years_add_up():
    m = read("mismatches")
    c = read("selected").set_index("variable")
    y = m[m.level == "year"].groupby("variable")[["station_days", "matched"]].sum()
    assert (y.station_days == c.loc[y.index, "station_days"]).all()
    assert (y.matched == c.loc[y.index, "matched"]).all()
    for level in ["month", "network"]:
        t = m[m.level == level].groupby("variable")[["station_days", "matched"]].sum()
        assert t.equals(y)


def test_before_2022_every_variable_matches():
    m = read("mismatches")
    y = m[m.level == "year"]
    assert (y.loc[y.year < 2022, "share"] >= 0.98).all()
    assert (y.loc[y.year == 2022, "share"] < 0.95).all()
    # before 2022, no daily maximum differs by more than the tolerance: only missing values remain
    assert (y.loc[(y.year < 2022) & y.variable.str.startswith("max"), "differ"] == 0).all()


def test_checks():
    k = read("checks").set_index("check")
    arch = k.loc["archived index"]
    assert arch.estimate == pytest.approx(-0.0877, abs=1e-4)
    assert arch.std_error == pytest.approx(0.0207, abs=1e-4)
    r1 = k.loc["R1 rebuilt index"]
    assert r1.estimate == pytest.approx(-0.0828, abs=1e-4)
    assert abs(r1.estimate - arch.estimate) < 0.5 * arch.std_error


@pytest.mark.skipif(not (RAW / "DEBB007_5_2018.json.gz").exists(), reason="UBA download not present")
def test_no2day_recomputes_from_hourly_data():
    s = read("selected").set_index("variable").loc["no2day"]
    values = rebuild.candidate_values("no2", "day")[(s.window, s.clock, s.completeness)]
    got = rebuild.summarise(rebuild.compare(rebuild.universe("no2", rebuild.named_codes()), "no2day", values))
    assert got["station_days"] == s.station_days
    assert got["matched"] == s.matched

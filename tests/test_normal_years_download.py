"""Download for the comparison with normal years: what is requested, and the manifest."""
import pandas as pd
import pytest

from nine_euro import normal_years_download as ny


def test_eea_requests_keep_the_authors_stations():
    head = "ParquetFileUrl\r\n"
    lists = {("NO2", 2): head + "https://x/DE/SPO.DE_DEBB001_NO2_dataGroup1.parquet\r\nhttps://x/DE/SPO.DE_DEBB002_NO2_dataGroup1.parquet",
             ("PM10", 3): head + "https://x/DE/SPO-DEBB001_00005_100.parquet\r\nhttps://x/DE/SPO-DEBB002_00005_100.parquet\r\n"
                                 "https://x/DE/SPO-DEBB003_00005_100.parquet"}
    files = [r["file"] for r in ny.eea_requests(lists, {"DEBB001": "traffic", "DEBB002": "background"})]
    assert files == ["eea/verified/NO2/SPO.DE_DEBB001_NO2_dataGroup1.parquet", "eea/verified/NO2/SPO.DE_DEBB002_NO2_dataGroup1.parquet",
                     "eea/airbase/PM10/SPO-DEBB001_00005_100.parquet"]


def test_every_school_year_has_one_calendar():
    assert sorted(ny.KMK_FILES) == list(range(2004, 2022)) and len(set(ny.KMK_FILES.values())) == 18


def test_validate_rejects_error_pages():
    for file in ("kmk/2004_05.pdf", "oil/x.xlsx"):
        with pytest.raises(ValueError):
            ny.validate(b"<html>not found</html>", file)


@pytest.fixture(scope="module")
def manifest():
    if not ny.MANIFEST.exists():
        pytest.skip("nothing downloaded")
    return pd.read_csv(ny.MANIFEST)


def test_manifest_covers_the_plan(manifest):
    """The station counts are those in the table of docs/normal_years_plan.md."""
    assert not manifest.file.duplicated().any() and manifest.sha256.str.fullmatch(r"[0-9a-f]{64}").all()
    assert (manifest.bytes > 0).all()
    source = manifest.file.str.split("/").str[0]
    assert (source == "dwd").sum() == 1498 and (source == "kmk").sum() == 18 and (source == "oil").sum() == 1
    e = manifest[manifest.file.str.endswith(".parquet")]
    e = e.assign(part=e.file.str.split("/").str[1], pollutant=e.file.str.split("/").str[2],
                 role=e.file.str.extract(r"(DE[A-Z]{2}\d{3})", expand=False).map(ny.station_roles()),
                 code=e.file.str.extract(r"(DE[A-Z]{2}\d{3})", expand=False))
    assert len(e) == 1247
    stations = e.groupby(["role", "pollutant", "part"]).code.nunique()
    assert stations.to_dict() == {
        ("traffic", "NO2", "verified"): 146, ("traffic", "NO2", "airbase"): 123,
        ("traffic", "PM10", "verified"): 131, ("traffic", "PM10", "airbase"): 119,
        ("traffic", "PM2.5", "verified"): 113, ("traffic", "PM2.5", "airbase"): 47,
        ("background", "NO2", "verified"): 266, ("background", "NO2", "airbase"): 241}

"""Download the data for the comparison with normal years (docs/normal_years_plan.md and its amendment).

Four public sources:
- eea/  hourly NO2, PM10 and PM2.5 from the European Environment Agency's download service, for the
        stations of the authors' sample: traffic stations (all three pollutants) and background stations
        (NO2). Dataset 2 is the verified data from 2013, dataset 3 is AirBase (to 2012).
- dwd/  DWD daily station files whose period overlaps 1 January 2005 to 30 September 2022 and which the
        weather rebuild did not need. They are read from the directory listings pinned by
        data/dwd_manifest.csv, so the set of files is fixed.
- kmk/  school-holiday calendars of the Kultusministerkonferenz, school years 2004/05 to 2021/22.
- oil/  price history of the European Commission's Weekly Oil Bulletin.

Files are stored as received under data/raw/normal_years/ (not in Git). data/normal_years_manifest.csv
records each file's SHA-256, size, URL and download time. The EEA also sends an MD5 of each file, which
is checked on arrival. An interrupted run continues where it stopped.

Usage (from the repository root, with src/ on the Python path):
    python -m nine_euro.normal_years_download --dry-run    # list the requests
    python -m nine_euro.normal_years_download              # download what is not yet cached
    python -m nine_euro.normal_years_download --verify     # check every file against the manifest
"""
from __future__ import annotations

import argparse
import base64
import csv
import hashlib
import io
import json
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from http.client import HTTPException
from urllib.request import Request, urlopen

import pandas as pd

from . import RESULTS, ROOT, dwd_download as dwd

RAW = ROOT / "data" / "raw" / "normal_years"
MANIFEST = ROOT / "data" / "normal_years_manifest.csv"
FIELDS = ["file", "sha256", "bytes", "url", "downloaded_utc"]
WORKERS = {"eea": 6, "dwd": 3, "kmk": 1, "oil": 1}      # parallel requests to each host
AGENT = {"User-Agent": "nine-euro-replication/0.1 (research)"}

EEA_LIST = "https://eeadmz1-downloads-api-appservice.azurewebsites.net/ParquetFile/urls"
EEA_DATASETS = {2: "verified", 3: "airbase"}
EEA_ROLES = {"NO2": ("traffic", "background"), "PM10": ("traffic",), "PM2.5": ("traffic",)}
EEA_COLUMNS = {"Samplingpoint", "Pollutant", "Start", "End", "Value", "Unit", "AggType", "Validity"}
DWD_PERIOD = ("20050101", "20220930")
KMK = "https://www.kmk.org/fileadmin/Dateien/pdf/"
KMK_FILES = {                                           # school year (first calendar year): path
    **{y: f"Ferienkalender/Ferien{y % 100:02d}_{(y + 1) % 100:02d}.pdf" for y in range(2004, 2010)},
    2010: "Ferienkalender/Ferien2010_11.pdf",
    **{y: f"Ferienkalender/FER{y}_{(y + 1) % 100}.pdf" for y in (2011, 2012, 2013, 2015)},
    2014: "Bildung/AllgBildung/FER2014_15.pdf",
    2016: "Ferienkalender/FER2016_17_-_NEU.pdf",
    **{y: f"Ferienkalender/FER{y % 100}_{(y + 1) % 100}.pdf" for y in (2017, 2018, 2019)},
    **{y: f"Ferienkalender/FER{y}_{(y + 1) % 100}-neu.pdf" for y in (2020, 2021)},
}
OIL = ("https://energy.ec.europa.eu/document/download/906e60ca-8b6a-44e7-8589-652854d2fd3f_en"
       "?filename=Weekly_Oil_Bulletin_Prices_History_maticni_4web.xlsx")


def fetch(address: str, body: dict | None = None) -> bytes:
    data = None if body is None else json.dumps(body).encode()
    headers = AGENT if body is None else {**AGENT, "Content-Type": "application/json"}
    for delay in (2, 10, 30, None):
        try:
            with urlopen(Request(address, data=data, headers=headers), timeout=120) as response:
                raw, md5 = response.read(), response.headers.get("Content-MD5")
            if md5 and base64.b64decode(md5) != hashlib.md5(raw).digest():
                raise OSError(f"MD5 mismatch for {address}")
            return raw
        except (OSError, HTTPException):                # URLError and timeouts are OSErrors
            if delay is None:
                raise
            time.sleep(delay)
    raise AssertionError


# --- what to request -------------------------------------------------------------------------

def station_roles() -> dict[str, str]:
    """UBA code: traffic or background, for the stations of the authors' sample."""
    x = pd.read_csv(RESULTS / "station_crosswalk.csv", keep_default_na=False, dtype=str)
    r = pd.read_csv(RESULTS / "rebuild_stations.csv", dtype=str)
    resolved = r[r.accepted == "True"].set_index("statid").uba_code
    code = x.uba_code.where(x.uba_code != "", x.statid.map(resolved).fillna(""))
    role = x.typeofstation.map({"3": "traffic", "1": "background"})
    return {c: t for c, t in zip(code, role) if c and isinstance(t, str)}


def eea_requests(lists: dict[tuple[str, int], str], roles: dict[str, str]) -> list[dict]:
    rows = []
    for (pollutant, dataset), text in lists.items():
        for url in text.split()[1:]:
            name = url.rsplit("/", 1)[1]
            code = re.search(r"DE[A-Z]{2}\d{3}", name)
            if code is None:
                raise ValueError(f"no station code in {name}")
            if roles.get(code.group()) in EEA_ROLES[pollutant]:
                rows.append(dict(file=f"eea/{EEA_DATASETS[dataset]}/{pollutant}/{name}", url=url))
    return rows


def dwd_requests() -> list[dict]:
    pinned = pd.read_csv(dwd.MANIFEST).set_index("file").sha256
    listings = {}
    for folder in dwd.COLLECTIONS:
        raw = (dwd.RAW / dwd.listing_file(folder)).read_bytes()
        if hashlib.sha256(raw).hexdigest() != pinned[dwd.listing_file(folder)]:
            raise ValueError(f"the {folder} listing does not match its manifest hash")
        listings[folder] = raw
    t = dwd.plan(listings, DWD_PERIOD)
    t = t[~t.file.isin(pinned.index)]
    return [dict(file=f"dwd/{r.file}", url=r.url) for r in t.itertuples()]


def requests(lists: dict[tuple[str, int], str]) -> list[dict]:
    rows = [*eea_requests(lists, station_roles()), *dwd_requests(),
            *[dict(file=f"kmk/{y}_{(y + 1) % 100:02d}.pdf", url=KMK + path) for y, path in sorted(KMK_FILES.items())],
            dict(file="oil/weekly_oil_bulletin_history.xlsx", url=OIL)]
    if len({r["file"] for r in rows}) != len(rows):
        raise ValueError("duplicate file names")
    return rows


# --- checks and storage ----------------------------------------------------------------------

def validate(raw: bytes, file: str) -> None:
    source, name = file.split("/", 1)
    if source == "eea":
        import pyarrow.parquet as pq
        missing = EEA_COLUMNS - set(pq.ParquetFile(io.BytesIO(raw)).schema_arrow.names)
        if missing:
            raise ValueError(f"{file} lacks columns {sorted(missing)}")
    elif source == "dwd":
        folder, zipped = name.split("/")
        dwd.validate(raw, folder, zipped, "station")
    elif not raw.startswith({"kmk": b"%PDF", "oil": b"PK"}[source]):
        raise ValueError(f"{file} is not the expected file type")


def store(file: str, raw: bytes, url: str) -> dict:
    path = RAW / file
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw)
    return dict(file=file, sha256=hashlib.sha256(raw).hexdigest(), bytes=len(raw), url=url,
                downloaded_utc=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))


def download(r: dict) -> dict:
    raw = fetch(r["url"])
    validate(raw, r["file"])
    return store(r["file"], raw, r["url"])


def verify() -> list[str]:
    """Files that are missing or differ from their manifest hash."""
    man = pd.read_csv(MANIFEST)

    def bad(r) -> bool:
        path = RAW / r.file
        return not path.exists() or hashlib.sha256(path.read_bytes()).hexdigest() != r.sha256

    with ThreadPoolExecutor(6) as pool:
        return [r.file for r, b in zip(man.itertuples(), pool.map(bad, man.itertuples())) if b]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--verify", action="store_true")
    parser.add_argument("--limit", type=int, help="at most this many new files per source (for testing)")
    args = parser.parse_args()
    if args.verify:
        wrong = verify()
        print(f"{len(pd.read_csv(MANIFEST))} files in the manifest, {len(wrong)} missing or different {wrong[:5]}")
        sys.exit(bool(wrong))

    rows = pd.read_csv(MANIFEST).to_dict("records") if MANIFEST.exists() else []
    done = {r["file"] for r in rows}
    lists, new_lists = {}, []
    for pollutant in EEA_ROLES:
        for dataset, label in EEA_DATASETS.items():
            file = f"eea/{label}_{pollutant}_urls.txt"      # pinned too, so a later run requests the same files
            if file in done:
                raw = (RAW / file).read_bytes()
            else:
                raw = fetch(EEA_LIST, dict(countries=["DE"], cities=[], pollutants=[pollutant], dataset=dataset,
                                           aggregationType="hour"))
                new_lists.append((file, raw))
            lists[pollutant, dataset] = raw.decode("utf-8-sig")
    wanted = requests(lists)
    source = pd.Series([r["file"].split("/")[0] for r in wanted])
    todo = [r for r in wanted if r["file"] not in done]
    print(f"{len(wanted)} files {source.value_counts().to_dict()}, {len(wanted) - len(todo)} already cached", flush=True)
    if args.dry_run:
        return

    failed, start = [], time.time()
    pools = {s: ThreadPoolExecutor(n) for s, n in WORKERS.items()}
    with MANIFEST.open("a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, FIELDS, lineterminator="\n")
        if not rows:
            writer.writeheader()
        for file, raw in new_lists:
            rows.append(store(file, raw, EEA_LIST))
            writer.writerow(rows[-1])
        futures = {}
        for s, pool in pools.items():
            for r in [r for r in todo if r["file"].startswith(s + "/")][:args.limit]:
                futures[pool.submit(download, r)] = r["file"]
        for i, future in enumerate(as_completed(futures), 1):
            try:
                rows.append(future.result())
                writer.writerow(rows[-1])
                f.flush()
            except Exception as error:                  # noqa: BLE001  one bad file must not stop the rest
                failed.append(futures[future])
                print(f"FAILED {futures[future]}: {error}", flush=True)
            if i % 100 == 0 or i == len(futures):
                print(f"{i}/{len(futures)} files, {sum(r['bytes'] for r in rows) / 1e6:.0f} MB, "
                      f"{time.time() - start:.0f} s", flush=True)
    for pool in pools.values():
        pool.shutdown()
    pd.DataFrame(rows, columns=FIELDS).sort_values("file").to_csv(MANIFEST, index=False, lineterminator="\n")
    print(f"done, {len(failed)} failed", flush=True)
    sys.exit(bool(failed))


if __name__ == "__main__":
    main()

"""Download DWD daily station observations for the weather rebuild (docs/weather_plan.md).

Source: Deutscher Wetterdienst (DWD), Climate Data Center (CDC), open data under CC BY 4.0
(https://opendata.dwd.de/climate_environment/CDC/Terms_of_use.txt). Two collections, `historical/`
folders only (quality control complete):
- daily/kl/          climate stations: TMK (mean temperature), FM (mean wind speed), RSK (precipitation);
- daily/more_precip/ precipitation stations: RS (precipitation).

Requests: the two directory listings, the two station lists, and every station file whose period (read
from its file name) overlaps 1 January 2018 to 30 September 2022. Files are stored as received under
data/raw/dwd/ (not in Git). data/dwd_manifest.csv records the SHA-256 of each file as received, its URL,
its size and the download time, since DWD corrects `historical/` data in its annual version changes.

Usage (from the repository root, with src/ on the Python path):
    python -m nine_euro.dwd_download --dry-run   # list the requests and their size
    python -m nine_euro.dwd_download             # download what is not yet cached
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import re
import time
import zipfile
from datetime import datetime, timezone
from urllib.error import URLError
from urllib.request import Request, urlopen

import pandas as pd

from . import ROOT

BASE = "https://opendata.dwd.de/climate_environment/CDC/observations_germany/climate/daily/"
COLLECTIONS = {  # folder: (product code in file names, station list, data columns that must be present)
    "kl": ("KL", "KL_Tageswerte_Beschreibung_Stationen.txt", ("TMK", "FM", "RSK")),
    "more_precip": ("RR", "RR_Tageswerte_Beschreibung_Stationen.txt", ("RS",)),
}
PERIOD = ("20180101", "20220930")
RAW = ROOT / "data" / "raw" / "dwd"
MANIFEST = ROOT / "data" / "dwd_manifest.csv"
FIELDS = ["file", "sha256", "bytes", "url", "downloaded_utc"]
PAUSE = 0.2  # seconds between requests
LISTED = re.compile(r'href="([^"]+)">[^<]*</a>[ \t]+\S+ \S+[ \t]+(\d+)')  # one listing line: name, date, size


def fetch(address: str) -> bytes:
    request = Request(address, headers={"User-Agent": "nine-euro-replication/0.1 (research)"})
    for delay in (2, 10, 30, None):
        try:
            with urlopen(request, timeout=120) as response:
                return response.read()
        except (URLError, TimeoutError):
            if delay is None:
                raise
            time.sleep(delay)
    raise AssertionError


def listing_url(folder: str) -> str:
    return f"{BASE}{folder}/historical/"


def listing_file(folder: str) -> str:
    return f"{folder}/historical_listing.html"


def plan(listings: dict[str, bytes], period: tuple[str, str] = PERIOD) -> pd.DataFrame:
    """One row per station file to request, read from the directory listings."""
    rows = []
    for folder, (product, station_list, _) in COLLECTIONS.items():
        html = listings[folder].decode("latin-1")
        found = dict(LISTED.findall(html))
        if station_list not in found:
            raise ValueError(f"{station_list} not in the {folder} listing")
        rows.append(dict(folder=folder, name=station_list, station="", bytes=int(found[station_list])))
        pattern = re.compile(rf"tageswerte_{product}_(\d{{5}})_(\d{{8}})_(\d{{8}})_hist\.zip")
        for name, size in found.items():
            m = pattern.fullmatch(name)
            if m and m.group(3) >= period[0] and m.group(2) <= period[1]:
                rows.append(dict(folder=folder, name=name, station=m.group(1), bytes=int(size)))
    out = pd.DataFrame(rows)
    out["file"] = out.folder + "/" + out.name
    out["url"] = BASE + out.folder + "/historical/" + out.name
    if out.file.duplicated().any():
        raise ValueError("Duplicate file names in the listings")
    return out


def validate(raw: bytes, folder: str, name: str, station: str) -> None:
    if not station:  # station list: a header line naming the station id column
        if not raw.lstrip().startswith(b"Stations_id"):
            raise ValueError(f"Unexpected station list {folder}/{name}")
        return
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        data = [n for n in z.namelist() if n.startswith("produkt_")]
        if len(data) != 1:
            raise ValueError(f"Expected one data file in {folder}/{name}, found {data}")
        header = z.read(data[0]).split(b"\n", 1)[0].decode("latin-1")
    cols = [c.strip() for c in header.split(";")]
    missing = [c for c in ("STATIONS_ID", "MESS_DATUM", *COLLECTIONS[folder][2]) if c not in cols]
    if missing:
        raise ValueError(f"{folder}/{name} lacks columns {missing}")


def summarise(todo: pd.DataFrame, done: set) -> None:
    files = todo[todo.station != ""]
    print(f"{len(todo)} files, {todo.bytes.sum() / 1e6:.0f} MB as listed: "
          f"{files.groupby('folder').size().to_dict()} station files, "
          f"{files.station.nunique()} stations; {sum(todo.file.isin(done))} already cached", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--limit", type=int, help="download at most this many new station files (for testing)")
    args = parser.parse_args()
    done = set(pd.read_csv(MANIFEST).file) if MANIFEST.exists() else set()
    if args.dry_run:
        listings = {folder: fetch(listing_url(folder)) for folder in COLLECTIONS}
        summarise(plan(listings), done)
        return
    RAW.mkdir(parents=True, exist_ok=True)
    new = not MANIFEST.exists()
    stamp = lambda: datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")  # noqa: E731
    with MANIFEST.open("a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, FIELDS)
        if new:
            writer.writeheader()
        listings = {}
        for folder in COLLECTIONS:
            path = RAW / listing_file(folder)
            if listing_file(folder) in done:
                listings[folder] = path.read_bytes()
                continue
            raw = fetch(listing_url(folder))
            listings[folder] = raw
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
            writer.writerow(dict(file=listing_file(folder), sha256=hashlib.sha256(raw).hexdigest(), bytes=len(raw),
                                 url=listing_url(folder), downloaded_utc=stamp()))
            f.flush()
        todo = plan(listings)
        summarise(todo, done)
        fetched = 0
        for i, r in enumerate(todo.itertuples(index=False), 1):
            if r.file in done:
                continue
            if args.limit is not None and r.station and fetched >= args.limit:
                continue
            raw = fetch(r.url)
            validate(raw, r.folder, r.name, r.station)
            path = RAW / r.file
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
            writer.writerow(dict(file=r.file, sha256=hashlib.sha256(raw).hexdigest(), bytes=len(raw), url=r.url,
                                 downloaded_utc=stamp()))
            f.flush()
            fetched += bool(r.station)
            if i % 200 == 0:
                print(f"{i}/{len(todo)}", flush=True)
            time.sleep(PAUSE)
    print("done", flush=True)


if __name__ == "__main__":
    main()

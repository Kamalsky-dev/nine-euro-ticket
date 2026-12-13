"""Download UBA hourly air-quality data for the panel rebuild (docs/panel_rebuild_plan.md).

Source: Umweltbundesamt mit Daten der Messnetze der Länder und des Bundes, through the public API at
luftdaten.umweltbundesamt.de. One request per station, component and year, 1 January to 30 September,
hourly means (scope 2).

Requests: every UBA station matched by name in results/station_crosswalk.csv, for each pollutant and
year in which the authors' data have values for that station, plus every candidate station for the
five stations matched only to candidates. Responses are stored gzip-compressed under data/raw/uba/
(not in Git). data/uba_manifest.csv records the SHA-256 of each response as received, its URL, its
number of values and the download time, since UBA revises its data.

Usage (from the repository root, with src/ on the Python path):
    python -m nine_euro.uba_download --dry-run   # list the requests and estimate the size
    python -m nine_euro.uba_download             # download what is not yet cached
"""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
import time
from datetime import datetime, timezone
from urllib.error import URLError
from urllib.request import Request, urlopen

import pandas as pd

from . import PACKAGE, RESULTS, ROOT

BASE = "https://luftdaten.umweltbundesamt.de/api-proxy/"
COMPONENT = {"pm10": 1, "o3": 3, "no2": 5, "pm25": 9}
COMPONENT_CODE = {1: "PM10", 3: "O3", 5: "NO2", 9: "PM2"}  # start of UBA's component code
YEARS = (2018, 2019, 2022)
LAST_DAY = "09-30"
RAW = ROOT / "data" / "raw" / "uba"
MANIFEST = ROOT / "data" / "uba_manifest.csv"
FIELDS = ["file", "sha256", "url", "n_values", "downloaded_utc"]
BYTES_PER_VALUE = 56.9   # measured on the pilot's responses (pilot/raw/DEBE034_5_2022.json)
GZIP_RATIO = 0.11
PAUSE = 0.5              # seconds between requests


def plan() -> pd.DataFrame:
    """One row per (UBA station, component, year) to request."""
    xw = pd.read_csv(RESULTS / "station_crosswalk.csv", keep_default_na=False, dtype=str)
    cols = ["statid", "year"] + [f"max{p}" for p in COMPONENT]
    d = pd.read_stata(PACKAGE / "dta" / "air_pollution.dta", columns=cols, convert_categoricals=False)
    present = d.groupby(["statid", "year"])[[f"max{p}" for p in COMPONENT]].agg(lambda s: s.notna().any())
    rows = []
    for x in xw.itertuples(index=False):
        codes = [(x.uba_code, "name")] if x.match == "name" else [(c, "candidate") for c in x.candidates.split(";") if c]
        for (statid, year), has in present.loc[present.index.get_level_values(0) == int(x.statid)].iterrows():
            for p in COMPONENT:
                if has[f"max{p}"]:
                    rows += [dict(statid=statid, uba_code=c, role=role, pollutant=p, component=COMPONENT[p], year=year)
                             for c, role in codes]
    out = pd.DataFrame(rows)
    out["file"] = out.uba_code + "_" + out.component.astype(str) + "_" + out.year.astype(str) + ".json.gz"
    return out


def url(code: str, component: int, year: int) -> str:
    return (f"{BASE}measures/json?date_from={year}-01-01&date_to={year}-{LAST_DAY}&time_from=1&time_to=24"
            f"&station={code}&component={component}&scope=2")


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


def check_components() -> None:
    path = RAW / "components.json.gz"
    if not path.exists():
        path.write_bytes(gzip.compress(fetch(f"{BASE}components/json?lang=en"), mtime=0))
    meta = json.loads(gzip.decompress(path.read_bytes()))
    for c, code in COMPONENT_CODE.items():
        entry = meta.get(str(c))
        if not entry or not any(str(v).upper().startswith(code) for v in entry):
            raise ValueError(f"UBA component {c} is not {code}: {entry}")


def validate(raw: bytes, code: str, component: int, year: int) -> int:
    response = json.loads(raw)
    req = response["request"]
    if (req["date_from"], req["date_to"]) != (f"{year}-01-01", f"{year}-{LAST_DAY}"):
        raise ValueError(f"Wrong window for {code} {component} {year}")
    if (int(req["component"]), int(req["scope"])) != (component, 2):
        raise ValueError(f"Wrong component or scope for {code} {component} {year}")
    series = response.get("data") or {}
    if len(series) > 1:
        raise ValueError(f"More than one station in {code} {component} {year}")
    for values in series.values():
        if any(v[:2] != [component, 2] for v in values.values()):
            raise ValueError(f"Unexpected component or scope inside {code} {component} {year}")
    return sum(len(v) for v in series.values())


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    todo = plan().drop_duplicates("file")
    hours = todo.year.map(lambda y: ((pd.Timestamp(f"{y}-{LAST_DAY}") - pd.Timestamp(f"{y}-01-01")).days + 1) * 24)
    size = hours.sum() * BYTES_PER_VALUE
    print(f"{len(todo)} requests ({todo.role.value_counts().to_dict()}), {todo.uba_code.nunique()} stations; "
          f"at most {size / 1e9:.2f} GB as received, about {size * GZIP_RATIO / 1e6:.0f} MB stored")
    print(todo.groupby(["year", "pollutant"]).size().unstack().to_string())
    if args.dry_run:
        return
    RAW.mkdir(parents=True, exist_ok=True)
    check_components()
    done = set(pd.read_csv(MANIFEST).file) if MANIFEST.exists() else set()
    new = not MANIFEST.exists()
    with MANIFEST.open("a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, FIELDS)
        if new:
            writer.writeheader()
        for i, r in enumerate(todo.itertuples(index=False), 1):
            if r.file in done:
                continue
            address = url(r.uba_code, r.component, r.year)
            raw = fetch(address)
            n = validate(raw, r.uba_code, r.component, r.year)
            (RAW / r.file).write_bytes(gzip.compress(raw, mtime=0))
            writer.writerow(dict(file=r.file, sha256=hashlib.sha256(raw).hexdigest(), url=address, n_values=n,
                                 downloaded_utc=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")))
            f.flush()
            if i % 100 == 0:
                print(f"{i}/{len(todo)}", flush=True)
            time.sleep(PAUSE)


if __name__ == "__main__":
    main()

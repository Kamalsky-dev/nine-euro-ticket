"""Audit UBA hourly data coverage for a potential €9 ticket project. Python 3.9+.
Source: German Environment Agency (Umweltbundesamt mit Daten der Messnetze
der Länder und des Bundes). Modifications: pivot, match, count, summarise.
"""
import csv
import hashlib
import json
import time
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path
from urllib.request import urlopen
from urllib.error import URLError

HOME = Path(__file__).resolve().parent
CACHE = HOME / "raw"
CACHE.mkdir(exist_ok=True)
BASE = "https://luftdaten.umweltbundesamt.de/api-proxy/"
COMPONENT = {1: "PM10", 5: "NO2", 9: "PM2.5"}
SITES = ("DEBE065", "DEBE034")
YEARS = range(2019, 2023)
manifest = []


def save(name, fields, rows):
    with (HOME / name).open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(fields.split())
        writer.writerows(rows)


def read_data(key, endpoint, start, end, component=None, station=None):
    url = f"{BASE}{endpoint}/json?date_from={start}&date_to={end}&time_from=1&time_to=24"
    if station:
        url += f"&station={station}"
    url += f"&component={component}&scope=2" if component else "&lang=en"
    path = CACHE / (key + ".json")
    if not path.exists():
        for delay in (1, 3, 8, None):
            try:
                with urlopen(url, timeout=90) as response:
                    raw = response.read()
                if not json.loads(raw).get("data"):
                    raise ValueError("Empty response")
                path.write_bytes(raw)
                time.sleep(0.25)
                break
            except (URLError, TimeoutError, ValueError):
                if delay is None:
                    raise
                time.sleep(delay)
    raw = path.read_bytes()
    response = json.loads(raw)
    request = response["request"]
    if (request["date_from"], request["date_to"]) != (start, end):
        raise ValueError(f"Wrong window in {key}")
    if component and (int(request["component"]), int(request["scope"])) != (component, 2):
        raise ValueError(f"Unexpected pollutant or averaging period in {key}")
    manifest.append((path.name, hashlib.sha256(raw).hexdigest(), url))
    return response["data"]


def valid(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def main():
    hourly, coverage, eligible, summary = [], [], [], []
    for year in YEARS:
        day = f"{year}-08-01"
        meta = read_data(f"stat{year}", "stations", day, day)
        ids = {v[1]: k for k, v in meta.items()}
        start = datetime(year, 1, 1)
        n = (datetime(year+1, 1, 1) - start).days * 24
        times = [str(start + timedelta(hours=h)) for h in range(n)]
        panel = {}
        for site in SITES:
            for c, label in COMPONENT.items():
                data = read_data(f"{site}_{c}_{year}", "measures", f"{year}-01-01",
                                 f"{year}-12-31", c, site)
                seq = data[ids[site]]
                if set(seq) != set(times) or any(v[:2] != [c, 2] for v in seq.values()):
                    raise ValueError(f"Unexpected hourly grid for {site}, {year}, {label}")
                panel[site, c] = {t: seq[t][2] for t in times}
                count = sum(valid(x) for x in panel[site, c].values())
                coverage.append((year, site, meta[ids[site]][2], meta[ids[site]][16],
                                 label, n, count, n-count, round(100*count/n, 3)))
        for t in times:
            hourly.append((t, *(panel[site, c][t] for site in SITES for c in COMPONENT)))
        for c, label in COMPONENT.items():
            daily = read_data(f"grid_{c}_{year}", "measures", day, day, c)
            # Cross-check the one-day all-station request against each annual series.
            for site in SITES:
                if {t: v[2] for t, v in daily[ids[site]].items()} != {
                    t: v for t, v in panel[site, c].items() if t.startswith(day)
                }:
                    raise ValueError(f"Cross-check failed for {site}, {c}, {year}")
            cities = defaultdict(lambda: defaultdict(dict))
            for sid, series in daily.items():
                m = meta[sid]
                if m[15] != "urban" or m[16] not in ("traffic", "background") or not m[3]:
                    continue
                good = {t for t, v in series.items() if valid(v[2])}
                cities[(m[12], m[3])][m[16]][m[1]] = good
            for city, groups in cities.items():
                # A fixed station pair must have >=18 coincident hours on the screen date.
                for a, a_times in groups["traffic"].items():
                    for b, b_times in groups["background"].items():
                        overlap = len(a_times & b_times)
                        if overlap >= 18:
                            eligible.append((label, *city, a, b, year, overlap))
    years_by_pair = defaultdict(dict)
    for *pair, year, hours in eligible:
        years_by_pair[tuple(pair)][year] = hours
    paired = [(*p, *(counts[y] for y in YEARS)) for p, counts in sorted(years_by_pair.items())
              if set(counts) == set(YEARS)]
    save("screened_pairs.csv", "pollutant network city traffic background hours_2019 hours_2020 hours_2021 hours_2022", paired)
    save("berlin_hourly.csv", "hour_start_CET " + " ".join(
        f"{site}_{label}_ug_m3" for site in SITES for label in COMPONENT.values()), hourly)
    save("coverage.csv", "year code station type pollutant expected observed missing percent_present", coverage)
    extra = []
    for site in SITES:
        for c, label in COMPONENT.items():
            data = read_data(f"{site}_{c}_2018", "measures", "2018-01-01", "2018-12-31", c, site)
            series = data[ids[site]]
            assert len(series)==8760 and all(v[:2]==[c, 2] for v in series.values())
            extra.append((2018, site, label, len(series), sum(valid(v[2]) for v in series.values())))
    save("extra_2018.csv", "year code pollutant expected observed", extra)
    save("sources.csv", "file sha256 url", manifest)
    for k, label in enumerate(COMPONENT.values(), 1):
        cities = {(r[1], r[2]) for r in paired if r[0] == label}
        hours = sum(valid(r[k]) and valid(r[k+3]) for r in hourly)
        summary.append((label, len(hourly), hours, round(100*hours/len(hourly), 3), len(cities)))
    save("summary.csv", "pollutant possible_hours berlin_paired_hours berlin_paired_pct screened_cities", summary)
    print(summary)
    print("Non-missing values", sum(r[6] for r in coverage), "of", sum(r[5] for r in coverage))
    print("Hours with all six measurements", sum(all(valid(x) for x in r[1:]) for r in hourly))


if __name__ == "__main__":
    main()


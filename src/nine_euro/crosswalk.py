"""Crosswalk from the authors' station ids (`statid`) to UBA station codes.

Inputs:
- the authors' station list (statid, station_name, station type, state, municipality) from
  air_pollution.dta;
- UBA's station list, cached by the pilot (pilot/raw/stat2022.json, pinned by hash). Source:
  Umweltbundesamt mit Daten der Messnetze der Länder und des Bundes.

Rules, applied in order:
1. Names are normalised by deleting non-ASCII characters (the authors' names lack umlauts and ß
   altogether), lowercasing, and keeping only letters and digits.
2. A station is matched by name if exactly one UBA station active on or after 1 January 2018 has
   the same normalised name.
3. Otherwise, candidates are active UBA stations in the same state network (or UBA's own network)
   and of the same station type: the three most similar names with a difflib ratio of at least 0.6,
   or, if there are none, stations whose city equals the start of the authors' municipality name.
   Candidates are confirmed or rejected later by comparing the authors' daily values with values
   rebuilt from UBA's hourly data.
4. One station (statid 300) has no name or state. It has 20 station-days, all in September 2022,
   outside every regression sample, and is left unmatched.

Usage (from the repository root, with src/ on the Python path):
    python -m nine_euro.crosswalk      # writes results/station_crosswalk.csv
"""
from __future__ import annotations

import difflib
import hashlib
import json
import re

import pandas as pd

from . import PACKAGE, RESULTS, ROOT

UBA_STATIONS = ROOT / "pilot" / "raw" / "stat2022.json"
UBA_STATIONS_SHA256 = "7e83fd20fd3331396d247892aca29c32efcfe205eedb21645e5c8b81b8b33dbb"
ACTIVE_FROM = "2018-01-01"
SIMILARITY = 0.6
MAX_CANDIDATES = 3

STATE_NETWORK = {1: "SH", 2: "HH", 3: "NI", 4: "HB", 5: "NW", 6: "HE", 7: "RP", 8: "BW", 9: "BY",
                 10: "SL", 11: "BE", 12: "BB", 13: "MV", 14: "SN", 15: "ST", 16: "TH"}
TYPE_NAME = {3: "traffic", 1: "background"}


def norm(s) -> str:
    s = re.sub(r"[^\x00-\x7f]", "", "" if pd.isna(s) else str(s)).lower()
    return re.sub(r"[^a-z0-9]", "", s)


def authors_stations() -> pd.DataFrame:
    cols = ["statid", "station_name", "typeofstation", "bl", "gemeinde"]
    d = pd.read_stata(PACKAGE / "dta" / "air_pollution.dta", columns=cols, convert_categoricals=False)
    return d.drop_duplicates("statid").sort_values("statid").reset_index(drop=True)


def uba_stations() -> pd.DataFrame:
    raw = UBA_STATIONS.read_bytes()
    if hashlib.sha256(raw).hexdigest() != UBA_STATIONS_SHA256:
        raise ValueError(f"{UBA_STATIONS} does not match its pinned hash")
    m = json.loads(raw)
    u = pd.DataFrame(list(m["data"].values()), columns=m["indices"])
    end = u["station active to"].fillna("")
    return u.loc[(end == "") | (end >= ACTIVE_FROM)].reset_index(drop=True)


def build() -> pd.DataFrame:
    a, u = authors_stations(), uba_stations()
    u = u.assign(n=u["station name"].map(norm), city=u["station city"].map(norm))
    by_name = u.groupby("n")
    rows = []
    for r in a.itertuples(index=False):
        n = norm(r.station_name)
        row = dict(statid=r.statid, station_name=r.station_name, typeofstation=r.typeofstation,
                   bl=r.bl, match="none", uba_id="", uba_code="", uba_name="", uba_type="", type_agrees=pd.NA,
                   candidates="")
        if n and n in by_name.groups and len(by_name.get_group(n)) == 1:
            hit = by_name.get_group(n).iloc[0]
            row.update(match="name", uba_id=hit["station id"], uba_code=hit["station code"], uba_name=hit["station name"],
                       uba_type=hit["station type name"],
                       type_agrees=hit["station type name"] == TYPE_NAME.get(r.typeofstation))
        elif n and not pd.isna(r.bl):
            pool = u.loc[u["network code"].isin([STATE_NETWORK[int(r.bl)], "UB"])
                         & (u["station type name"] == TYPE_NAME.get(r.typeofstation))]
            muni = norm(r.gemeinde)
            score = pool.n.map(lambda x: difflib.SequenceMatcher(None, n, x).ratio())
            city = pool.city.map(lambda c: bool(c) and muni.startswith(c))
            cand = pool.assign(score=score).loc[score >= SIMILARITY].nlargest(MAX_CANDIDATES, "score")
            if cand.empty:
                cand = pool.loc[city]
            if len(cand):
                row.update(match="candidates", candidates=";".join(cand["station code"]))
        rows.append(row)
    out = pd.DataFrame(rows)
    named = out.loc[out.match == "name", "uba_code"]
    if named.duplicated().any():
        raise ValueError(f"UBA codes matched twice: {sorted(named[named.duplicated()])}")
    return out


def main() -> None:
    out = build()
    RESULTS.mkdir(exist_ok=True)
    out.to_csv(RESULTS / "station_crosswalk.csv", index=False)
    print(out.match.value_counts().to_string())
    print(out.loc[out.match != "name", ["statid", "station_name", "typeofstation", "bl", "match", "candidates"]]
          .to_string(index=False))
    print("type disagrees:", out.loc[out.type_agrees == False, ["statid", "station_name", "uba_code", "uba_type"]]  # noqa: E712
          .to_string(index=False))


if __name__ == "__main__":
    main()

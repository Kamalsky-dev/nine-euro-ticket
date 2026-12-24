"""School holidays in May and June, 2005-2022, read from the calendars of the Kultusministerkonferenz.

The calendars are PDFs (data/raw/normal_years/kmk/, pinned by data/normal_years_manifest.csv). `pdftotext
-raw` returns each table row as the state's name followed by its dates. Every date or range of dates in a
row is read, and those that touch May or June are kept, whichever column they come from. The result is
stored in data/school_holidays.csv, so the analysis does not need pdftotext.

pdftotext is not a Python package. The stored file was made with version 4.00 (Xpdf), which comes with Git
for Windows.

Usage (from the repository root, with src/ on the Python path):
    python -m nine_euro.school_holidays    # writes data/school_holidays.csv
"""
from __future__ import annotations

import re
import subprocess
from functools import lru_cache

import pandas as pd

from . import ROOT
from .normal_years_download import KMK_FILES, RAW

STORED = ROOT / "data" / "school_holidays.csv"
STATES = {  # official state number, as in the archive's `bl`
    "Baden-Württemberg": 8, "Bayern": 9, "Berlin": 11, "Brandenburg": 12, "Bremen": 4, "Hamburg": 2, "Hessen": 6,
    "Mecklenburg-Vorpommern": 13, "Niedersachsen": 3, "Nordrhein-Westfalen": 5, "Rheinland-Pfalz": 7, "Saarland": 10,
    "Sachsen": 14, "Sachsen-Anhalt": 15, "Schleswig-Holstein": 1, "Thüringen": 16,
}
DAY = r"(\d{1,2})\s*\.\s*(\d{2})"
ENTRY = re.compile(rf"(?:(\d{{1,2}})\./)?{DAY}\.?\s*(?:-\s*{DAY})?")
NAME = re.compile(rf"^\s*({'|'.join(sorted(STATES, key=len, reverse=True))})(?![-\w])")
FOOT = re.compile(r"^\s*(\*|Stand|1\)?\s+[Aa]ngegeben)")


def rows(text: str) -> dict[str, str]:
    """State: the text of its table row."""
    out, state = {}, None
    for line in text.replace("–", "-").replace("\u2010", "-").splitlines():
        name = NAME.match(line)
        if name and name.group(1) not in out:
            state = name.group(1)
            out[state] = line[name.end():]
        elif FOOT.match(line):
            state = None
        elif state:
            out[state] += " " + line
    if set(out) != set(STATES):
        raise ValueError(f"states not found: {set(STATES) - set(out)}")
    return out


def entries(row: str, year: int) -> list[tuple[pd.Timestamp, pd.Timestamp]]:
    """Dates and date ranges of a row that touch May or June of `year`. 'a./b.mm.' is read as a.mm."""
    out = []
    for m in ENTRY.finditer(row):
        alternative, d1, m1, d2, m2 = m.groups()
        first, last = (int(m1), int(alternative or d1)), ((int(m2), int(d2)) if d2 else None)
        last = last or (int(m1), int(d1))
        if 1 <= first[0] <= last[0] <= 12 and first[0] <= 6 and last[0] >= 5:
            out.append((pd.Timestamp(year, *first), pd.Timestamp(year, *last)))
    return out


def text(year: int) -> str:
    """Calendar that covers May and June of `year` (the school year that ends in it)."""
    file = RAW / "kmk" / f"{year - 1}_{year % 100:02d}.pdf"
    return subprocess.run(["pdftotext", "-raw", "-enc", "UTF-8", str(file), "-"], check=True,
                          capture_output=True).stdout.decode("utf-8")


def parse() -> pd.DataFrame:
    out = []
    for y in KMK_FILES:
        for state, row in rows(text(y + 1)).items():
            out += [dict(year=y + 1, bl=STATES[state], state=state, first=a, last=b) for a, b in entries(row, y + 1)]
    return pd.DataFrame(out).sort_values(["year", "bl", "first"]).reset_index(drop=True)


@lru_cache(maxsize=1)
def days() -> frozenset:
    """(state number, date) of every school-holiday day in May and June."""
    t = pd.read_csv(STORED, parse_dates=["first", "last"])
    return frozenset((r.bl, d) for r in t.itertuples() for d in pd.date_range(r.first, r.last) if d.month in (5, 6))


def main() -> None:
    parse().to_csv(STORED, index=False, date_format="%Y-%m-%d", lineterminator="\n")
    print(pd.read_csv(STORED).groupby("year").size().to_string())


if __name__ == "__main__":
    main()

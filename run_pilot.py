"""Offline verification and execution for the frozen pilot. Python 3.12."""
from __future__ import annotations

import csv
import gzip
import hashlib
import io
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
DTA = ROOT / "originals" / "air_pollution.dta"
DTA_SHA = "b8dedc9a20901e242d1baea37f8ec8b1b7ed004a323209ca873d578f6707d830"


def require(condition: bool, reason: str) -> None:
    if not condition:
        raise RuntimeError(reason)


def read_csv(name):
    with (ROOT / name).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def check_files():
    """Use the fixed pilot manifest, independently of regenerated sources.csv."""
    hashes = read_csv("baseline_inputs.csv")
    require(len(hashes) == 49, "The pilot requires 46 API files and 3 reference files.")
    for row in hashes:
        path = (ROOT / row["file"]).resolve()
        require(path.is_relative_to(ROOT) and path.is_file(), "Missing input: " + row["file"])
        with path.open("rb") as f:
            result = hashlib.file_digest(f, "sha256").hexdigest()
        require(result == row["sha256"], "Input changed: " + row["file"])
    print("All 49 cached inputs match the pilot.", flush=True)


def check_original():
    """When the authors' Stata data is present, independently rebuild the CSV in memory."""
    if not DTA.exists():
        print("Optional source comparison skipped. Using the verified portable extract.", flush=True)
        return
    import pandas as pd
    from replicate import KEEP

    with DTA.open("rb") as f:
        require(hashlib.file_digest(f, "sha256").hexdigest() == DTA_SHA,
                "Unexpected air_pollution.dta. Check the version before proceeding.")
    df = pd.read_stata(DTA, columns=KEEP, convert_categoricals=False)
    require(len(df) == 323253, "Unexpected source row count.")
    sample = df.loc[df.typeofstation.eq(3) & df.ferien.ne(1) & df.month.between(5, 9)].copy()
    for name in sample.select_dtypes(include=["float32"]):
        sample[name] = sample[name].astype(float)
    require(sample.shape == (41866, 29), "Unexpected extract dimensions.")
    require(not sample.duplicated(["statid", "date"]).any(), "Duplicate station-days.")
    buf = io.StringIO()
    sample.to_csv(buf, index=False, float_format="%.17g", lineterminator="\n")
    with gzip.open(ROOT / "reference" / "traffic_days.csv.gz", "rt", encoding="utf-8") as f:
        require(buf.getvalue() == f.read(), "Source reconstruction differs from the pilot CSV.")
    print("Verified 41,866 station-days against the authors' Stata dataset.", flush=True)


def main():
    os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
    print("Python", sys.version.split()[0], sys.executable, flush=True)
    check_files()
    check_original()
    for script in ("audit.py", "replicate.py"):
        print("\nRunning " + script, flush=True)
        subprocess.run([sys.executable, "-u", str(ROOT / script)], cwd=ROOT, check=True)
    models = read_csv("replication.csv")
    require(len(models) == 13 and all(r[k] == "True" for r in models
            for k in ("match_n", "match_coef", "match_se")), "Replication check failed.")
    common = read_csv("common_sample.csv")
    require(len(common) == 2 and all(int(r["common_stations"]) == 92 and
            int(r["common_n"]) == 10556 and int(r["common_districts"]) == 71 for r in common),
            "The shared sample has changed.")
    require(sum(int(r["observed"]) for r in read_csv("coverage.csv")) == 209369,
            "Coverage changed. Check the UBA cache.")
    print("\nPASS | 13 of 13 archived specifications matched. See replication.csv.")
    print("PASS | Shared sample and Berlin coverage verified.")
    print("Findings.html is the static pilot summary. New runs update the CSVs.")


if __name__ == "__main__":
    main()


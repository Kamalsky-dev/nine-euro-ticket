# Running the analyses

All commands run from the repository root in PowerShell. Each analysis can be run on its own once the steps it names are done. The stored results in `results/` can be read without running anything.

The commands that start with `python.exe -m nine_euro` need this setting once in every new PowerShell window:

```powershell
$env:PYTHONPATH = "src"
```

## Run the replication

This needs Python 3.12 and the authors' three `.dta` files from [Mendeley](https://doi.org/10.17632/hvk9hknxcm.1) in `third_party/gohl_schrauth_2024/dta/`. Tests whose data are missing are skipped. From the repository root in PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pytest
```

The R implementation needs R 4.6 and is described in [docs/replication.md](replication.md).

## Rebuild the daily panel

The rebuild reads UBA's hourly data from `data/raw/uba/`, which is not in Git. `data/uba_manifest.csv` records the SHA-256 of every response used here, and the rebuild stops if a file does not match. To download the data again, move the manifest aside first; the downloader then writes a new one. UBA revises its data, so a new download can differ from the one used here, and comparing the two manifests shows which files changed. From the repository root in PowerShell:

```powershell
.\.venv\Scripts\python.exe -m nine_euro.uba_download
.\.venv\Scripts\python.exe -m nine_euro.rebuild
```

The download makes 3,560 requests and took about an hour and a half here.

The weather rebuild works the same way, from DWD's daily station files in `data/raw/dwd/` (2,877 files, 469 MB) and `data/dwd_manifest.csv`. It uses the station results of the panel rebuild:

```powershell
.\.venv\Scripts\python.exe -m nine_euro.dwd_download
.\.venv\Scripts\python.exe -m nine_euro.weather
```

## Run the robustness analysis

This needs the authors' `.dta` files and both rebuilds above. It takes about five minutes:

```powershell
.\.venv\Scripts\python.exe -m nine_euro.robustness
.\.venv\Scripts\python.exe -m nine_euro.causal_ml
.\.venv\Scripts\python.exe -m nine_euro.figures
```

## Compare 2022 with normal years

This needs both rebuilds above. The data (2,764 files, 2 GB, from the European Environment Agency, DWD, the Kultusministerkonferenz and the European Commission) are pinned by `data/normal_years_manifest.csv`:

```powershell
.\.venv\Scripts\python.exe -m nine_euro.normal_years_download
.\.venv\Scripts\python.exe -m nine_euro.normal_years
```

The first run of the second command takes about five minutes, because it reads all the raw files. `data/school_holidays.csv` was made with `python -m nine_euro.school_holidays`, which needs the program `pdftotext`.

## Run the pilot

The pilot needs Python 3.12 and runs from the repository root in PowerShell. No Stata licence or paid data is needed.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r pilot\requirements.txt
.\.venv\Scripts\python.exe pilot\run_pilot.py
```

A successful run ends with two `PASS` lines.

## Build the report

```powershell
.\.venv\Scripts\python.exe -m nine_euro.report
```

This reads the stored results, writes `report/numbers.json` and the figures, and compiles `report/report.pdf`. It needs [Typst](https://typst.app) 0.13 or later, which also ships with Quarto and RStudio. The published PDF was built with 0.15.1.

# Did Germany's €9 ticket clean the air? A replication

This project reproduces and stress-tests the study by Gohl and Schrauth (2024), *Ticket to Paradise? The Effect of a Public Transport Subsidy on Air Quality* ([Journal of Urban Economics](https://doi.org/10.1016/j.jue.2024.103643)). It builds on the authors' published [replication package](https://doi.org/10.17632/hvk9hknxcm.1) and on public data from the German Environment Agency (UBA) and the German weather service (DWD). The analysis aims for correctness and transparency, and every reported number comes from code in this repository.

**Status: work in progress.**

## What has been checked so far

- **Published regressions.** All 57 regressions in the authors' archived tables have been reproduced from their prepared daily data, in three implementations: Python, pyfixest and R/fixest. Observation counts match exactly. All 62 reported coefficients and standard errors match to the four printed decimals. The Python and R estimates agree to within 1e-10, and pyfixest agrees with both on every coefficient. See [docs/replication.md](docs/replication.md).
- **Background stations.** The authors' two background-station estimates use the same station-days. They differ because the pooled model omits two terms of a triple difference and makes the covariate slopes common to both station types. In a pre-specified comparison of the same pollutant at both station types, NO₂ and PM also fell at background stations. The extra NO₂ decline at traffic stations is −0.039 (95% interval −0.093 to 0.015). See [docs/background_stations.md](docs/background_stations.md).
- **Daily panel rebuilt from UBA hourly data.** The authors' daily values are daily maxima over 24 hours and means over the hours starting 5:00 to 19:00, on UBA's fixed-CET calendar day. Rebuilt this way, 2018 and 2019 match the archive on at least 98.7% of station-days. In 2022, UBA's current data differ from the archived values at some state networks, mostly for particulate matter. The headline estimate on the rebuilt index is −0.083 (SE 0.020), next to the archived −0.088 (0.021). See [docs/panel_rebuild.md](docs/panel_rebuild.md).
- **Weather controls rebuilt from DWD data.** The matching rule in the authors' working paper, applied to public station data, reproduces 97.7–99.2% of the archived measurements. With both pollution and weather rebuilt, the headline estimate is −0.083 (SE 0.020). See [docs/weather_rebuild.md](docs/weather_rebuild.md).
- **Robustness.** In a pre-specified set of 432 models per outcome, the estimate for the air quality index is not robust: the median is −0.026, and its sign depends on the control for fuel prices. The NO₂ estimate is negative in 98% of the models (median −0.074), but about half its size without fuel prices. Allowing for shocks shared by all stations on the same day widens both headline intervals to include zero. Flexible weather controls with double machine learning change less: −0.073 (0.021) for the index and −0.106 (0.019) for NO₂. See [docs/robustness.md](docs/robustness.md).
- **2022 next to years without a ticket.** The authors' design, estimated with every year from 2007 to 2019 as if it had had a ticket, gives declines of this size in ordinary years too. Without fuel prices, 9 of 13 normal years have a lower value for the index than 2022; with fuel prices, 2022 is second lowest. For the index, the estimates vary between normal years about four to eight times as much as the standard errors clustered by district suggest. The design therefore cannot separate an effect of the ticket from normal variation. This was planned before the data were downloaded. See [docs/normal_years.md](docs/normal_years.md).
- **PM10 and PM2.5.** The pollutant-specific estimates use different samples. On matched station-days, the two PM effects are statistically indistinguishable.

## How to read the results

- **Reproduction is not proof of the effect.** Matching the published estimates shows that the computation is right, not that the estimated effect is the true causal effect.
- **A concurrent policy.** A fuel-tax cut ran over the same months as the ticket (June to August 2022).
- **How the effect is identified.** The whole country was treated at the same time. The estimate therefore compares the change from May to June in 2022 with the same change in 2018 and 2019, the only two reference years. One treated summer is hard to tell apart from ordinary year-to-year variation.

## Repository layout

| Path | Contents |
|---|---|
| `src/nine_euro/` | Python package: fixed-effects estimator, the 57 specifications, archived-table parser, background-station analysis, data downloads, panel and weather rebuilds, robustness analysis, causal machine learning, comparison with normal years and figures. |
| `R/` | Independent R/fixest implementation of the same 57 regressions. |
| `tests/` | Checks against the archive and between implementations (`pytest`). |
| `results/` | Estimates from each implementation, the station crosswalk, the panel- and weather-rebuild comparisons, the robustness and machine-learning estimates, and the comparison with normal years. |
| `docs/` | Replication notes, the working-paper comparison, and the plans and results for the background stations, the two rebuilds, the robustness analysis and the comparison with normal years. |
| `data/` | Hashes and URLs of the downloaded data (the data themselves are not in Git), and the school holidays read from the KMK calendars. |
| `pilot/` | Frozen first pilot: Python replication, UBA data audit, cached inputs with pinned hashes, and outputs. See [pilot/README.md](pilot/README.md). |
| `third_party/gohl_schrauth_2024/` | The authors' Stata code and archived result tables, unchanged. Their `.dta` datasets are not redistributed here. Download them from Mendeley Data. |

## Run the replication

This needs Python 3.12 and the authors' `.dta` files from Mendeley in `third_party/gohl_schrauth_2024/dta/`. From the repository root in PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pytest
```

The R implementation needs R 4.6 and is described in [docs/replication.md](docs/replication.md).

## Rebuild the daily panel

The rebuild reads UBA's hourly data from `data/raw/uba/`, which is not in Git. `data/uba_manifest.csv` records the SHA-256 of every response used here, and the rebuild stops if a file does not match. To download the data again, move the manifest aside first; the downloader then writes a new one. UBA revises its data, so a new download can differ from the one used here, and comparing the two manifests shows which files changed. From the repository root in PowerShell:

```powershell
$env:PYTHONPATH = "src"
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

## Credit and licences

- **Gohl and Schrauth's replication package.** Niklas Gohl and Philipp Schrauth (2024), replication package, [Mendeley Data V1](https://doi.org/10.17632/hvk9hknxcm.1), licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Their files in `third_party/` are unchanged. This project's changes are filtering, format conversion, extraction of the table targets, and reimplementations in Python and R.
- **UBA air-quality data.** Hourly data come from the German Environment Agency, "Umweltbundesamt mit Daten der Messnetze der Länder und des Bundes" ([data and API](https://luftdaten.umweltbundesamt.de/en), [terms of use](https://luftdaten.umweltbundesamt.de/en/disclaimer-privacy-policy-and-copyright)). This project reshapes and summarises them.
- **DWD weather data.** Daily station observations come from the Deutscher Wetterdienst, Climate Data Center ([data](https://opendata.dwd.de/climate_environment/CDC/), [CC BY 4.0](https://opendata.dwd.de/climate_environment/CDC/Terms_of_use.txt)). This project matches, fills and reshapes them.
- **Data for other years.** Hourly pollution data come from the European Environment Agency's [Air Quality download service](https://eeadmz1-downloads-webapp.azurewebsites.net/), as reported by Germany. School holidays come from the [Kultusministerkonferenz](https://www.kmk.org/service/ferienregelung.html), and fuel prices from the European Commission's Weekly Oil Bulletin.

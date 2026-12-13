# Did Germany's €9 ticket clean the air? A replication

This project reproduces and stress-tests the study by Gohl and Schrauth (2024), *Ticket to Paradise? The Effect of a Public Transport Subsidy on Air Quality* ([Journal of Urban Economics](https://doi.org/10.1016/j.jue.2024.103643)). It builds on the authors' published [replication package](https://doi.org/10.17632/hvk9hknxcm.1) and on public data from the German Environment Agency (UBA). The analysis aims for correctness and transparency, and every reported number comes from code in this repository.

**Status: work in progress.**

## What has been checked so far

- **Published regressions.** 13 of the 57 regressions in the authors' archived tables (all of Table 1 and Table A.8) have been reproduced in Python from the authors' prepared daily data. Observation counts match exactly. Coefficients and district-clustered standard errors match to four decimal places.
- **Public hourly data.** UBA's hourly data for two Berlin stations are about 99% complete for 2018–2022. This shows that the daily panel can be rebuilt from raw sources.
- **PM10 and PM2.5.** The pollutant-specific estimates use different samples. On matched station-days, the two PM effects are statistically indistinguishable.

## How to read the results

- **Reproduction is not proof of the effect.** Matching the published estimates shows that the computation is right, not that the estimated effect is the true causal effect.
- **A concurrent policy.** A fuel-tax cut ran over the same months as the ticket (June to August 2022).
- **How the effect is identified.** The whole country was treated at the same time. The estimate therefore compares the change from May to June in 2022 with the same change in 2018 and 2019, the only two reference years.

## Repository layout

| Path | Contents |
|---|---|
| `pilot/` | Frozen first pilot: Python replication, UBA data audit, cached inputs with pinned hashes, and outputs. See [pilot/README.md](pilot/README.md). |
| `third_party/gohl_schrauth_2024/` | The authors' Stata code and archived result tables, unchanged. Their `.dta` datasets are not redistributed here. Download them from Mendeley Data. |

## Run the pilot

The pilot needs Python 3.12 and runs from the repository root in PowerShell. No Stata licence or paid data is needed.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r pilot\requirements.txt
.\.venv\Scripts\python.exe pilot\run_pilot.py
```

A successful run ends with two `PASS` lines.

## Credit and licences

- **Gohl and Schrauth's replication package.** Niklas Gohl and Philipp Schrauth (2024), replication package, [Mendeley Data V1](https://doi.org/10.17632/hvk9hknxcm.1), licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Their files in `third_party/` are unchanged. This project's changes are filtering, format conversion, extraction of the table targets, and a reimplementation in Python.
- **UBA air-quality data.** Hourly data come from the German Environment Agency, "Umweltbundesamt mit Daten der Messnetze der Länder und des Bundes" ([data and API](https://luftdaten.umweltbundesamt.de/en), [terms of use](https://luftdaten.umweltbundesamt.de/en/disclaimer-privacy-policy-and-copyright)). This project reshapes and summarises them.

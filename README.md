# Did Germany's €9 ticket clean the air?

A replication and stress test of Gohl and Schrauth (2024), *Ticket to Paradise? The Effect of a Public Transport Subsidy on Air Quality* ([Journal of Urban Economics](https://doi.org/10.1016/j.jue.2024.103643)). It builds on the authors' published [replication package](https://doi.org/10.17632/hvk9hknxcm.1) and on public pollution and weather data.

**Read the [five-page report](report/report.pdf).**

## What it finds

- **The published numbers reproduce.** All 57 archived regressions match to every printed decimal in three implementations (Python, pyfixest and R). An air quality index and weather data rebuilt from raw public measurements give −0.083 (SE 0.020), next to the published −0.088 (0.021).
- **The result for the index depends on the control for fuel prices.** Across 432 pre-specified models, all estimates are negative with the published control and all are positive without fuel prices. NO₂ is more stable: 98% of its estimates are negative.
- **Changes of this size also occur without a ticket.** The same model applied to every year from 2007 to 2019 gives estimates that vary about four times as much as the standard errors clustered by district suggest.

One summer therefore cannot separate the effect of the ticket from ordinary variation between years. This does not show that the ticket had no effect.

![Estimates with each year as the treatment year](docs/figures/normal_years.png)

**Limits of the design.** A fuel-tax cut ran on the same dates as the ticket (June to August 2022). The whole country was treated at once. The published comparison has only two reference years, 2018 and 2019.

## Details

| Topic | Results | Plan, committed first |
|---|---|---|
| Reproducing the 57 regressions | [replication.md](docs/replication.md), [wp_vs_jue.md](docs/wp_vs_jue.md) | |
| Traffic and background stations | [background_stations.md](docs/background_stations.md) | [plan](docs/background_prespec.md) |
| Pollution panel rebuilt from hourly data | [panel_rebuild.md](docs/panel_rebuild.md) | [plan](docs/panel_rebuild_plan.md) |
| Weather rebuilt from station data | [weather_rebuild.md](docs/weather_rebuild.md) | [plan](docs/weather_plan.md) |
| Specification curve, standard errors, causal machine learning | [robustness.md](docs/robustness.md) | [plan](docs/prespecification.md) |
| 2022 next to years without a ticket | [normal_years.md](docs/normal_years.md) | [plan](docs/normal_years_plan.md) |

Results that were not planned are labelled in each note.

## Run it

This needs Python 3.12. From the repository root in PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pytest
```

Without the data, `pytest` checks the stored results and the report and skips the rest. To repeat the 57 regressions, first put the authors' three `.dta` files from [Mendeley](https://doi.org/10.17632/hvk9hknxcm.1) in `third_party/gohl_schrauth_2024/dta/`. The other downloads, rebuilds and analyses are described in [docs/reproduce.md](docs/reproduce.md).

| Path | Contents |
|---|---|
| `src/nine_euro/`, `R/` | Python package, and the independent R version of the 57 regressions |
| `results/`, `report/` | Every estimate as CSV, and the report built from them |
| `tests/` | Checks against the archive and between implementations |
| `data/` | Hashes and URLs of the downloaded data, which are not in Git, and the school-holiday dates |
| `pilot/` | The first pilot, kept unchanged ([README](pilot/README.md)) |
| `third_party/` | The authors' code and archived tables, unchanged ([README](third_party/README.md)) |

## Credit and licences

The code and text of this project are under the [MIT licence](LICENSE). It does not cover the authors' files in `third_party/`, or data and measured values from the sources below, such as those in `pilot/`, `data/` and some files in `results/`. Those keep their own terms.

- **Gohl and Schrauth's replication package.** Niklas Gohl and Philipp Schrauth (2024), replication package, [Mendeley Data V1](https://doi.org/10.17632/hvk9hknxcm.1), licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Their files in `third_party/` are unchanged. This project's changes are filtering, format conversion, extraction of the table targets, and reimplementations in Python and R.
- **UBA air-quality data.** Hourly data come from the German Environment Agency, "Umweltbundesamt mit Daten der Messnetze der Länder und des Bundes" ([data and API](https://luftdaten.umweltbundesamt.de/en), [terms of use](https://luftdaten.umweltbundesamt.de/en/disclaimer-privacy-policy-and-copyright)). This project reshapes and summarises them.
- **DWD weather data.** Daily station observations come from the Deutscher Wetterdienst, Climate Data Center ([data](https://opendata.dwd.de/climate_environment/CDC/), [CC BY 4.0](https://opendata.dwd.de/climate_environment/CDC/Terms_of_use.txt)). This project matches, fills and reshapes them.
- **Data for other years.** Hourly pollution data come from the European Environment Agency's [Air Quality download service](https://eeadmz1-downloads-webapp.azurewebsites.net/), as reported by Germany ([terms](https://www.eea.europa.eu/en/legal-notice)). School holidays come from the [Kultusministerkonferenz](https://www.kmk.org/service/ferienregelung.html), and fuel prices from the European Commission's [Weekly Oil Bulletin](https://energy.ec.europa.eu/data-and-analysis/weekly-oil-bulletin_en) ([CC BY 4.0](https://commission.europa.eu/legal-notice_en)). Only the holiday dates and results computed from these data are included here.

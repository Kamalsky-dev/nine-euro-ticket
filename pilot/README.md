# Pilot: replication and data checks (frozen)

This folder holds the project's first pilot. Its code, inputs and outputs are kept unchanged as a baseline. See the repository [README](../README.md) for the project context. Open **Findings.html** for the pilot's static summary. The two scripts below work independently. All inputs needed for an offline run are included. The pilot does not estimate individual travel choices.

## Reproduce the checks

Double-click **Run_Pilot.cmd** in this folder. For a fresh setup, create the environment at the repository root with Python 3.12. Then run the pilot from the repository root in PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r pilot\requirements.txt
.\.venv\Scripts\python.exe pilot\run_pilot.py
```

The runner checks all 49 inputs using baseline_inputs.csv. It also compares the filtered dataset with originals/air_pollution.dta (inside this folder) when that optional file is present. It runs audit.py and replicate.py in sequence. To run only one script, replace pilot\run_pilot.py above with pilot\audit.py or pilot\replicate.py.

The scripts overwrite their own result CSVs. Findings.html is a static summary of the included run. When changing a specification, read the new CSVs directly.

### A. Check the published models

**replicate.py** reads the compact input files in reference/. To regenerate those inputs from source, download the individual **Data Repository.zip** file at [Mendeley Data, version 1](https://data.mendeley.com/datasets/hvk9hknxcm/1). Use the individual file because the site's “Download All” option may wrap it in another archive. Run `.\.venv\Scripts\python.exe replicate.py "path/to/Data Repository.zip"` in a separate copy of the project with NumPy and pandas available. The script verifies the original file's SHA-256 checksum before reading it. No Stata licence is needed.

The reference folder includes a compressed CSV derived from air_pollution.dta, filtered to traffic sites and May through September outside school holidays, retaining only relevant columns. Two smaller CSVs contain the reported targets from main_day.tex and main_pollutant.tex. The original dataset already contains processed daily measures, weather, fuel, calendar and geographical variables. Its station IDs are internal. The extraction described here begins with the authors' daily data. It does not regenerate their raw inputs from UBA.

- **replication.csv** compares the observations, coefficients and district-clustered standard errors for the 7 columns in main_day.tex and 6 in main_pollutant.tex. Table identifiers follow sections 3 and 10 of Tables.do. Coefficients and standard errors must agree to four decimals. Counts must match exactly.
- **column1_stations.csv** lists each included station, district and number of observations by year for the May–June index model. Text follows the archive, including any spelling or encoding irregularities.
- **common_sample.csv** shows exploratory results after requiring nonmissing log daytime PM10 and PM2.5 for the same station and date. Changes in coverage can reflect both site selection and missing days. Percentage changes use 100 × (exp(coefficient) − 1).
- **paired_contrast.csv** compares the log coefficients within the shared sample. The regression of log(PM10) minus log(PM2.5) retains their covariance. The interval uses a normal approximation with district-clustered uncertainty. This test does not assess the significance of the change from the original samples.

The model absorbs state × year, state × month, weekday and station effects by alternating projections. Controls include public holidays, weather and squared weather terms, and a separate fuel-price slope by year. Day-of-week and month effects absorb redundant weekend and post indicators in the relevant windows. The regression omits singletons recursively. Clustered standard errors allow for station effects nested in districts. The archived target tables are read separately from the regressions.

**Attribution.** Niklas Gohl and Philipp Schrauth (2024), [Mendeley Data V1](https://doi.org/10.17632/hvk9hknxcm.1), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Changes include filtering, converting formats, extracting reference statistics, implementing the specifications in Python and adding a shared-sample comparison. [Journal article](https://doi.org/10.1016/j.jue.2024.103643).

### B. Test the public hourly data

**audit.py** uses only the Python standard library. It reads cached UBA JSON in raw/. To repeat the live download, run a copy of audit.py in a new empty folder. The script makes 46 public requests. The archive includes the observations used for these checks so that network access is optional.

- **berlin_hourly.csv** contains unfilled hourly concentrations in µg/m³ at Berlin Frankfurter Allee (DEBE065, urban traffic) and Berlin Neukölln (DEBE034, urban background). The timestamp marks the start of the hour in fixed Central European Time, UTC+1. Convert to Europe/Berlin before classifying local rush hours. UBA scope 2 gives hourly means. Components 1, 5 and 9 represent PM10, NO₂ and PM2.5.
- **coverage.csv** counts numeric readings by year, station and pollutant. **summary.csv** counts hours with paired values for each pollutant in 2019–2022. **extra_2018.csv** checks the additional reference year separately.
- **screened_pairs.csv** lists possible city comparisons. For each 1 August in 2019–2022, each fixed pair must have at least 18 overlapping hourly measurements on that date. Both sites must be urban and belong to the same monitoring network and named city. A city counts once per pollutant if any such pair exists. This is an exploratory availability rule. It does not establish full-year coverage, geographic comparability, stable instruments or parallel trends. It does not select the samples for the published regressions.
- **sources.csv** lists the URL and SHA-256 digest of each cached API response.

**Attribution.** German Environment Agency, “Umweltbundesamt mit Daten der Messnetze der Länder und des Bundes”. The CSVs reshape the JSON, pair stations by city and hour, and summarise missing values. [Air data and API](https://luftdaten.umweltbundesamt.de/en) · [Terms of use](https://luftdaten.umweltbundesamt.de/en/disclaimer-privacy-policy-and-copyright).

## Interpretation

The policy window coincided with Germany’s [temporary fuel-tax reduction](https://www.bundesfinanzministerium.de/Monatsberichte/2023/01/Inhalte/Kapitel-3-Analysen/3-2-steuereinnahmen-2022.html). Fuel prices enter the model. Attribution to the ticket alone still depends on assumptions about other contemporaneous changes. The reproduction establishes computational agreement. The causal assumptions need separate support. The [Aydin and Kürschner Rauck study](https://ideas.repec.org/p/chf/rpseri/rp23109.html) is background reading only. Its traffic-versus-quieter-site comparison targets a different quantity.


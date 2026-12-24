# Rebuilding the weather controls from DWD data: results

This note reports the rebuild set out in [weather_plan.md](weather_plan.md), which was committed before any weather data were downloaded. It reports everything the plan lists. Two breakdowns were not in the plan and are labelled where they appear.

Code: `src/nine_euro/weather.py` (run `python -m nine_euro.weather` from the repository root with `src/` on the Python path). Outputs: `results/weather_*.csv`. Tests: `tests/test_weather.py`.

## Summary

- **The rule in the working paper reproduces the archive.** Footnote 14's matching rule, applied to DWD's daily station data, gives the archived value on 99.2% of station-days for temperature, 99.2% for wind speed and 97.7% for precipitation. All three pass the 95% threshold fixed in the plan.
- **The open choices are now settled.** The same calendar day is used. The 50% rule is applied to each year separately. Precipitation comes from DWD's full precipitation network, not only its climate stations.
- **The regression fill-ins are not reproduced.** They are 0.2–0.7% of the archived values, and the paper does not give the regression sample.
- **The headline estimate does not change.** With rebuilt weather it is −0.0881 (SE 0.0204), next to the archived −0.0877 (0.0207). With both the pollution index and the weather rebuilt from public data, it is −0.0831 (0.0198).

## Data

- **Downloaded** on 18 December 2026: 2,877 files from DWD's Climate Data Center (586 climate-station files, 2,287 precipitation-station files, two station lists and two directory listings). Each file's SHA-256 is in `data/dwd_manifest.csv`. The raw files are not in Git.
- **Monitoring stations:** 422 of the archive's 423. Station 300 has no name or coordinates and is outside every regression sample.

## Which definition matches

Each candidate was compared with the archived values that lie on DWD's 0.1 grid, which are the measured ones. A station-day matches if the values differ by at most 0.05. The table shows the best candidate and the runner-up; all 24 scores are in `results/weather_candidates.csv`.

| Variable | Definition | Matching station-days | Reproduced (≥ 95%) |
|---|---|---|---|
| temperature | same day, 50% rule by year | **99.2%** | yes |
| | same day, 50% rule pooled | 98.2% | |
| wind speed | same day, 50% rule by year | **99.2%** | yes |
| | same day, 50% rule pooled | 97.6% | |
| precipitation | same day, by year, all precipitation stations | **97.7%** | yes |
| | same day, pooled, all precipitation stations | 96.5% | |
| | same day, by year, climate stations only | 80.2% | |

Shifting the day by one in either direction matches 2% of temperatures, 4% of wind speeds and 42–43% of precipitation values (many of these are dry days on both dates).

"By year" also means that the fill regressions are estimated within a year, because the plan ties the two choices together. The archive's fill-ins are too few to say which sample the authors used for them.

## Where the values do not match

| Variable | 2018 | 2019 | 2022 |
|---|---|---|---|
| temperature | 98.8% | 98.9% | 99.8% |
| wind speed | 100.0% | 100.0% | 97.7% |
| precipitation | 98.0% | 97.5% | 97.8% |

- **Temperature and precipitation: another station.** For every station-year, some DWD station within 75 km reproduces at least 95% of the archived days. It is the rule's primary station in 99.1% of station-years for temperature and 94.9% for precipitation. In the others the archive uses a different nearby station: 11 station-years for temperature and 61 for precipitation. By state network, the lowest shares are Brandenburg for temperature (88.5%) and Rhineland-Palatinate for precipitation (82.9%).
- **Wind speed: other values.** The rule picks the archive's station in every station-year. The differences fall almost entirely in July to September 2022 (not in the plan: breakdown by month and size). There, 99% of them are 0.1 m/s, nearly always with DWD's current value the higher one. This fits a later correction by DWD, which cannot be confirmed from the current files. May and June, the months of the main estimate, are not affected.

Stations and networks are in `results/weather_mismatches.csv`, and the station-year comparison is in `results/weather_source_stations.csv`.

## Fill-ins

These are the archived values off the 0.1 grid. The plan set no threshold for them.

| Variable | Archived | Also rebuilt | Within 0.05 | Median abs. difference | 95th percentile |
|---|---|---|---|---|---|
| temperature (°C) | 552 | 452 | 7.1% | 0.32 | 0.84 |
| wind speed (m/s) | 2,125 | 2,028 | 6.3% | 0.44 | 1.75 |
| precipitation (mm) | 1,126 | 968 | 10.0% | 0.27 | 4.97 |

The rebuilt fill-ins are close in size but not equal. The paper does not state the estimation sample or the exact sequence of regressions.

## Stations without weather

Eight cases in which the archive has no value of a variable in any year (`results/weather_without.csv`). For three of them the rule finds no eligible station either (station 430 for temperature and wind speed, station 435 for temperature). For the other five (stations 133 and 157) it finds one to seven eligible stations, so the rebuilt panel has weather where the archive has none. The plan's counts were one higher for temperature, precipitation and wind speed because they include station 300.

## The two precipitation products

At the 492 stations with both a climate and a precipitation file, the two products agree on all 388,777 station-days where both have a value. The precipitation file has 1,237 more values. The choice of product therefore does not matter; the extra stations do.

## Checks W1–W3

Each check reruns an archived regression with only the named variables replaced (`results/weather_checks.csv`). Standard errors are clustered by district.

| Check | Estimate | SE | Station-days |
|---|---|---|---|
| Archived index and weather (Table 1, column 1) | −0.0877 | 0.0207 | 21,926 |
| **W1:** archived index, rebuilt weather | −0.0881 | 0.0204 | 22,056 |
| **W2:** as W1, gaps not filled | −0.0908 | 0.0208 | 21,705 |
| Rebuilt index, archived weather (R1 in [panel_rebuild.md](panel_rebuild.md)) | −0.0828 | 0.0201 | 21,908 |
| **W3:** rebuilt index, rebuilt weather | −0.0831 | 0.0198 | 22,038 |

| Outcome | Archived | **W3:** rebuilt pollutant and weather |
|---|---|---|
| log PM10, 5 a.m.–8 p.m. | −0.1155 (0.0260) | −0.1208 (0.0251) |
| log PM2.5, 5 a.m.–8 p.m. | −0.1536 (0.0407) | −0.1356 (0.0399) |
| log NO₂, 5 a.m.–8 p.m. | −0.1126 (0.0194) | −0.1110 (0.0189) |

The samples differ slightly because the rebuilt weather covers a few more station-days. The pollutant-specific estimates use different samples; on matched station-days, the two PM effects are statistically indistinguishable.

## What this means

- Every pollution and weather variable in the headline regression can be rebuilt from public data with code that re-runs. School holidays, public holidays and fuel prices still come from the authors' package.
- The same code and files give weather controls for earlier years.

## Credit

- **Weather data:** Deutscher Wetterdienst (DWD), Climate Data Center: daily station observations for Germany, [CC BY 4.0](https://opendata.dwd.de/climate_environment/CDC/Terms_of_use.txt). This project matches, fills and reshapes them.
- **Matching method:** Gohl and Schrauth's working paper (CEPA Discussion Paper 50, footnote 14), which follows Auffhammer and Kellogg (2011, *American Economic Review*).
- **Archived values and specifications:** Gohl and Schrauth's replication package (Mendeley Data, DOI 10.17632/hvk9hknxcm.1, CC BY 4.0).

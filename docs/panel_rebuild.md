# Rebuilding the daily panel from UBA hourly data: results

This note reports the rebuild set out in [panel_rebuild_plan.md](panel_rebuild_plan.md), which was committed before any hourly data were downloaded. It reports everything the plan lists. The breakdown by state network and the empty-response list were not named in the plan; they are labelled where they appear.

Code: `src/nine_euro/rebuild.py` (run `python -m nine_euro.rebuild` from the repository root with `src/` on the Python path). Outputs: `results/rebuild_*.csv`. Tests: `tests/test_rebuild.py`, `tests/test_rebuild_results.py`.

## Summary

- **How the authors built their daily values.** For every pollutant, one definition fits clearly best:
  - daily maxima over all 24 hours;
  - daytime means over the hours starting 5:00 to 19:00;
  - UBA's timestamps as delivered (fixed CET, no summer time);
  - no minimum number of hours.
- **2018 and 2019 match.** Every variable matches the archive on at least 98.7% of station-days. Where both values exist, no daily maximum differs by more than rounding. The remaining days are mostly station-years for which UBA's API now returns no data.
- **2022 partly differs.** Under the plan's rule, NO₂ and O₃ count as reproduced (97–98% over all years) and PM10 and PM2.5 do not (83–89%). Almost all non-matching days are in 2022. They come as whole station-years, are spread evenly over the months, and cluster by state network. This pattern fits a revision of the 2022 data by some state networks after the authors downloaded them. It cannot be confirmed from the API, which serves only the current version.
- **The headline estimate holds on the rebuilt panel.** The rebuilt index gives −0.0828 (SE 0.0201), next to the archived −0.0877 (0.0207). The three log-pollutant estimates of Table A.8 also move by less than half a standard error.

## Data

- **Downloaded:** 3,560 requests to UBA's API on 13 and 15 December 2026: hourly means of PM10, O₃, NO₂ and PM2.5 for 2018, 2019 and 2022, January to September. Each response's SHA-256 is recorded in `data/uba_manifest.csv`. The raw files are not in Git.
- **Empty responses:** 57, listed in `results/rebuild_empty_responses.csv` (not named in the plan):
  - 45 come from five candidate stations (DEBE095, DEBE108, DEBE119, DEBE127, DEBY201) that have no data in these years.
  - 12 come from name-matched stations: DEBB127 (all pollutants, 2019 and 2022), DEBW099 (O₃, 2018 and 2019), DEBW118 (O₃, 2019) and DETH040 (NO₂, 2018).
- **Values:** UBA returns whole µg/m³, so a rebuilt value can differ from the archived one by up to 0.5 µg/m³ from rounding alone. The plan therefore counts a station-day as matching if the two differ by at most 0.5 µg/m³ (plus 10⁻⁴ for float32 storage).

## Which definition matches

Each archived variable was compared with every candidate in the plan on the 417 name-matched stations: 16 for maxima, 12 for daytime means and 4 for 24-hour means. All 128 scores are in `results/rebuild_candidates.csv`. The selected definitions:

| Variable | Definition | Matching station-days | Median abs. difference (µg/m³) | Reproduced (≥ 95%) |
|---|---|---|---|---|
| `maxno2` | max, 24 h | 97.8% | 0.25 | yes |
| `no2day` | mean, hours 5–19 | 97.7% | 0.05 | yes |
| `no2` | mean, 24 h | 97.6% | 0.04 | yes |
| `maxo3` | max, 24 h | 97.3% | 0.25 | yes |
| `o3day` | mean, hours 5–19 | 97.0% | 0.05 | yes |
| `o3` | mean, 24 h | 96.9% | 0.04 | yes |
| `maxpm10` | max, 24 h | 88.5% | 0.29 | no |
| `pm10day` | mean, hours 5–19 | 89.3% | 0.06 | no |
| `pm10` | mean, 24 h | 89.2% | 0.05 | no |
| `maxpm25` | max, 24 h | 83.4% | 0.28 | no |
| `pm25day` | mean, hours 5–19 | 85.9% | 0.07 | no |
| `pm25` | mean, 24 h | 85.8% | 0.05 | no |

All use fixed CET and no completeness rule. The choice is not close:
- **Clock.** The same window in local time matches far less often (`no2day` 67.4%, `o3day` 39.3%).
- **Maxima.** Taken over the daytime window, they match on 47–82% of station-days instead of 83–98%.
- **Completeness.** Requiring 75% of hours lowers every share, because the archive has values on days with fewer hours.

The daytime mean therefore covers the 15 hours from 5:00 to 20:00 CET. The pilot's finding that the authors used UBA's calendar day without a summer-time shift holds for the full panel.

## Where the definitions do not match

The plan asks for the non-matching days by station, month and year; all three are in `results/rebuild_mismatches.csv`.

**By year** (daytime means; the maxima and 24-hour means look the same):

| Variable | 2018 | 2019 | 2022 |
|---|---|---|---|
| `no2day` | 99.7% | 99.7% | 93.6% |
| `o3day` | 99.5% | 98.8% | 92.9% |
| `pm10day` | 99.9% | 99.5% | 68.7% |
| `pm25day` | 99.9% | 99.2% | 67.6% |

- **2018 and 2019.** Across all twelve variables, at least 98.7% of station-days match. For the daily maxima, no station-day with both values present differs by more than the tolerance. What remains is missing values, mostly the station-years with empty responses listed above. Daytime and 24-hour means differ by more than the tolerance on 23 to 186 station-days per variable and year.
- **2022, by month.** The share barely moves over the year. From January to September it stays between 93.1% and 94.0% for `no2day`, and between 65.8% and 70.4% for `pm10day`.
- **2022, by station.** Stations mostly match either almost fully or hardly at all. Station-years with less than half their days matching: 110 for `pm10day`, 82 for `pm25day`, 23 for `no2day` and 16 for `o3day`.
- **2022, by state network** (descriptive, not named in the plan; the network is read from the UBA station code):

| Network | `pm10day` | `pm25day` | `no2day` | `o3day` |
|---|---|---|---|---|
| Baden-Württemberg (BW) | 29.2% | 21.8% | 44.3% | 49.2% |
| Brandenburg (BB) | 5.0% | 62.8% | 95.8% | 93.5% |
| Thuringia (TH) | 20.4% | 6.2% | 99.6% | 98.6% |
| Schleswig-Holstein (SH) | 33.6% | 46.7% | 98.6% | 98.4% |
| Lower Saxony (NI) | 92.2% | 34.0% | 99.6% | 100.0% |
| North Rhine-Westphalia (NW) | 56.3% | 81.1% | 99.7% | 99.6% |
| Hamburg (HH) | 59.2% | 75.0% | 99.4% | 99.6% |
| Mecklenburg-Western Pomerania (MV) | 68.8% | 89.2% | 99.2% | 98.9% |
| Rhineland-Palatinate (RP) | 73.9% | 91.5% | 99.8% | 100.0% |
| Saarland (SL) | 100.0% | 100.0% | 92.8% | 74.5% |
| Hesse (HE) | 100.0% | 59.1% | 100.0% | 99.9% |
| Saxony-Anhalt (ST) | 92.6% | 87.8% | 99.8% | 98.4% |
| Federal network (UB) | 72.3% | 89.4% | 99.1% | 99.8% |
| Berlin, Bavaria, Bremen, Saxony (BE, BY, HB, SN) | 99.0–100% | 97.5–100% | 99.4–100% | 98.6–100% |

**Reading.** UBA's hourly data come from the measurement networks of the federal states and of UBA itself. Whole station-years that differ, grouped by network and evenly spread over the months, fit a revision of 2022 data by some networks between the authors' download and this one.
- **Direction.** The differences go both ways. Averaged over a network's 2022 station-days, the rebuilt daytime means lie between 1.13 µg/m³ below the archived ones (PM2.5, Baden-Württemberg) and 1.51 µg/m³ above them (PM10, Brandenburg). Across all 2022 station-days the mean signed difference is small (−0.10 to +0.05 µg/m³), so there is no uniform shift.
- **What cannot be checked.** UBA's API serves only the current version of the data, so the revision cannot be confirmed from it. Whether another public copy keeps the earlier 2022 values has not been checked.

## The five stations matched only to candidates

Each of the five stations has exactly one candidate with data in these years, and it matches (`results/rebuild_stations.csv`). The other candidates returned no data, so the choice was in effect forced. The match shares confirm it.

| statid | Station (authors' spelling) | UBA station | Matching station-days |
|---|---|---|---|
| 36 | Berlin Silbersteinstrae | DEBE063 | 99.97% |
| 42 | Berlin Mariendorfer Damm | DEBE069 | 99.85% |
| 133 | Bad Hindelang/Oberjoch | DEBY122 | 95.83% |
| 166 | Linden/Leihgestern | DEHE042 | 99.96% |
| 306 | Westpfalz-Waldmohr | DERP013 | 99.89% |

## Rebuilt indices

The indices are rebuilt from the rebuilt daily maxima with the CAQI grid. The PM10 rule found in the archive is applied: the sub-index is missing for maxima from 180 to 400 µg/m³, and the index is 0 if nothing else is measured. Agreement with the archive (`results/rebuild_index_agreement.csv`):

| Index | Station-days (archived / rebuilt) | Median abs. difference | Within 1 point | Within 2 points |
|---|---|---|---|---|
| `aqi` (traffic) | 108,501 / 108,372 | 0.17 | 95.2% | 97.8% |
| `aqiback` (background) | 214,732 / 213,909 | 0.13 | 97.3% | 98.4% |

## Checks R1–R3

Each check reruns an archived regression with only the outcome replaced (`results/rebuild_checks.csv`). The index checks use Table 1, column 1; the pollutant checks use Table A.8, columns 1–3. Standard errors are clustered by district (`kreis`), as in the archived specifications.

| Check | Estimate | SE | Station-days |
|---|---|---|---|
| Archived index | −0.0877 | 0.0207 | 21,926 |
| **R1:** rebuilt index | −0.0828 | 0.0201 | 21,908 |
| **R2:** rebuilt index, CAQI grid throughout | −0.0837 | 0.0200 | 21,908 |
| **R3:** rebuilt index, local time | −0.0869 | 0.0208 | 21,909 |

| Outcome | Archived | Rebuilt, fixed CET | **R3:** rebuilt, local time |
|---|---|---|---|
| log PM10, 5 a.m.–8 p.m. | −0.1155 (0.0260) | −0.1211 (0.0253) | −0.1198 (0.0249) |
| log PM2.5, 5 a.m.–8 p.m. | −0.1536 (0.0407) | −0.1368 (0.0398) | −0.1333 (0.0393) |
| log NO₂, 5 a.m.–8 p.m. | −0.1126 (0.0194) | −0.1119 (0.0192) | −0.1084 (0.0191) |

- **R1.** The rebuilt index gives an estimate 0.005 smaller in absolute value than the archived one, about a quarter of a standard error. The sample is 18 station-days smaller, because UBA now returns no data for a few station-years.
- **R2.** Giving every PM10 maximum its sub-index changes the estimate by less than 0.001.
- **R3.** Moving every window to local time changes the estimates by 0.001 to 0.004. The selection above shows that the archive uses fixed CET, so R3 is a sensitivity check and not an alternative reading.
- **Pollutants.** With the rebuilt daytime means, the NO₂ estimate is almost unchanged. The PM10 and PM2.5 estimates move by 0.2 and 0.4 standard errors, consistent with the 2022 PM differences above. The pollutant-specific estimates use different samples; on matched station-days, the two PM effects are statistically indistinguishable.

## What this means

- The daily panel can be rebuilt from public UBA data with code that re-runs. For 2018 and 2019 it reproduces the archive to within rounding.
- For 2022, UBA's current data differ from the archived values at some state networks, mostly for particulate matter. The published estimates do not depend on which version is used: the headline and the NO₂ estimate barely move, and the PM estimates move by less than half a standard error.
- Work that extends the panel to other years can use the rebuilt definitions. It should take all years, 2022 included, from the same download, so that every year is in UBA's current version.

## Credit

Daily values and regression specifications are from Gohl and Schrauth's replication package (Mendeley Data, DOI 10.17632/hvk9hknxcm.1, CC BY 4.0). Hourly data are from the German Environment Agency (Umweltbundesamt), with data from the measurement networks of the federal states and the federal government.

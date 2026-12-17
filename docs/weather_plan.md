# Rebuilding the weather controls from DWD data: plan

This plan was committed before any weather data were downloaded and before any weather value was rebuilt. Everything it lists will be reported. Anything added later will be labelled as not part of the plan.

## Why

Every archived regression controls for daily temperature, wind speed and precipitation, and for their squares. The replication package contains these values but not how they were built. Rebuilding them from public data serves two purposes:
- it documents the step in code that re-runs;
- it lets later work (P3) build the same controls for years the archive does not cover.

## What the authors describe

The replication package does not contain the weather construction, and its readme does not mention weather. The only description available here is in the working paper (CEPA Discussion Paper 50, Section 3.1 and footnote 14):
- **Variables.** Daily mean temperature, daily mean wind speed and total daily precipitation, from "about 3.000 stations" of the DWD Climate Data Center.
- **Matching**, following Auffhammer and Kellogg (2011):
  - For each air-quality station, the ten closest weather stations by Vincenty distance, within 75 km and with an elevation difference of at most 200 m.
  - The *primary station* is the closest of these with more than 50% non-missing observations. Its values are used.
  - Missing values of the primary station are filled with predictions from a regression of its observed values on those of the nine other closest stations. Where one of the nine is missing on a day, the regression is repeated with the eight closest, and so on.
- **Coverage.** About 99% of pollution observations are matched to weather.

## What the archive shows

These facts come from `air_pollution.dta` (323,253 station-days). No download was needed. They are checked in `tests/test_weather_inputs.py`.
- **Variables.** `temperature`, `windspeed` and `niederschlag` are labelled as the daily average temperature, the daily average wind speed and the total daily precipitation. `tempsq`, `windsq` and `rainsq` are their squares.
- **Most values are single-station measurements.** DWD reports daily values to 0.1 (°C, m/s, mm). Of the station-days with a value, 99.8% of temperatures, 99.7% of precipitation values and 99.3% of wind speeds are multiples of 0.1.
- **The rest look like regression fill-ins.** The values off the 0.1 grid are 552 temperatures (26 stations), 1,126 precipitation values (87 stations) and 2,125 wind speeds (185 stations). Three precipitation values are slightly negative (down to −0.0012 mm), which only a prediction can produce. This fits footnote 14.
- **Missing values.** Temperature is missing on 3,263 station-days (1.0%), precipitation on 1,689 (0.5%) and wind speed on 4,454 (1.4%). Five stations have no temperature in any year, two no precipitation and four no wind speed. This fits stations with no eligible weather station nearby.
- **The weather station is chosen per variable.** Station pairs that share a series (equal values on at least 95% of at least 100 common days):

  | Variable | Pairs | Stations sharing with at least one other |
  |---|---|---|
  | temperature | 369 | 266 |
  | precipitation | 259 | 211 |
  | wind speed | 697 | 325 |

  Of the 369 pairs that share temperature, 334 also share wind speed and 241 also share precipitation. So the station that supplies a variable can differ between variables. This fits applying footnote 14's rule to each variable separately: a station with many missing wind values can be primary for temperature but not for wind. The plan applies the rule per variable.
- **Coordinates and altitude.** Longitude and latitude of each monitoring station come from UBA's station list (`pilot/raw/stat2022.json`, pinned by hash), through `results/station_crosswalk.csv`. UBA's list has no altitude, so altitude comes from the archive's `station_altitude`. It is missing only for statid 300, which is unmatched and outside every regression sample.

## Data

- **Source.** DWD Climate Data Center open data, daily station observations, `historical/` folders:
  - `daily/kl/` (climate stations): `TMK` (daily mean temperature, °C), `FM` (daily mean wind speed, m/s), `RSK` (daily precipitation height, mm), with their quality levels `QN_4` and `QN_3`;
  - `daily/more_precip/` (precipitation stations): `RS` (daily precipitation height, mm), with quality level `QN_6`;
  - the station lists `KL_Tageswerte_Beschreibung_Stationen.txt` and `RR_Tageswerte_Beschreibung_Stationen.txt`: station id, first and last date, altitude, latitude, longitude, name and state.
- **Why `historical/`.** DWD's quality control is complete there, and values stay fixed within each annual version. `recent/` holds only the last 500 days, with quality control not complete. All of 2018–2022 is in `historical/`.
- **Requests.** Every station file whose period overlaps 1 January 2018 to 30 September 2022, in both folders, plus the two station lists. As listed on 18 December 2026, that is:
  - 586 climate-station files (230 MB);
  - 2,287 precipitation-station files (230 MB), 493 of them for stations that also have a climate file, so 2,380 stations in all;
  - about 2,875 files and 470 MB in total.

  Each file holds a station's whole record, so the same files also cover earlier years.
- **The authors' station count.** The climate network alone has 586 stations with data in the period; together with the precipitation network there are 2,380. The paper's "about 3.000" is closer to the second figure. Both are therefore candidates for precipitation (below).
- **Pinning.** `data/dwd_manifest.csv` records each file's SHA-256 as received, its URL and its download time. The raw files stay out of Git. DWD corrects `historical/` data in its annual version changes, so the rebuild is tied to the download date.
- **Code.** `src/nine_euro/dwd_download.py` downloads; `src/nine_euro/weather.py` matches and rebuilds.
- **Missing values.** DWD codes them −999. The reader treats −999 as missing and stops if wind speed or precipitation has any other negative value (temperatures can be negative).

Values in `historical/` may differ from those the authors downloaded: data less than 500 days old had not been quality-controlled, and older data can be corrected in a version change. Any differences will be reported by year. Whether they come from revisions cannot be confirmed from the current files.

## The matching rule as implemented

For each monitoring station and each variable separately:
1. **Eligible stations.** DWD stations that report the variable, lie within 75 km (Vincenty's formula on the WGS84 ellipsoid) and differ in altitude by at most 200 m. Coordinates and altitude come from DWD's station lists. Keep the ten closest.
2. **Primary station.** The closest eligible station with more than 50% non-missing values in the window (see the candidates).
3. **Filling gaps.** On days when the primary station has no value, the value is predicted by OLS with a constant:
   - the outcome is the primary station's value, and the predictors are the values of the other eligible stations, the nine closest at first;
   - the regression is estimated on the window's days on which the primary station and all predictors have values, and predicts the days on which all predictors have values;
   - days still missing are then filled with the farthest predictor dropped, and so on down to one predictor;
   - a step needs at least 30 estimation days, otherwise it is skipped (this minimum is our choice; the paper gives none);
   - predictions are not truncated: the archive has negative precipitation values.
4. **No eligible station.** The variable is missing for that monitoring station.

## Candidate definitions and how one is chosen

Footnote 14 leaves three choices open. Each candidate is compared with the archive:

| Choice | Candidates |
|---|---|
| Day alignment | the archive's day D takes DWD's value for D, for D+1, or for D−1 |
| Window for the 50% rule and the fill regressions | 1 January to 30 September of 2018, 2019 and 2022 pooled; each year separately |
| Precipitation stations | climate stations only (`RSK`); all precipitation stations (`RS`), plus `RSK` for climate stations without a precipitation file |

This gives six candidates for temperature and wind speed, and twelve for precipitation.

**Match.** A station-day matches if the rebuilt and archived values differ by at most 0.05 (half DWD's reporting unit), plus 10⁻⁴ for float32 storage.

**Selection.** Selection and acceptance use the archived values on the 0.1 grid, i.e. those that are measurements.
- For each variable, the candidate with the highest share of matching station-days is selected. Ties go to the smaller median absolute difference.
- The match share and median difference of every candidate will be reported.

**Acceptance.** A variable counts as reproduced if at least 95% of those station-days match under the selected candidate. The remaining days will be reported by station, state network and year. This threshold is a judgement call, fixed here, and is the same as in the panel rebuild.

**Fill-ins.** On the archived values off the 0.1 grid, the rebuilt values will be compared with the archive: the share within 0.05, and the median and 95th-percentile absolute difference. There is no acceptance threshold, because the paper does not pin down the regression sample.

**Diagnostics** (reported whatever they show):
- **Which station the archive used.** For each monitoring station, variable and year: the DWD station within 75 km whose values, under the selected day alignment, equal the archive on the most measured days. This ignores the altitude and 50% rules. Reported:
  - the share of station-years for which such a station matches at least 95% of days;
  - the share for which it is the rule's primary station.

  This separates "the rule picks another station" from "DWD's values have changed".
- **Stations without weather.** For the stations with no value of a variable in any year (five for temperature, two for precipitation, four for wind speed): whether the rule finds no eligible station.
- **Precipitation sources.** For stations with both a climate and a precipitation file: how often `RSK` and `RS` agree.

## Checks on the rebuilt weather

Each check reruns Table 1, column 1 with only the named variables replaced. Standard errors are clustered by district (`kreis`), as in the archived specification.

1. **W1:** the archived index; all six weather terms rebuilt under the selected candidates, gaps filled. Shown next to the archived −0.0877 (0.0207).
2. **W2:** W1 without filling gaps. Days on which a primary station has no value drop out. This shows how much the fill-ins matter.
3. **W3:** the fully rebuilt panel: the rebuilt index (R1 in [panel_rebuild.md](panel_rebuild.md)) with rebuilt weather. Also the three log-pollutant models of Table A.8, with rebuilt daytime means and rebuilt weather.

## Not in this plan

- **Hourly DWD data.** If the daily values do not reproduce the archive, no hourly candidates will be tried under this plan. That would need a new plan.
- **Other years.** P3 gets its own plan, covering years, fuel prices and school holidays. It will reuse this code and these files.
- **Other weather variables or sources.** Humidity, wind direction, boundary-layer height, and gridded products such as HYRAS or ERA5 are not in the authors' models.

## Credit

- **Weather data.** Deutscher Wetterdienst (DWD), Climate Data Center (CDC): daily station observations for Germany, from the climate and precipitation networks, licensed under [CC BY 4.0](https://opendata.dwd.de/climate_environment/CDC/Terms_of_use.txt).
- **Matching method.** Gohl and Schrauth's working paper (CEPA Discussion Paper 50, footnote 14), which follows Auffhammer and Kellogg (2011, *American Economic Review*).

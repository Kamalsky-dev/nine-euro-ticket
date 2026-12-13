# Rebuilding the daily panel from UBA hourly data: plan

This plan was committed before the hourly data were downloaded and before any daily value was rebuilt. Everything it lists will be reported. Anything added later will be labelled as not part of the plan.

## Why

The archived panel (`air_pollution.dta`) gives daily station values but not how they were built from hourly measurements. Rebuilding them from public data serves two purposes:
- it documents each step in code that re-runs;
- it lets later work (P3) extend the panel to years the archive does not cover.

## What is already established

These facts come from the archived data and the pilot's cached files. No new download was needed.

**Index construction** (`src/nine_euro/caqi.py`, `tests/test_p2_inputs.py`):
- Each sub-index (`nmax*`) is the hourly CAQI grid applied to the daily maximum hourly concentration (`max*`), interpolated linearly and capped at 100. This holds for all 944,322 station-day values of NO₂, PM10, PM2.5 and O₃, within float32 precision.
- The station index is min(100, maximum of the sub-indices). Given the archived sub-indices, this reproduces `aqi` and `aqiback` on every station-day.
- Two exceptions in the archived data:
  - The PM10 sub-index is missing when the daily maximum lies between 180 and 400 µg/m³ (553 station-days). Above 400 it is 100, as the grid gives. This is consistent with the cap applied at 400 µg/m³, NO₂'s top breakpoint, rather than at 180 µg/m³, PM10's. On these days the index comes from the other pollutants. In the May–June samples without school holidays, this affects 14 of 22,069 traffic and 45 of 43,694 background station-days.
  - Where PM10 is then the only pollutant measured, the index is 0 (6 station-days). Its log is missing, so these days leave every log regression.

**Station crosswalk** (`src/nine_euro/crosswalk.py`, `results/station_crosswalk.csv`):
- 417 of the 423 stations match exactly one UBA station by name. The authors' names lack all umlauts and ß, so both sides are compared with non-ASCII characters removed.
- Five stations have candidate UBA stations, to be resolved by comparing data:
  - two Berlin traffic stations, each with two UBA stations on the same street at different house numbers;
  - Bad Hindelang/Oberjoch;
  - Linden/Leihgestern;
  - Westpfalz-Waldmohr.
- One station (statid 300) has no name or state. Its 20 station-days are all in September 2022, outside every regression sample, so it is left unmatched.
- For Koblenz-Friedrich-Ebert-Ring, UBA's 2022 metadata say background and the authors say traffic. The authors' classification is kept.

**Source and day boundary.** The pilot cached hourly NO₂ and PM10 for two Berlin stations in this panel (DEBE034, background; DEBE065, traffic). For 2019 and 2022, means and maxima over UBA's calendar day as delivered (hours starting 00:00 to 23:00, fixed CET) were compared with the archived values:
- They differ by a median of 0.04 µg/m³ for means and 0.25 for maxima. Across all 1,091 compared station-days per pollutant, means never differ by more than 0.21 and maxima by more than 0.5.
- These differences are what rounding to whole numbers produces. UBA's API returns whole µg/m³, while the archived values imply hourly data with decimals.
- The authors therefore appear to have used the same measurements, unrounded, and UBA's calendar day without a daylight-saving shift.

## Data

- **Source.** UBA's public API: hourly means (scope 2) of PM10 (component 1), O₃ (3), NO₂ (5) and PM2.5 (9). The component numbers are checked against UBA's component list before the download.
- **Coverage.** 2018, 2019 and 2022, January to September, as in the archive.
- **Requests.** One per UBA station, component and year, made only where the archive has values for that station, pollutant and year, plus all candidate stations. That is 3,560 requests for 427 UBA stations: about 1.3 GB as received and about 150 MB stored compressed.
- **Pinning.** `data/uba_manifest.csv` records each response's SHA-256 as received, its URL and its download time; the raw files stay out of Git. UBA revises its data, so the rebuild is tied to the download date.
- **Code.** `src/nine_euro/uba_download.py`.

Because the API rounds to whole µg/m³, an exact match with the archive is not expected. Rounding moves a mean or a maximum of the same hours by at most 0.5 µg/m³. Larger differences therefore point to different hours, a different station or revised data, not to rounding. The European Environment Agency may publish the same hourly series unrounded; that has not been checked and is not part of this plan.

## Candidate definitions and how one is chosen

For each daily variable used in the archived regressions, a fixed set of candidates is compared with the archive:

| Archived variable | Candidates |
|---|---|
| `max*` (daily maximum, feeds the index) | maximum over the 24 hours; maximum over the 5 a.m.–8 p.m. window (as defined in the next row) |
| `*day` (5 a.m.–8 p.m. mean; Table A.8 and Tables.do:949) | mean over hours starting 5–19 (15 values), 5–20 (16 values) or 4–19 (16 values) |
| `no2`, `pm10`, `pm25`, `o3` (24-hour mean, used here as a check) | mean over the 24 hours |

Each candidate is computed in two ways:
- **Clock:** UBA's timestamps as delivered (fixed CET), or local time (Europe/Berlin, with summer time).
- **Completeness:** no minimum number of hours, or at least 75% of the window's hours present.

**Selection rule.** A station-day matches if the rebuilt and archived values differ by at most 0.5 µg/m³, plus 10⁻⁴ for float32 storage.
- For each variable, the candidate with the highest share of matching station-days on the 417 name-matched stations is selected; ties go to the smaller median absolute difference.
- The match share and median difference of every candidate will be reported.

**Acceptance.**
- A variable counts as reproduced if at least 95% of station-days match under the selected definition. The remaining days will be reported by station, month and year. These thresholds are judgement calls, fixed here.
- A candidate station is accepted for one of the five unresolved stations if at least 90% of that station's days match and no other candidate also reaches 90%.
- Indices are then rebuilt from the rebuilt maxima with `caqi.py`.

## Checks on the rebuilt panel

These will be run once the panel is rebuilt, and all reported whatever they show. Each uses the authors' covariates, fixed effects and sample rules (Table 1, column 1), with only the outcome replaced.

1. **R1:** the headline estimate on the rebuilt log index, next to the archived −0.0877 (0.0207).
2. **R2:** R1 with the PM10 sub-index from the CAQI grid throughout, so that days with a PM10 maximum between 180 and 400 µg/m³ get their sub-index.
3. **R3:** R1 and the three pollutant estimates of Table A.8 with the windows in the other clock. If the archive turns out to use fixed CET, this means local time; in summer, a window of 5 a.m.–8 p.m. CET is 6 a.m.–9 p.m. local time.

## Not in this plan

- **DWD weather.** It gets its own short plan before any run. The working paper (CEPA DP 50, footnote 14) describes the matching, following Auffhammer and Kellogg: stations within 75 km and 200 m altitude.
- **The rush-hour variables** (`*peak`, `*npeak`). They are in the archive but not in any archived regression.

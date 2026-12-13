# Working paper and journal version

Gohl and Schrauth first circulated the study as a working paper, *Ticket to Paradise? The Effect of a Public Transport Subsidy on Air Quality*, CEPA Discussion Paper 50, University of Potsdam, August 2022 ([doi:10.25932/publishup-55846](https://doi.org/10.25932/publishup-55846)). The journal version appeared in the Journal of Urban Economics in 2024. This note sets out how the two differ.

The journal side here is the published replication package, not the article text: its `Tables.do` names the article table that each archived table corresponds to (see [replication.md](replication.md)). Working-paper numbers are copied from its tables. Journal numbers are the archived tables, which this repository reproduces.

## Specification

| | Working paper (2022) | Journal package (2024) |
|---|---|---|
| Outcome | log AQI at traffic stations | log AQI at traffic stations |
| Years | 2018, 2019, 2022 | 2018, 2019, 2022 |
| Months | May–June | May–June, plus May–July and May–August windows, and an August–September comparison |
| School-holiday days | kept, with an indicator | dropped |
| Time fixed effects | year, day of week, June dummy | state × year, state × month, day of week |
| Station fixed effects | yes | yes |
| Covariates | weekend and holiday indicators, weather in levels and squares, fuel prices by year | public holidays, weather in levels and squares, fuel prices by year |
| Standard errors | clustered by district | clustered by district |

The journal package also adds several analyses:
- regressions on AQI levels (Table A.3);
- Berlin traffic counts (Table A.1);
- station-specific time fixed effects (Table A.6);
- a pooled heterogeneity model with interaction terms (Table A.2);
- pollutant levels as well as logs (Table A.8).

## Estimates side by side

Coefficients on the June 2022 interaction. Standard errors are in parentheses, followed by the number of observations.

**Main estimate and placebo (May–June)**

| | Working paper | Journal package |
|---|---|---|
| Main specification | −0.0642 (0.0236), 24,103 · Table 1 col. 4 | −0.0877 (0.0207), 21,926 · Table 1 col. 1 |
| Placebo, 2019 as treatment year | 0.0154 (0.0144), 16,068 · Table 1 col. 5 | −0.0089 (0.0172), 14,523 · Table 1 col. 4 |

**Heterogeneity (Table 2 in both versions)**

| Subsample | Working paper | Journal package |
|---|---|---|
| Core of functional urban area (FUA) | −0.0863 (0.0233), 19,700 | −0.1095 (0.0208), 18,001 |
| Outside the core | 0.0095 (0.0610), 4,403 | −0.0062 (0.0441), 3,925 |
| FUA | −0.0708 (0.0219), 21,814 | −0.0985 (0.0206), 19,894 |
| Outside FUAs | 0.0033 (0.0965), 2,289 | −0.0172 (0.0690), 2,032 |
| High public-transport supply | −0.0791 (0.0403), 6,051 | −0.1019 (0.0418), 5,554 |
| Low public-transport supply | −0.0589 (0.0270), 18,052 | −0.0836 (0.0242), 16,372 |
| Weekends | 0.0259 (0.0387), 6,840 | 0.0101 (0.0391), 6,211 |
| Weekdays | −0.1020 (0.0248), 17,263 | −0.1244 (0.0218), 15,715 |
| Background stations | 0.0101 (0.0155), 46,914 | −0.0241 (0.0113), 42,855 |

**Dropping days around 1 June 2022**

| Days dropped on each side | Working paper (Table A.3) | Journal package (`dropobs.tex`) |
|---|---|---|
| none | −0.0642 (0.0236), 24,103 | −0.0877 (0.0207), 21,926 |
| one | −0.0645 (0.0241), 23,837 | −0.0876 (0.0213), 21,660 |
| two | −0.0630 (0.0242), 23,572 | −0.0829 (0.0211), 21,395 |

**Individual pollutants, in logs**

| Pollutant | Working paper (Table A.4) | Journal package (Table A.8) |
|---|---|---|
| PM10 | −0.0511 (0.0231), 19,925 | −0.1155 (0.0260), 18,641 |
| PM2.5 | −0.1057 (0.0320), 12,179 | −0.1536 (0.0406), 11,476 |
| NO₂ | −0.0380 (0.0227), 23,142 | −0.1126 (0.0194), 21,562 |

The pollutant samples differ from one another, so these rows are not a ranking of pollutants.

**Alternative clusters.** In the working paper, Tables A.1 (station clusters) and A.2 (station-year clusters) show the same estimates and standard errors as Table 1. The journal package estimates both separately (Tables A.4 and A.5), and this repository reproduces them.

## Bridge from one specification to the other

Do the two headline estimates differ because of the data or because of the specification? To see which, `src/nine_euro/wp_bridge.py` runs a fixed set of six regressions on the distributed data, and all six are reported here:
- All use traffic stations in May and June of 2018, 2019 and 2022, with district clusters.
- The estimates are stored in `results/wp_bridge.csv`, and `tests/test_wp_bridge.py` checks them.

| Step | Specification | Estimate | N |
|---|---|---|---|
| W3 | Working paper's Table 1 column 3: station, year and day-of-week fixed effects, June dummy, fuel prices | −0.0991 (0.0236) | 24,279 |
| A | Working paper's main specification (Table 1 column 4) | −0.0647 (0.0234) | 24,135 |
| A2 | A without the school-holiday indicator | −0.0750 (0.0230) | 24,135 |
| B | A with school-holiday days dropped | −0.0797 (0.0228) | 21,926 |
| C | A with state × year and state × month fixed effects | −0.0629 (0.0210) | 24,135 |
| D | B and C combined, which is the journal specification | −0.0877 (0.0207) | 21,926 |

- **The data are close to the working paper's but not identical.** W3 and A come within about 0.001 of the working paper's estimates for the same specifications: −0.0980 (0.0237) with 24,268 observations, and −0.0642 (0.0236) with 24,103. The observation counts, however, differ by 11 and 32.
- **The school-holiday indicator.** The working paper lists "holidays" among its covariates without saying whether school holidays are included. A, which includes the school-holiday indicator, comes much closer to the working paper's estimate than A2, which leaves it out. This is consistent with the indicator having been included.
- **Dropping school-holiday days moves the estimate most.** It shifts the estimate from −0.065 (A) to −0.080 (B).
- **State-specific time effects.** On their own they change it little (C, −0.063). Combined with the holiday exclusion, they bring it to the journal's −0.088 (D).
- **Step D reproduces the journal package's Table 1 column 1 exactly.**

These steps show how the estimate responds to each specification choice on the same data. They do not say which specification is correct.

## What the working paper documents about the data

The working paper describes several construction steps that the replication package does not document. These matter for rebuilding the daily panel from raw sources:
- **Air-quality index.** The index follows the European Common Air Quality Index (Van den Elshout et al., 2014). Each pollutant's hourly concentration is mapped to a 0–100 sub-index, and a day's index is the highest hourly sub-index across pollutants, capped at 100. The index uses NO₂, PM10 and PM2.5 at traffic stations, with ozone added at background stations.
- **Weather.** Daily data from the German Weather Service (DWD) are matched to each air-quality station following Auffhammer and Kellogg (2011): the nearest weather station within 75 km and 200 m of elevation, with gaps filled from nearby stations.
- **Other inputs.**
  - Fuel prices: daily district means from the fuel-price transparency office (Markttransparenzstelle für Kraftstoffe).
  - Public-transport supply: district-level train and bus mileage per head, provided to the authors by the Federal Statistical Office.
  - Urban areas: the OECD definitions of functional urban areas.
  - Holiday dates: public online calendars.

Whether the distributed `aqi` and `aqiback` variables follow this description exactly will be checked when the panel is rebuilt from UBA's hourly data.

## Credit

Both versions are by Niklas Gohl and Philipp Schrauth. The working paper is © the authors and is cited here, not redistributed. The replication package is licensed under CC BY 4.0.

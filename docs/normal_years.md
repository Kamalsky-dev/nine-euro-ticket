# 2022 next to years without a ticket: results

This note reports the comparison set out in [normal_years_plan.md](normal_years_plan.md). The plan was committed before any data for other years were downloaded. Its amendment, which adds a comparison with fuel prices, came after the robustness results and before the download. The code and the input checks were committed before any estimate for another year was computed. Results that were not planned are labelled.

Code: `src/nine_euro/normal_years.py`, `eea.py` and `school_holidays.py`; run `python -m nine_euro.normal_years` from the repository root with `src/` on the Python path. Outputs: `results/normal_years_*.csv`. Tests: `tests/test_normal_years.py`.

## Summary

The published design compares the change from May to June 2022 with the same change in 2018 and 2019. Here the same model is estimated with each year from 2007 to 2019 as if it had had a ticket.

- **Primary result, by the plan's rule: declines of this size are common in years without a ticket, so this design cannot separate an effect of the ticket from normal variation.** For the air quality index without fuel prices, 2022 shows no decline at all (+0.013), and 9 of the 13 normal years have a lower value.
- **With fuel prices,** 2022 has the second-largest decline of the index (−0.137, after −0.197 in 2010). By the same rule, it is large but not outside what occurs without a ticket. This version has a known weakness: only weekly national prices exist for all years, and they are a poor substitute for the authors' daily prices.
- **NO₂** gives a similar picture: 2022 is third lowest of 14 without fuel prices and second lowest with them.
- **The change from May to June varies far more between years than the standard errors suggest.** Without fuel prices, the estimates for normal years have a standard deviation of 0.046, about four times the average standard error clustered by district (0.012). With fuel prices it is 0.113, about eight times (0.014).
- **Two secondary results put 2022 below every normal year, but each in one version only.** Without fuel prices, it is the extra NO₂ decline at traffic stations relative to background stations (−0.096; p = 0.071, the smallest value possible here). With fuel prices, 2022 is in the middle of the years for this outcome. For PM10 it is the other way round: 2022 is lowest with fuel prices, just below 2016, and fourth lowest without.

None of this shows that the ticket had no effect. It shows that one treated summer cannot be told apart from ordinary year-to-year variation with this design. The fuel-tax cut on the same dates is a separate problem that no comparison of years can solve.

![Estimates with each year as the treatment year](figures/normal_years.png)

The bars are 95% intervals with district clustering, and the dashed line marks the value for 2022. The two rows have different scales.

## Comparison A: the authors' design in every year

Every year is compared with the two years before it; 2022 is compared with 2018 and 2019. No fuel prices are included. Standard errors clustered by district are in brackets.

| Year | log index | log NO₂ | log PM10 | log PM2.5 | log NO₂, traffic minus background |
|---|---|---|---|---|---|
| 2007 | −0.005 (0.013) | +0.031 (0.013) | +0.008 (0.021) | – | +0.017 (0.017) |
| 2008 | +0.049 (0.013) | +0.100 (0.021) | +0.064 (0.015) | – | −0.001 (0.023) |
| 2009 | −0.000 (0.012) | −0.018 (0.015) | +0.056 (0.018) | – | +0.052 (0.018) |
| 2010 | −0.059 (0.012) | −0.048 (0.015) | −0.125 (0.021) | – | +0.021 (0.021) |
| 2011 | −0.092 (0.009) | −0.081 (0.009) | −0.210 (0.013) | – | −0.056 (0.014) |
| 2012 | +0.046 (0.014) | +0.075 (0.017) | +0.091 (0.014) | – | −0.031 (0.016) |
| 2013 | +0.004 (0.013) | −0.015 (0.015) | +0.078 (0.016) | – | +0.053 (0.016) |
| 2014 | +0.045 (0.011) | +0.014 (0.013) | +0.089 (0.014) | +0.086 (0.035) | −0.019 (0.017) |
| 2015 | +0.010 (0.011) | −0.004 (0.011) | +0.011 (0.014) | +0.095 (0.024) | −0.062 (0.016) |
| 2016 | −0.080 (0.012) | −0.056 (0.014) | −0.166 (0.016) | −0.192 (0.033) | +0.069 (0.020) |
| 2017 | −0.021 (0.009) | +0.008 (0.010) | +0.020 (0.014) | −0.109 (0.038) | +0.020 (0.015) |
| 2018 | −0.004 (0.009) | +0.009 (0.012) | −0.019 (0.014) | +0.052 (0.030) | +0.021 (0.016) |
| 2019 | +0.024 (0.013) | +0.021 (0.018) | +0.015 (0.015) | −0.027 (0.032) | −0.050 (0.023) |
| **2022** | **+0.013 (0.013)** | **−0.048 (0.012)** | **−0.025 (0.011)** | **+0.035 (0.020)** | **−0.096 (0.014)** |

PM2.5 has fewer than 30 traffic stations before 2014, so those years are left out, as planned. The pollutant-specific estimates use different samples; on matched station-days, the two PM effects are statistically indistinguishable ([robustness.md](robustness.md)).

**Where 2022 falls:**

| Outcome | 2022 | Normal years | Range of normal years | Rank of 2022 from the lowest | p, two-sided | p, one-sided | Normal years at least as low |
|---|---|---|---|---|---|---|---|
| log index | +0.013 | 13 | −0.092 to +0.049 | 10 of 14 | 0.643 | 0.714 | 9 |
| log NO₂ | −0.048 | 13 | −0.081 to +0.100 | 3 of 14 | 0.357 | 0.214 | 2011, 2016 |
| log PM10 | −0.025 | 13 | −0.210 to +0.091 | 4 of 14 | 0.643 | 0.286 | 2010, 2011, 2016 |
| log PM2.5 | +0.035 | 6 | −0.192 to +0.095 | 4 of 7 | 0.857 | 0.571 | 2016, 2017, 2019 |
| log NO₂, traffic minus background | −0.096 | 13 | −0.062 to +0.069 | 1 of 14 | 0.071 | 0.071 | none |

- **How to read the p-values.** They are the share of all years, 2022 included, with an estimate at least as large (two-sided: in absolute value; one-sided: at least as negative). With 13 normal years, none can be below 1/14 = 0.071. For PM2.5, with 6 normal years, the minimum is 1/7 = 0.143. They describe the ranking and are not exact tests, because neighbouring years share reference years.
- **2022 and the archive.** The archive-based estimate for the index without fuel prices is +0.003 ([robustness.md](robustness.md)), next to +0.013 here. The sources differ: the EEA's current 2022 values, KMK holidays and rebuilt weather.

## Comparison A-fuel: with one fuel-price slope per year

*Added by the amendment, after the robustness results were known.*

**The check on the price series fails.** With the Bulletin's weekly national price in place of the authors' daily district price, the headline on the archive moves from −0.088 to −0.137. The shift of −0.050 is more than twice the limit of 0.021 set in the plan. For NO₂ the shift is +0.023. The weekly national price is therefore a poor substitute, and this applies to every number in this section. The reason is the timing: the two series agree on Mondays, but a weekly series cannot show that prices fell overnight on 1 June 2022.

| Year | log index | log NO₂ | log PM10 | log PM2.5 |
|---|---|---|---|---|
| 2007 | +0.013 (0.013) | +0.055 (0.013) | +0.006 (0.022) | – |
| 2008 | +0.035 (0.017) | +0.096 (0.021) | −0.129 (0.024) | – |
| 2009 | +0.255 (0.020) | +0.188 (0.017) | +0.482 (0.023) | – |
| 2010 | −0.197 (0.014) | −0.170 (0.019) | −0.174 (0.029) | – |
| 2011 | −0.106 (0.011) | −0.091 (0.013) | −0.180 (0.012) | – |
| 2012 | +0.058 (0.016) | +0.132 (0.017) | +0.004 (0.026) | – |
| 2013 | −0.030 (0.013) | −0.028 (0.016) | +0.007 (0.018) | – |
| 2014 | +0.152 (0.012) | +0.129 (0.012) | +0.218 (0.019) | +0.277 (0.035) |
| 2015 | +0.000 (0.011) | −0.035 (0.012) | +0.071 (0.017) | +0.155 (0.030) |
| 2016 | −0.098 (0.016) | −0.042 (0.016) | −0.208 (0.016) | −0.292 (0.032) |
| 2017 | +0.010 (0.012) | +0.012 (0.012) | +0.038 (0.016) | −0.121 (0.047) |
| 2018 | −0.020 (0.011) | −0.017 (0.015) | −0.045 (0.016) | +0.017 (0.038) |
| 2019 | +0.020 (0.014) | +0.019 (0.017) | −0.041 (0.015) | −0.054 (0.034) |
| **2022** | **−0.137 (0.017)** | **−0.094 (0.015)** | **−0.217 (0.020)** | **−0.188 (0.035)** |

| Outcome | 2022 | Normal years | Range of normal years | Rank of 2022 from the lowest | p, two-sided | p, one-sided | Normal years at least as low |
|---|---|---|---|---|---|---|---|
| log index | −0.137 | 13 | −0.197 to +0.255 | 2 of 14 | 0.286 | 0.143 | 2010 |
| log NO₂ | −0.094 | 13 | −0.170 to +0.188 | 2 of 14 | 0.429 | 0.143 | 2010 |
| log PM10 | −0.217 | 13 | −0.208 to +0.482 | 1 of 14 | 0.214 | 0.071 | none |
| log PM2.5 | −0.188 | 6 | −0.292 to +0.277 | 2 of 7 | 0.429 | 0.286 | 2016 |

By the plan's rule for the index, one normal year (2010) has a decline at least as large, so 2022 is described as large but not outside what occurs without a ticket.

**The fuel-price control makes the design noisier.** It more than doubles the spread of the normal-year estimates for the index, from 0.046 to 0.113. Within one May and June, prices follow a slow path, and a separate slope for each year can pick up anything else that drifts over those weeks. This fits the finding in [robustness.md](robustness.md) that the 2022 slope does not hold within weeks. Part of the extra spread may come from the weekly prices.

## What the standard errors miss

| Outcome | Fuel prices | Spread of normal years | Mean SE, district | Mean SE, date |
|---|---|---|---|---|
| log index | no | 0.046 | 0.012 | 0.032 |
| log NO₂ | no | 0.050 | 0.014 | 0.031 |
| log PM10 | no | 0.099 | 0.016 | 0.059 |
| log PM2.5 | no | 0.116 | 0.032 | 0.086 |
| log NO₂, traffic minus background | no | 0.043 | 0.018 | 0.029 |
| log index | yes | 0.113 | 0.014 | 0.043 |
| log NO₂ | yes | 0.099 | 0.015 | 0.038 |
| log PM10 | yes | 0.185 | 0.019 | 0.079 |
| log PM2.5 | yes | 0.202 | 0.036 | 0.119 |

The spread is the standard deviation of the normal-year estimates. If a standard error described the full uncertainty, the two would be about equal. Clustering by date comes closer than clustering by district, but it is still too small, by a factor of about 1.3 to 1.7 without fuel prices and 1.7 to 2.6 with them. Part of the year-to-year variation affects whole weeks or months, and no clustering within three years can measure it.

## Comparison B: the May-to-June change as a yearly series

All years are pooled, with one weather-adjusted June effect per year, relative to the mean of the normal years. No fuel prices are included.

| Year | log index | log NO₂ | log PM10 | log PM2.5 |
|---|---|---|---|---|
| 2005 | +0.013 | −0.032 | +0.055 | – |
| 2006 | +0.020 | −0.028 | +0.014 | – |
| 2007 | +0.011 | +0.001 | +0.034 | – |
| 2008 | +0.065 | +0.090 | +0.051 | – |
| 2009 | +0.040 | +0.031 | +0.075 | – |
| 2010 | +0.010 | +0.001 | −0.002 | – |
| 2011 | −0.073 | −0.055 | −0.181 | – |
| 2012 | +0.015 | +0.049 | +0.004 | – |
| 2013 | −0.026 | −0.018 | −0.009 | – |
| 2014 | +0.046 | +0.021 | +0.094 | +0.086 |
| 2015 | +0.018 | −0.000 | +0.052 | +0.132 |
| 2016 | −0.050 | −0.049 | −0.102 | −0.084 |
| 2017 | −0.026 | −0.004 | +0.018 | −0.055 |
| 2018 | −0.037 | −0.013 | −0.049 | +0.002 |
| 2019 | −0.027 | +0.005 | −0.055 | −0.082 |
| **2022** | **−0.012** | **−0.042** | **−0.059** | **−0.014** |

| Outcome | Normal years | 2022 against their mean | 2022 against their linear trend |
|---|---|---|---|
| log index | 15 | −0.012 [−0.097, +0.073] | +0.031 [−0.058, +0.119] |
| log NO₂ | 15 | −0.042 [−0.126, +0.041] | −0.033 [−0.133, +0.067] |
| log PM10 | 15 | −0.059 [−0.219, +0.101] | −0.004 [−0.186, +0.178] |
| log PM2.5 | 6 | −0.014 [−0.268, +0.239] | +0.174 [−0.170, +0.518] |

Brackets are 95% intervals that treat the year as the unit of observation. All of them include zero, with and without the trend. For NO₂, 2022 is 0.042 below the normal years, and the interval runs from −0.126 to +0.041.

## Sensitivity checks for the index

| Check | 2022 | Rank of 2022 from the lowest | p, two-sided | Spread of normal years |
|---|---|---|---|---|
| primary result | +0.013 | 10 of 14 | 0.643 | 0.046 |
| S1: index without PM2.5 | −0.001 | 7 of 14 | 0.929 | 0.046 |
| S2: school holidays kept | +0.025 | 10 of 14 | 0.571 | 0.045 |
| S3: stations with 75% coverage | +0.020 | 10 of 14 | 0.643 | 0.046 |
| S4: all other normal years as reference | −0.010 | 7 of 14 | 1.000 | 0.043 |

All four give the same reading as the primary result.

## Traffic minus background stations

In comparison A, this is the only outcome for which 2022 is lower than every normal year. It is also the comparison that removes what all stations in a state share on a day, most of the weather included. It was planned as a secondary outcome, and it is one of five in comparison A.

**It depends on the fuel-price control as well** (not planned; added after the results were known):

| Data | Fuel prices | Difference in 2022 |
|---|---|---|
| archive | one slope per year and station type | −0.039 (0.028) |
| archive | one slope for traffic stations, all years | −0.053 (0.020) |
| archive | none | −0.090 (0.015) |
| this comparison | none | −0.096 (0.014) |
| this comparison | one slope per year and station type, weekly national prices | −0.016 (0.019) |

- The archive-based estimate in [background_stations.md](background_stations.md) is −0.039, with one fuel-price slope per year and station type. Without fuel prices, the same model gives −0.090, close to the −0.096 found here.
- With the Bulletin's prices in every year, the 2022 estimate is −0.016, eighth lowest of 14. The warning about these prices applies here too.
- The amendment left fuel prices out of this comparison because a national price is absorbed by the state × day effects. That is true of its common effect, but not of a different response at traffic stations.

The stronger NO₂ decline at traffic stations in June 2022 is therefore unusual among the years studied, but whether it belongs to the ticket, to the change in fuel prices or to something else cannot be settled here.

## Checks on the inputs

**1. Clock.** The EEA's time stamps need no shift. At an offset of 0, 99.4% of the NO₂ daytime means of 2018 and 2019 match the archive, against 47–48% one hour off. For AirBase, 0 is the best offset at 333 of 342 stations.

**2. Values.** Share of station-days within 0.5 µg/m³ of the archive, daytime means:

| Pollutant | 2018 and 2019 | Where both have a value | At least 95% |
|---|---|---|---|
| NO₂ | 99.4% | 99.5% | yes |
| PM10 | 99.3% | 99.3% | yes |
| PM2.5 | 84.7% | 99.2% | **no** |

PM2.5 fails because the EEA has no values on 4,623 station-days, at 12 stations in Berlin and Baden-Württemberg, on which the archive has them. The values themselves agree where both exist. The PM2.5 results are reported with this caveat.

**3. 2022.** The EEA holds UBA's current values: at least 99.8% of station-days agree with UBA's data interface for each pollutant. Against the archive, the shares are 93.4% (NO₂), 69.1% (PM10) and 73.3% (PM2.5), a pattern like that in [panel_rebuild.md](panel_rebuild.md).

**4. Holidays.** The computed public holidays equal the archive's on all 2,928 state-days. The school holidays differ on 75: on 40 only the archive has a holiday, mostly the day after the last one listed by the KMK, and on 35 only the KMK calendar has one, mostly a second break or single day off in the same year. All are listed in `results/normal_years_school_holiday_differences.csv`.

**Fuel prices.** Interpolating between Mondays follows the archive's daily national mean better than using the latest Monday (within-year correlation 0.88 against 0.65), so it is used in every year.

## Details the plan leaves open

These were fixed in the code before the estimates were computed.
- The minimum of 30 traffic stations counts the stations in a model's estimation sample. In comparison B it is applied to each year.
- The trend check extrapolates a line fitted to the normal years and uses the usual prediction interval.
- Station profiles for the AirBase clock are taken over May and June.
- 63 AirBase files also hold daily or longer averages; only hourly values are used.

## Credit

- **Pollution data:** European Environment Agency, Air Quality download service, reported by Germany (Umweltbundesamt with data from the measurement networks of the federal states).
- **Weather data:** Deutscher Wetterdienst, Climate Data Center, CC BY 4.0. This project matches, fills and reshapes them.
- **School holidays:** Sekretariat der Kultusministerkonferenz, Ferienkalender.
- **Fuel prices:** European Commission, Directorate-General for Energy, Weekly Oil Bulletin.
- **Design and specification:** Gohl and Schrauth (2024) and their replication package. Their Table 1, columns 4–6, is the first comparison of this kind, with 2019 as the placebo year.
- **Inference:** Donald and Lang (2007) and Conley and Taber (2011), both in the *Review of Economics and Statistics*.

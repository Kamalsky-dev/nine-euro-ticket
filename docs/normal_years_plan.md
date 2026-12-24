# Comparing 2022 with normal years: analysis plan

Written and committed before any data for other years were downloaded and before any estimate in this plan was computed. Everything listed here will be reported, whatever it shows. Results will go in `docs/normal_years.md`, and the code in `src/nine_euro/normal_years.py`.

## Why

The ticket applied to the whole country at the same time. The published estimate therefore compares the change from May to June in 2022 with the same change in two other years, 2018 and 2019. Its standard error describes variation between districts. It does not describe how much the May-to-June change varies from one year to the next, and two reference years cannot show that.

This plan estimates the same model in years without a ticket and asks where 2022 falls. The authors ran one such comparison themselves, a placebo with 2019 as the treatment year (Table 1, columns 4–6). This extends it to more years. The logic of judging one treated period against untreated ones follows the literature on inference with few treated groups (Donald and Lang 2007; Conley and Taber 2011).

## Facts established before writing this plan

These come from catalogue pages and files already in the repository. No measurement was downloaded.

- **UBA's API does not reach back far enough.** Its list of available series starts on 1 January 2016 for hourly NO₂, PM10 and PM2.5.
- **The European Environment Agency (EEA) has the earlier years.** Germany reports the same stations' hourly data to the EEA. Its download service has a historical part (AirBase, up to 2012) and a verified part (from 2013). Files exist for these stations of the authors' sample:

  | | Verified (2013 on) | AirBase (to 2012) |
  |---|---|---|
  | traffic, NO₂ | 146 | 123 |
  | traffic, PM10 | 131 | 119 |
  | traffic, PM2.5 | 113 | 47 |
  | background, NO₂ | 266 | 241 |

- **School holidays** for every state and school year are published by the Kultusministerkonferenz (KMK).
- **Fuel prices** in the replication package cover 2018, 2019 and 2022 only. The market transparency unit that collects them started in 2013, so no comparable series covers the whole period. The comparison is therefore made without fuel prices.
- **2022 without fuel prices** has not been estimated yet. It is part of [prespecification.md](prespecification.md).

## Data

- **Years:** 2005–2019 and 2022, May and June. 2005 is the first year in which the EU limit values for PM10 applied, so PM10 was measured widely from then on.
  - 2020 and 2021 are left out because of the pandemic.
  - 2023 and later are left out because the Deutschlandticket started on 1 May 2023.
- **Pollution:** EEA hourly data for every file in the table above, 2022 included, so that all years come from one source.
  - Only values the EEA marks as valid are used (validity flag of 1 or higher).
  - If a station has several series for a pollutant, the one with the most valid hours in May and June of that year is used (ties: alphabetical order).
  - Daily values follow the definitions found in the panel rebuild: means over the hours starting 5:00 to 19:00, daily maxima over 24 hours, fixed CET, no minimum number of hours. The index is built from the maxima as in the archive (R1).
- **Weather:** the rule that reproduced the archive ([weather_rebuild.md](weather_rebuild.md)), applied to each year separately. It needs DWD station files for stations that closed before 2018, 1,498 more files (145 MB).
- **School holidays:** read from the KMK calendars, school years 2004/05 to 2021/22. The same calendars are used for 2018, 2019 and 2022, so that all years are coded the same way.
- **Public holidays:** computed from the date of Easter, with the state rules the archive uses (Whit Sunday in Brandenburg; Corpus Christi in the states where the archive marks it).
- **Pinning:** each downloaded file's SHA-256 goes into a manifest. Raw files stay out of Git.

## Checks on the inputs

1. **Clock.** The EEA's time stamps will be compared with the archive for 2018 and 2019 at offsets of −1, 0 and +1 hour. The offset with the most matching station-days is used. For AirBase, which ends before the archive starts, the offset is the one at which each station's average daily NO₂ profile in 2010–2012 correlates best with its own profile in 2013–2015; the most frequent offset across stations is used.
2. **Values.** The share of 2018 and 2019 station-days that match the archive within 0.5 µg/m³, by variable. At least 95% is required for the daytime means of NO₂, PM10 and PM2.5. If a pollutant fails, its results are still reported, with that fact next to them.
3. **2022.** The same share for 2022, against both the archive and UBA's current data. The panel rebuild found that UBA's 2022 values differ from the archive at some state networks; this shows which version the EEA holds.
4. **Holidays.** Computed public holidays must equal the archive's in 2018, 2019 and 2022. Differences between the KMK calendars and the archive's school-holiday indicator are listed.

## Comparison A (primary): the authors' design in every year

For each year *Y* from 2007 to 2019, the model of Table 1, column 1 is estimated with *Y* as the treatment year and the two years before it as reference years. For 2022 the reference years are 2018 and 2019, as in the paper.

- **Sample:** traffic stations of the authors' sample, May and June, school holidays excluded.
- **Regressors:** treatment year × June; public holidays; temperature, wind speed and precipitation with their squares.
- **Fixed effects:** station, state × year, state × month, day of week. Standard errors clustered by district.
- **Only difference from the paper's model:** no fuel prices, in any year.

| Outcome | Role |
|---|---|
| log index | **primary** |
| log NO₂, log PM10, log PM2.5 (5 a.m.–8 p.m. means) | secondary |
| log NO₂, traffic minus background stations (DDD-S in [background_prespec.md](background_prespec.md), without fuel prices) | secondary |

The last row removes everything that traffic and background stations in a state share on a given day, most of the weather included. Its year-to-year variation should therefore be smaller.

A year enters for an outcome only if at least 30 traffic stations are in the estimation sample.

**What is reported.** All yearly estimates with their clustered intervals, in a table and a figure, and:
- the rank of 2022;
- the two-sided p-value: the share of all years, 2022 included, whose estimate is at least as large in absolute value as that of 2022;
- the one-sided p-value: the same for estimates at least as negative;
- the standard deviation of the normal-year estimates, next to the average clustered standard error.

With 13 normal years, the smallest possible p-value is 1/14 = 0.071. The comparison can therefore show that 2022 is unusual, or that it is not, but it cannot reach the 5% level. This is known in advance and will be stated next to the result.

Neighbouring years share reference years, so the yearly estimates are not independent. The p-value is a description of the ranking and not an exact test.

## Comparison B (secondary): the May-to-June change as a yearly series

All years are pooled, with one June effect per year:

log outcome = June × year effects + public holidays + weather + station × year + state × month + day-of-week effects

- Station × year effects mean that each year's June effect uses only stations measured in that year.
- Each year then has one number, its weather-adjusted May-to-June change, relative to the average of the normal years.
- **Reported:** the series, with 2022 marked; the deviation of 2022 from the mean of the normal years; and a 95% interval from the spread of the normal years, using a t distribution with (number of normal years − 1) degrees of freedom and the standard error s·√(1 + 1/K). This treats the year as the unit of observation, as in Donald and Lang (2007), and assumes that normal years are independent draws from one normal distribution.
- **Trend check:** the same after removing a linear trend over the normal years.

Outcomes as in comparison A, without the traffic-minus-background model.

## Sensitivity checks

For the log index in comparison A:
- **S1:** the index built from NO₂ and PM10 only, in every year. PM2.5 was measured at few stations in the early years, so the full index changes its make-up over time.
- **S2:** school-holiday days kept, with an indicator, as in the working paper.
- **S3:** only stations with at least 75% of the eligible days in each of the three years.
- **S4:** every other normal year as a reference year, instead of the two before.

## How the result will be read

These rules are fixed now, for the primary outcome:
- **2022 has the largest decline of all years:** "The decline in 2022 is larger than in any of the *K* normal years." With it, the p-value and the statement that it cannot fall below 0.071.
- **One or two normal years have a decline at least as large:** the years are named, and 2022 is described as large but not outside what occurs without a ticket.
- **Three or more do:** "Declines of this size are common in years without a ticket, so this design cannot separate an effect of the ticket from normal variation."

None of these outcomes shows that the ticket did or did not reduce pollution. The fuel-tax cut ran on the same dates, and no comparison of years can separate the two.

## Not in this plan

- Other months (July, August, September).
- The years 2020, 2021 and 2023 onward.
- Data from the UBA API for 2016 and 2017. The EEA data cover these years.

## Credit

- **Pollution data:** European Environment Agency, Air Quality download service, reported by Germany (Umweltbundesamt and the measurement networks of the federal states).
- **Weather data:** Deutscher Wetterdienst, Climate Data Center, CC BY 4.0.
- **School holidays:** Sekretariat der Kultusministerkonferenz, Ferienkalender.
- **Design and specification:** Gohl and Schrauth (2024) and their replication package.
- **Inference:** Donald and Lang (2007, *Review of Economics and Statistics*); Conley and Taber (2011, *Review of Economics and Statistics*).

## Amendment, 24 December 2026

**When.** After the robustness analysis in [prespecification.md](prespecification.md) was run, and before any data for other years were downloaded. Everything above is unchanged.

**Why.** That analysis showed that the headline estimate depends on the control for fuel prices. With the authors' other choices unchanged, leaving fuel prices out moves it from −0.088 to +0.003 for the index, and from −0.113 to −0.052 for NO₂. Comparison A leaves them out in every year, so for the index it no longer tests the published estimate. The plan above assumed that no price series covers all years. One does: the European Commission's Weekly Oil Bulletin has weekly national pump prices, taxes included, from 2005.

**Added: comparison A-fuel.** Comparison A, with one fuel-price slope per year as in the paper, using the Bulletin's prices for Germany.
- **Price:** the mean of the Bulletin's Euro-super 95 and diesel prices, weighted two to one, because the authors' `meanfuel` is the mean of E5, E10 and diesel.
- **From weeks to days:** either the latest Monday's price or a straight line between Mondays. The version with the higher within-year correlation with the archive's daily national mean price, over May and June of 2018, 2019 and 2022, is used in every year.
- **Check first:** the headline model on the archive, with the Bulletin's price in place of the authors' daily district price. If the estimate moves by more than one standard error (0.021), the weekly national price is a poor substitute, and this is stated next to every A-fuel result.
- **Outcomes and reported quantities** as in comparison A, without the traffic-minus-background model, which has no fuel-price term (all stations in a state share the national price on a given day).
- **Reading:** the rules above apply to A-fuel separately. Comparison A stays the pre-specified primary comparison. A-fuel is reported next to it and labelled as added after the robustness results were known.

**Also added.** Next to the average district-clustered standard error, the average standard error clustered by date. The robustness analysis showed that the second is almost three times the first for the headline. If date clustering describes the uncertainty well, it should be close to the spread of the normal-year estimates.

**Credit.** European Commission, Directorate-General for Energy, Weekly Oil Bulletin.

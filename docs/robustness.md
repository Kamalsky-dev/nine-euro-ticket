# Robustness of the headline estimate: results

This note reports the analysis set out in [prespecification.md](prespecification.md), which was committed before any of its models were run. It reports everything in the plan and reads the results by the rules fixed there. Two breakdowns of the fuel-price control were added after the results were known and are labelled where they appear.

Code: `src/nine_euro/robustness.py` and `src/nine_euro/causal_ml.py`; figures from `src/nine_euro/figures.py`. Outputs: `results/robustness_*.csv` and `results/causal_ml*.csv`. Tests: `tests/test_robustness.py` and `tests/test_causal_ml.py`.

All estimates are changes in logs from May to June 2022, relative to the reference years. Brackets after an estimate give its standard error (SE), clustered by district unless stated otherwise.

## Summary

- **The index estimate is not robust to these choices.** Across 432 models the median is −0.026, and 65% of the estimates are negative. The plan required all or nearly all to be negative.
- **The control for fuel prices decides the result for the index.** With one fuel-price slope per year, as in the paper, all 144 estimates are negative. Without fuel prices, all 144 are positive, and the authors' model otherwise unchanged gives +0.003 (0.013).
- **NO₂ is more stable.** 98% of its 432 estimates are negative, with a median of −0.074. The size still depends on fuel prices: −0.113 with them and −0.052 without.
- **Shared daily shocks widen the intervals to include zero.** This holds for both outcomes when standard errors are clustered by date, by calendar week, or two-way with either. Clustering by state does not change the conclusion.
- **Flexible weather controls matter less.** The main machine-learning version gives −0.073 (0.021) for the index and −0.106 (0.019) for NO₂.
- **The difference between 2022 and the reference years was already moving in May,** before the ticket started.

None of this shows that the ticket had no effect. It shows how much this design can say, given two reference years and a fuel-tax cut on the same dates.

## Part 1: specification curve

![Estimates from 432 models per outcome, grouped by the control for fuel prices](figures/specification_curve.png)

Each dot is one model, and the grey bars are 95% intervals. All estimates with their choices are in `results/robustness_curve.csv`.

| Outcome | Models | Median | Range | Negative | Interval below zero | Interval above zero |
|---|---|---|---|---|---|---|
| log index | 432 | −0.026 | −0.130 to +0.063 | 65% | 41% | 15% |
| log NO₂ | 432 | −0.074 | −0.194 to +0.003 | 98% | 89% | 0% |

The models share data, so these shares describe the set and are not a test. The intervals use district clustering, which Part 2 shows to be narrow.

**Median estimate for each option** (the authors' option comes first):

| Choice | Option | log index | log NO₂ |
|---|---|---|---|
| Fuel prices | one slope per year | −0.065 | −0.096 |
| | one common slope | −0.026 | −0.081 |
| | not included | +0.025 | −0.036 |
| Weather | six terms | −0.029 | −0.074 |
| | flexible | −0.024 | −0.074 |
| School holidays | dropped | −0.035 | −0.081 |
| | kept | −0.017 | −0.066 |
| Fixed effects | state × year, state × month | −0.027 | −0.081 |
| | year, month | −0.015 | −0.060 |
| | station × year, station × month | −0.032 | −0.095 |
| Reference years | 2018 and 2019 | −0.021 | −0.064 |
| | 2018 | −0.044 | −0.079 |
| | 2019 | −0.009 | −0.077 |
| Stations | all | −0.026 | −0.078 |
| | at least 75% of days | −0.026 | −0.070 |
| Data | archived | −0.027 | −0.076 |
| | rebuilt | −0.024 | −0.074 |

**One change from the authors' model.** Shifts of more than one standard error of the headline (0.021, the plan's threshold) are in bold.

| Change | log index | Shift | log NO₂ | Shift |
|---|---|---|---|---|
| none (authors' model) | −0.088 (0.021) | | −0.113 (0.019) | |
| one common fuel-price slope | −0.039 (0.015) | **+0.049** | −0.091 (0.016) | **+0.022** |
| no fuel prices | +0.003 (0.013) | **+0.090** | −0.052 (0.013) | **+0.061** |
| flexible weather | −0.076 (0.020) | +0.011 | −0.116 (0.020) | −0.004 |
| school holidays kept | −0.063 (0.021) | **+0.025** | −0.087 (0.018) | **+0.025** |
| year and month effects | −0.080 (0.023) | +0.008 | −0.075 (0.022) | **+0.037** |
| station × year and station × month effects | −0.120 (0.023) | **−0.033** | −0.155 (0.015) | **−0.042** |
| 2018 as the only reference year | −0.107 (0.023) | −0.020 | −0.131 (0.024) | −0.019 |
| 2019 as the only reference year | −0.080 (0.022) | +0.007 | −0.119 (0.019) | −0.007 |
| stations with at least 75% of days | −0.078 (0.022) | +0.010 | −0.104 (0.020) | +0.008 |
| rebuilt data | −0.083 (0.020) | +0.005 | −0.111 (0.019) | +0.002 |

The authors report station-specific time effects themselves (Table A.6). The effect of keeping school holidays was known from the [working-paper comparison](wp_vs_jue.md).

## Part 2: standard errors

![The same estimate with six ways of clustering the standard errors](figures/clustering.png)

| Clustering | log index: SE | 95% interval | log NO₂: SE | 95% interval | Fewest clusters | Of these in June 2022 |
|---|---|---|---|---|---|---|
| district (authors) | 0.021 | [−0.129, −0.047] | 0.019 | [−0.151, −0.074] | 106 / 103 | 102 / 99 |
| state | 0.019 | [−0.129, −0.046] | 0.025 | [−0.165, −0.060] | 16 | 16 |
| date | 0.057 | [−0.200, 0.025] | 0.061 | [−0.233, 0.008] | 183 | 30 |
| calendar week | 0.096 | [−0.285, 0.110] | 0.066 | [−0.249, 0.024] | 28 | 5 |
| district and date | 0.059 | [−0.204, 0.028] | 0.062 | [−0.236, 0.011] | 106 / 103 | 30 |
| district and calendar week | 0.096 | [−0.284, 0.109] | 0.066 | [−0.248, 0.023] | 28 | 5 |

The two cluster counts for districts are for the index and for NO₂.

- **Why the date matters.** The ticket started everywhere on the same day, and weather and pollution episodes reach many stations at once. Two stations on the same day are therefore not independent observations. District clustering does not allow for this.
- **Few weeks.** Only five calendar weeks fall in June 2022, so the week-clustered standard errors may themselves be too small.
- **What clustering cannot show.** None of these standard errors measures how much the May-to-June change varies from one year to another. That is the subject of the comparison with [normal years](normal_years_plan.md).

## Part 3: one change at a time

**Leaving out one state.** The index estimate stays between −0.078 and −0.097, and all 16 intervals (district clustering) exclude zero. No single state drives the result.

**The same station-days for every pollutant.** These are the 10,503 station-days, at 91 stations, on which NO₂, PM10 and PM2.5 are all measured.

| Outcome | Estimate |
|---|---|
| log index | −0.094 (0.026) |
| log NO₂ | −0.144 (0.025) |
| log PM10 | −0.156 (0.036) |
| log PM2.5 | −0.130 (0.041) |

The pollutant-specific estimates use different samples; on matched station-days, the two PM effects are statistically indistinguishable.

**The path over time.**

![Week-by-week difference between 2022 and the reference years](figures/weekly_path.png)

| Days | log index | log NO₂ |
|---|---|---|
| 1–10 May | +0.187 (0.027) | +0.096 (0.024) |
| 11–17 May | +0.094 (0.022) | +0.044 (0.024) |
| 18–24 May | −0.076 (0.018) | −0.034 (0.016) |
| 25–31 May | 0 (reference) | 0 (reference) |
| 1–7 June | +0.134 (0.034) | +0.020 (0.035) |
| 8–14 June | +0.097 (0.029) | −0.019 (0.028) |
| 15–21 June | +0.171 (0.036) | −0.014 (0.040) |
| 22–30 June | +0.104 (0.037) | −0.007 (0.039) |

The difference between 2022 and the reference years changes by up to 26 log points between weeks in May, when there was no ticket. There is no drop at the start of June for either outcome. This model has a common effect for each week, so it uses the fuel-price control differently from the headline; the next section returns to this.

## Why the control for fuel prices matters

*Not in the plan: added after the results above were known.*

The authors control for fuel prices because the fuel-tax cut ran on the same dates as the ticket. The question here is only how the control works in the regression. The change in the estimate when prices are left out splits exactly into one part per year: that year's fuel-price slope times the change in its price term in June 2022, net of the other controls (`results/robustness_fuel.csv`).

| log index | Slope per cent | Price change, cents | Contribution |
|---|---|---|---|
| 2018 | −0.0027 (0.0019) | −0.3 | +0.001 |
| 2019 | −0.0001 (0.0015) | +1.7 | −0.000 |
| 2022 | −0.0085 (0.0017) | −10.6 | +0.090 |
| Total | | | +0.090 |

- **In 2022, dearer fuel goes with cleaner air.** With this slope, the 10.6-cent price fall in June 2022 is expected to raise the index by 0.090. It did not rise by that much: without the price control, the change is +0.003. The estimate of −0.088 is the gap between the two.
- **The slope is large.** At about 200 cents per litre, it corresponds to an elasticity of the index to the fuel price of about −1.7.
- **NO₂ works the same way,** with a 2022 slope of −0.0057 (0.0016) and a contribution of +0.061. About half of its estimate does not depend on the price control.

**Does the slope hold within weeks?** With a common effect for each week and a separate 2022 effect for each week, only price differences within a week are left to estimate the slope (`results/robustness_fuel_by_week.csv`).

| Outcome | 2022 slope, headline model | 2022 slope within weeks | June minus May, with prices | June minus May, without |
|---|---|---|---|---|
| log index | −0.0085 (0.0017) | +0.0040 (0.0020) | +0.058 | +0.022 |
| log NO₂ | −0.0057 (0.0016) | +0.0002 (0.0023) | −0.039 | −0.037 |

The negative slopes do not appear within weeks. They come from slower movements of prices and pollution over May and June 2022, which other things that changed over those weeks can also produce. For NO₂, the June decline in this version is close to −0.04 with or without prices.

**What the two versions measure.** With the price control, the estimate is meant to be the effect of the ticket net of the cheaper fuel, and it relies on the fuel-price slope being right. Without it, the estimate is the combined change under both policies. Neither is wrong, but they answer different questions.

## Part 4: flexible weather controls with causal machine learning

Double machine learning with fixed effects removed first. Folds are made of whole calendar weeks, and the table gives the median over twenty random fold assignments.

| Weather model | log index | log NO₂ |
|---|---|---|
| **Fuel prices by year** | | |
| authors' six terms, same station-days | −0.088 (0.020) | −0.112 (0.019) |
| authors' six terms, cross-fitted | −0.096 (0.021) | −0.111 (0.020) |
| **lasso (main version)** | **−0.073 (0.021)** | **−0.106 (0.019)** |
| boosted trees | −0.051 (0.035) | −0.069 (0.027) |
| **No fuel prices** | | |
| authors' six terms, same station-days | +0.002 (0.012) | −0.051 (0.012) |
| authors' six terms, cross-fitted | +0.001 (0.012) | −0.049 (0.013) |
| lasso | −0.001 (0.012) | −0.051 (0.013) |
| boosted trees | +0.036 (0.024) | −0.005 (0.019) |

Clustered by calendar week, the standard errors of the lasso estimates with fuel prices are 0.075 (index) and 0.064 (NO₂).

**How well weather predicts in weeks not used for training** (R² of the residualised variables, with fuel prices by year):

| Weather model | log index | log NO₂ | Treatment (index sample) |
|---|---|---|---|
| authors' six terms | 0.156 | 0.185 | −0.03 |
| lasso | 0.179 | 0.193 | 0.00 |
| boosted trees | 0.138 | 0.149 | −0.24 |

- **The lasso stays within one standard error of the headline** for both outcomes. It also predicts pollution slightly better than the authors' six terms.
- **The trees move further,** by more than one standard error for both outcomes. They predict pollution less well than the six terms, and their predictions of the treatment are worse than a constant. Their estimates also vary widely with the fold assignment, from −0.104 to +0.016 for the index. They are weak evidence.
- **Weather in other weeks does not predict the treatment** once the fixed effects and linear controls are removed.
- **The fuel-price result is the same as before.** Without fuel prices, the lasso gives −0.001 for the index and −0.051 for NO₂.

## Reading by the plan's rules

| Rule | Index | NO₂ |
|---|---|---|
| All or nearly all estimates negative | no (65%) | yes (98%) |
| Part 4 within one standard error of the headline | lasso yes, trees no | lasso yes, trees no |
| Choices that move the estimate by more than 0.021 | fuel prices (both alternatives), school holidays, station-specific effects | the same, and year and month effects |
| Clustering choices whose interval includes zero | date, week, and both two-way versions | the same |

The plan's rules were written for the index, the primary outcome. By them, it cannot be described as robust to these choices. The NO₂ column applies the same rules for comparison: its sign is stable, its size is not, and its interval includes zero once shared daily shocks are allowed for.

## Checks

- The authors' model within the curve reproduces the archived estimate, standard error and number of observations.
- Four other models of the curve, the date clusterings and the weekly fuel-price model were re-estimated with pyfixest and agree.
- The lasso recovers a known effect in simulated data in which a linear weather model does not.

## Credit

- **Data and specification:** Gohl and Schrauth (2024) and their replication package (Mendeley Data, DOI 10.17632/hvk9hknxcm.1, CC BY 4.0); Umweltbundesamt with data from the measurement networks of the federal states; Deutscher Wetterdienst.
- **Methods:** Simonsohn, Simmons and Nelson (2020); Cameron, Gelbach and Miller (2011); Chernozhukov et al. (2018); Clarke and Polselli (2026). Full references are in the [plan](prespecification.md).

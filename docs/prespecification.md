# Robustness of the headline estimate: analysis plan

Written and committed before any model in this plan was estimated. Every estimate will be reported, whatever it shows. Results will go in `docs/robustness.md`, and the code in `src/nine_euro/robustness.py` and `src/nine_euro/causal_ml.py`.

**Headline estimate:** the change in the log air quality index at traffic stations from May to June 2022, relative to 2018 and 2019: −0.0877 (0.0207), Table 1, column 1 of Gohl and Schrauth (2024).

## What was already known when this plan was written

These results are in the repository and informed the choices below:
- the 57 archived regressions, among them the authors' own robustness tables: clustering by station and station-year (A.4, A.5), station-specific time effects (A.6), dropping days around 1 June (`dropobs.tex`) and single pollutants (A.8);
- the comparison with the working paper: keeping school holidays and using common time effects moves the estimate to between −0.063 and −0.099 ([wp_vs_jue.md](wp_vs_jue.md));
- the pooled background-station model: forcing weather, holiday and fuel-price slopes to be common to both station types halves the traffic estimate ([background_stations.md](background_stations.md)). Covariates matter in this design, and this plan examines them;
- the estimates with rebuilt pollution and weather data, −0.083 to −0.091 ([panel_rebuild.md](panel_rebuild.md), [weather_rebuild.md](weather_rebuild.md)).

Not known: any estimate without fuel prices, any estimate with a different form of weather control, and any standard error that allows for shocks shared by all stations on the same days.

## Part 1: specification curve

All combinations of the following choices, following Simonsohn, Simmons and Nelson (2020). The first option in each row is the authors'.

| Choice | Options |
|---|---|
| Fuel prices | one slope per year · one common slope · not included |
| Weather | temperature, wind, precipitation and squares · flexible: ten equal-count bins of each variable, plus the previous day's three values and squares |
| School holidays | dropped · kept, with an indicator |
| Fixed effects | station, state × year, state × month, day of week · station, year, month, day of week · station × year, station × month, day of week |
| Reference years | 2018 and 2019 · 2018 only · 2019 only |
| Stations | all · only stations with at least 75% of the eligible days in every year used |
| Data | archived · rebuilt pollution and weather |

That is 3 × 2 × 2 × 3 × 3 × 2 × 2 = 432 models per outcome. The outcomes are the **log index** (primary) and **log NO₂** (5 a.m.–8 p.m. mean; the pollutant most closely tied to traffic), 864 models in all. Standard errors are clustered by district, as in the paper.

Details:
- The previous day's weather comes from the same source as the day's own: the archive (which starts in January) or the rebuilt panel. Station-days without it drop out of the flexible-weather models.
- Bins are cut at the deciles of the estimation sample. Precipitation has many zeros, so its bins are: zero, and quintiles of the positive values.

**Reported:** all estimates, ordered by size, with the choices behind each; the median; the range; the share that are negative; the share whose 95% interval excludes zero; and, for each option of each choice, the median estimate. The estimates share data and are not independent, so the shares describe the set and are not a test.

## Part 2: standard errors

The point estimate stays at −0.0877; only the standard error changes. The treatment varies by day and not by station, and weather affects many stations at once. Clustering by district allows for correlation over time within a district, but not between districts on the same day.

| Clustering | Purpose |
|---|---|
| district | the authors' choice |
| state (16) | correlation within a state |
| date | shocks shared by all stations on a day |
| calendar week (year × ISO week) | shared shocks that last several days |
| district and date, two-way | both |
| district and calendar week, two-way | both, with persistence |

Two-way variances follow Cameron, Gelbach and Miller (2011). Intervals use a t distribution with (smallest number of clusters − 1) degrees of freedom. There are only a few June 2022 weeks, so the week-clustered standard errors may themselves be too small; this will be stated with the result.

The same table is given for log NO₂.

## Part 3: one change at a time

Each check starts from the authors' model:
- **Leaving out one state at a time** (16 estimates).
- **The same station-days for every pollutant:** log NO₂, log PM10, log PM2.5 and the log index on the station-days on which all three pollutants are measured. Differences between PM10 and PM2.5 will not be ranked or presented as a finding.
- **The path over time.** The change relative to 2018 and 2019, week by week, from the first week of May to the last week of June 2022. Weeks are seven-day blocks counted from 1 June in both directions; the short blocks at the ends (1–3 May, 29–30 June) are added to their neighbours. The model is the authors', with the June × 2022 term replaced by block × 2022 terms and a common effect for each block. The reference is 25–31 May. This shows whether the difference appears at the start of June or was already developing in May.

## Part 4: flexible weather controls with causal machine learning

**Question.** The authors control for weather with six terms. Pollution depends on weather in a more complicated way: for example, wind matters more on cold, stable days, and yesterday's weather matters today. Does the estimate depend on this?

**Method.** Double/debiased machine learning for the partially linear model (Chernozhukov et al. 2018), adapted to panel data with fixed effects by removing the fixed effects first (Clarke and Polselli 2026):
1. The outcome, the treatment and every control are residualised on the authors' fixed effects.
2. A learner predicts the residualised outcome and the residualised treatment from weather.
3. The estimate is the regression of the outcome residuals on the treatment residuals.

Two learners are used:
- **Lasso** on a large set of weather terms: for each variable, the value and those of the three previous days, as splines (four knots at the 20th, 40th, 60th and 80th percentiles), and all pairwise products of the same-day terms and of the previous day's values. The terms enter linearly, so removing the fixed effects first is exact.
- **Gradient-boosted trees** on the same-day and three previous days' weather, both as measured and with fixed effects removed. Here removing the fixed effects first is an approximation, because the trees are not linear in the weather terms. The lasso is therefore the main version.

**Settings, fixed now:**
- five folds made of whole calendar weeks, so that no day is used both to train and to predict. The same day at another station, or the next day, would otherwise leak information;
- twenty random fold assignments; the median estimate and the median-adjusted standard error are reported;
- the lasso penalty is chosen by cross-validation within the training weeks. The trees use 300 iterations, a learning rate of 0.05, at most 15 leaves and at least 200 observations per leaf, without tuning;
- public holidays and fuel prices by year enter linearly, as in the paper, and are removed together with the fixed effects. A second version leaves fuel prices out;
- standard errors clustered by district, and by calendar week.

Outcomes: log index (primary) and log NO₂. Weather comes from the rebuilt panel, which has a value for nearly every calendar day, so the previous days are available. The comparison value is the authors' model on the same station-days.

**Also reported:** how well each learner predicts the outcome out of sample (R² on held-out weeks), next to the authors' six terms, and the share of the treatment's variation that weather predicts.

**What this cannot do.** Machine learning makes the weather adjustment more flexible. It does not address the fuel-tax cut, which ran on the same dates, or the small number of years.

## How the results will be read

- If all or nearly all estimates in Part 1 are negative and Part 4 stays within one standard error of the headline, the estimate is described as robust **to these choices**. That is not evidence that it is caused by the ticket.
- If one choice moves the estimate by more than one standard error (0.021), that choice is named in the summary.
- If a clustering choice in Part 2 widens the interval to include zero, this is stated in the summary.

## Credit

- **Data and specification:** Gohl and Schrauth (2024) and their replication package; UBA; DWD.
- **Methods:**
  - Simonsohn, Simmons and Nelson (2020), Specification curve analysis, *Nature Human Behaviour*.
  - Cameron, Gelbach and Miller (2011), Robust inference with multiway clustering, *Journal of Business & Economic Statistics*.
  - Chernozhukov et al. (2018), Double/debiased machine learning for treatment and structural parameters, *Econometrics Journal*.
  - Clarke and Polselli (2026), Double machine learning for static panel models with fixed effects, *Econometrics Journal* 29(1), 69–86.

# Background stations: analysis plan

Written and committed before any model in this plan was estimated. Every model listed here will be reported, whatever it shows. Results will go in `docs/background_stations.md`, and the code in `src/nine_euro/background.py`.

## Why

The replication package has two estimates of the ticket's effect at background stations. They do not agree:

| Source | Model | Estimate at background stations |
|---|---|---|
| Table 2, column 9 (`heterogeneity.tex`) | separate regression on background stations | −0.0241 (0.0113) |
| Table A.2, column 5 (`heterogeneity_inter.tex`) | pooled with traffic stations, one interaction term | −0.1524 + 0.1555 ≈ +0.003 |

The 2022 working paper reports +0.0101 (0.0155) for the separate regression ([wp_vs_jue.md](wp_vs_jue.md)).

This plan builds on those two models. A related comparison exists: Aydin and Kürschner Rauck (2023, Swiss Finance Institute Research Paper 23-109) estimate PM effects of the ticket at core traffic stations relative to less frequented locations.

## Facts established before writing this plan

These are data checks only. No effect was estimated for them beyond the archived models. `src/nine_euro/background.py` will reproduce them.

1. **Same station-days.** The pooled model's station-days are exactly the separate background sample (42,855) plus the traffic sample of Table 1, column 1 (21,926). Any gap between the two estimates therefore comes from model restrictions, not from the sample.
2. **The two indices measure different pollutants.** In the distributed data, `aqi` (traffic stations) equals min(100, max of the NO₂, PM10 and PM2.5 sub-indices). `aqiback` (background stations) equals min(100, max of the NO₂, PM10, PM2.5 and O₃ sub-indices).
   - At background stations in May–June, ozone sets the index on 78.6% of station-days.
   - At traffic stations, NO₂ sets it on 42.3%, PM10 on 38.9% and PM2.5 on 18.8%.
3. **Pollutants measured at both station types.** In May–June 2018, 2019 and 2022, excluding school holidays:

   | Variable | Traffic station-days | Background station-days |
   |---|---|---|
   | `lnno2day` | 21,695 | 41,874 |
   | `lnpm10day` | 18,761 | 36,997 |
   | `lnpm25day` | 11,568 | 21,738 |
   | `lno3day` | 1,789 | 38,445 |

   Ozone is rarely measured at traffic stations, so it is not compared across station types.

## Common rules

These are the authors' rules for the pooled model:
- **Sample:**
  - traffic stations (type 3) and background stations (type 1);
  - May and June of 2018, 2019 and 2022, excluding school-holiday days;
  - observations with missing values dropped;
  - singleton groups dropped iteratively.
- **Treatment:** `inter` = 1 in June 2022.
- **Inference:** standard errors clustered by district (`kreis`), with reghdfe's small-sample conventions ([replication.md](replication.md)).
- **Reporting:** for each model, the effect at traffic stations, the effect at background stations, and their difference (traffic minus background) where identified, each with its standard error, 95% interval and N. The difference's SE comes from the joint covariance matrix.

## Part A: what separates the two archived estimates

Outcome: the authors' log index (log `aqi` at traffic stations, log `aqiback` at background stations), on the pooled sample. Regressors are the authors' covariates: public holidays, weather in levels and squares, and fuel-price slopes by year. The treatment enters separately for each type (`inter × traffic`, `inter × background`), which is equivalent to the archived `inter` plus `interheterobackground`.

Cumulative path, in this order:

| Model | Change |
|---|---|
| G0 | The archived pooled model (Table A.2, column 5): fixed effects for station, state × year, state × month and day of week, all common to both types; common covariate slopes. |
| G1 | G0 plus `background × June` and `background × 2022`, the two-way terms of a triple difference that G0 omits. |
| G2 | G1 with the state × year and state × month fixed effects made type-specific. |
| G3 | G2 with the day-of-week fixed effects made type-specific. |
| G4 | G3 with the covariate slopes made type-specific. This is fully interacted, so its type-specific effects equal separate regressions: Table 2 column 9 at background stations, and Table 1 column 1 at traffic stations. |

Because the order of a decomposition affects the attribution, three more models relax one restriction at a time from G1:
- **G1-fe:** type-specific state × year and state × month fixed effects only.
- **G1-dow:** type-specific day-of-week fixed effects only.
- **G1-cov:** type-specific covariate slopes only.

## Part B: triple differences on the same pollutants at both station types

Outcomes:
- log NO₂ (`lnno2day`). This is the **primary** outcome, chosen because NO₂ is the pollutant most directly tied to road traffic and is measured at the most stations of both types.
- log PM10 (`lnpm10day`).
- log PM2.5 (`lnpm25day`).
- The authors' log index, for continuity. Its definition differs by station type (point 2 above).

Each outcome uses its own non-missing sample under the common rules.

Two specifications are estimated for each outcome.

**DDD-S, state-day comparison.** This compares traffic and background stations in the same state on the same day:
- fixed effects: station; state × date; type × state × year; type × state × month; type × day of week;
- covariates: weather in levels and squares and fuel-price slopes by year, each with type-specific coefficients; public holidays × traffic;
- coefficient of interest: `traffic × June × 2022`, the difference between the traffic and background effects. The common June 2022 effect is absorbed by the state × date fixed effects.

**DDD-F, fully interacted.** This is the authors' main specification, estimated jointly with every fixed effect and slope specific to the station type:
- fixed effects: station, state × year, state × month, day of week;
- covariates: public holidays, weather and fuel-price slopes by year.

It reports the effect at each station type and their difference. For the log index, DDD-F is G4.

**Placebo.** DDD-S with 2019 as the treatment year, on 2018 and 2019 only, for each outcome.

In total, Part B has 12 models: 4 outcomes × (DDD-S, DDD-F, placebo).

## How results will be read

- **What the triple difference measures.** Background stations are also exposed to the ticket and to the fuel-tax cut. The triple difference therefore estimates how much more the traffic stations changed. It is not the total effect, and it does not separate the ticket from the tax cut.
- **Ozone.** Ozone chemistry can move opposite to NO₂. Part A therefore uses the authors' index as defined, and Part B compares pollutants measured at both types.
- **Primary result.** No multiplicity adjustment is made. DDD-S on log NO₂ is designated as primary in advance. All other estimates are reported as secondary.
- **Changes after this commit.** Any analysis added later will be labelled as not pre-specified.

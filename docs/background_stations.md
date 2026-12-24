# Background stations: results

These are the results of the analysis fixed in [background_prespec.md](background_prespec.md). The plan was committed (9cd608f) before any of its models was estimated, and every model in it is reported here. The code is `src/nine_euro/background.py`, and the estimates are in `results/background_estimates.csv`. `tests/test_background.py` checks the estimates against the archive and against pyfixest.

Estimates are changes in logs, with district-clustered standard errors in parentheses and 95% intervals in brackets. A difference is the traffic-station effect minus the background-station effect.

## Summary

- **The two archived background estimates come from the same station-days.** The pooled model (Table A.2, column 5) differs from the separate regression (Table 2, column 9) in two restrictions:
  - It omits the background × June and background × 2022 terms of a triple difference.
  - It makes the covariate slopes common to both station types.

  With both restrictions removed, the pooled model reproduces the separate regressions exactly.
- **The two indices track different pollutants.** At background stations, ozone sets the index on 79% of May–June station-days; at traffic stations, NO₂ and PM do. A comparison of the authors' indices across station types is therefore largely a comparison of ozone with NO₂ and PM.
- **Background stations show declines too.** Comparing the same pollutant at both station types, NO₂, PM10 and PM2.5 also fell at background stations in June 2022, with intervals that exclude zero.
- **The primary estimate.** Comparing stations in the same state on the same day, the extra NO₂ decline at traffic stations is −0.039 (0.028), [−0.093, 0.015], and the 2019 placebo is −0.006 (0.029).
- **PM.** For PM10 and PM2.5 the traffic-minus-background differences are small and imprecise, and their placebos are larger in absolute value than the estimates.

## Part A: what separates the two archived estimates

Outcome: the authors' log index, on the pooled sample (64,781 station-days at 146 traffic and 271 background stations). G0–G4 relax one restriction at a time, cumulatively. The last three rows each relax a single restriction starting from G1.

| Model | Change | Traffic | Background | Difference |
|---|---|---|---|---|
| G0 | archived pooled model (Table A.2, col. 5) | −0.1524 (0.0147) | 0.0032 (0.0117) | −0.1555 (0.0117) |
| G1 | + background × June, background × 2022 | −0.0364 (0.0164) | −0.0445 (0.0110) | 0.0080 (0.0120) |
| G2 | + type-specific state × year and state × month FE | −0.0344 (0.0166) | −0.0425 (0.0108) | 0.0082 (0.0123) |
| G3 | + type-specific day-of-week FE | −0.0432 (0.0166) | −0.0396 (0.0108) | −0.0036 (0.0124) |
| G4 | + type-specific covariate slopes (fully interacted) | −0.0877 (0.0207) | −0.0241 (0.0113) | −0.0635 (0.0208) |
| G1-fe | G1 + type-specific state × year and state × month FE only | −0.0344 (0.0166) | −0.0425 (0.0108) | 0.0082 (0.0123) |
| G1-dow | G1 + type-specific day-of-week FE only | −0.0451 (0.0165) | −0.0418 (0.0110) | −0.0033 (0.0121) |
| G1-cov | G1 + type-specific covariate slopes only | −0.0864 (0.0209) | −0.0277 (0.0117) | −0.0587 (0.0217) |

G0 reproduces the archived pooled model. G4 reproduces Table 1, column 1 (traffic) and Table 2, column 9 (background). G1-fe is the same model as G2 by construction; the plan listed it separately.

**How to read this:**
- **The two-way terms.** In G0, the background-station interaction also absorbs differences between the two indices' May-to-June changes in 2018 and 2019, and between their levels in 2022, because the background × June and background × 2022 terms are absent. Adding them (G1) moves the difference from −0.156 to +0.008.
- **Fixed effects** matter little, whether they are type-specific or not (G2, G3, G1-fe, G1-dow).
- **Covariate slopes** (public holidays, weather, and fuel prices by year) matter a lot. Making them type-specific moves the traffic effect from about −0.04 to about −0.09 (G1-cov, G4).

The plan did not include a breakdown by covariate, so which slopes drive this is not examined here.

## Part B: the same pollutants at both station types

There are two triple-difference specifications:
- **DDD-S** compares traffic and background stations in the same state on the same day. It identifies only the difference.
- **DDD-F** is the authors' main specification, fully interacted by station type. It gives the effect at each type.

The placebo is DDD-S with 2019 as the treatment year, estimated on 2018–2019. Station counts are given for DDD-S.

| Outcome | DDD-S difference | DDD-F traffic | DDD-F background | DDD-F difference | Placebo (DDD-S, 2019) |
|---|---|---|---|---|---|
| **log NO₂ (primary)** | **−0.0390 (0.0276)** [−0.093, 0.015] · N 62,590, 143 + 260 stations | −0.1126 (0.0193) | −0.0569 (0.0182) [−0.093, −0.021] | −0.0557 (0.0252) [−0.105, −0.006] | −0.0058 (0.0285) [−0.062, 0.050] |
| log PM10 | 0.0041 (0.0207) [−0.037, 0.045] · N 55,014, 126 + 230 | −0.1155 (0.0259) | −0.0862 (0.0166) [−0.119, −0.054] | −0.0293 (0.0257) [−0.080, 0.021] | −0.0256 (0.0191) [−0.063, 0.012] |
| log PM2.5 | 0.0287 (0.0324) [−0.035, 0.093] · N 32,912, 97 + 174 | −0.1536 (0.0405) | −0.0977 (0.0239) [−0.145, −0.051] | −0.0559 (0.0443) [−0.143, 0.032] | −0.0445 (0.0291) [−0.102, 0.013] |
| log index (definitions differ by type) | −0.0506 (0.0198) [−0.090, −0.012] · N 64,772, 146 + 271 | −0.0877 (0.0207) | −0.0241 (0.0113) [−0.046, −0.002] | −0.0635 (0.0208) [−0.105, −0.022] | −0.0206 (0.0166) [−0.053, 0.012] |

DDD-F's traffic effects reproduce the archived coefficients for the three pollutants (Table A.8) and for the index (Table 1).

**How to read this:**
- **Background declines.** At background stations, NO₂, PM10 and PM2.5 fell in June 2022 relative to May, against the 2018–2019 pattern (DDD-F), and all three intervals exclude zero. The index fell less at background stations (−0.024). That is consistent with the index there mostly tracking ozone, which this plan did not estimate.
- **NO₂ at traffic stations.** The decline is larger at traffic stations than at background stations: −0.056 [−0.105, −0.006] in DDD-F. The state-day comparison (DDD-S), the pre-specified primary estimate, gives −0.039 with an interval that includes zero. Its placebo is close to zero. Like the main estimate, it depends on the control for fuel prices: without them it is −0.090 ([normal_years.md](normal_years.md), added later).
- **PM.** The differences are not distinguishable from zero in either specification. The placebo estimates are larger in absolute value than the DDD-S estimates, so these comparisons carry little information.

## What this does and does not show

- **What the triple differences measure.** They estimate how much more traffic stations changed than background stations. They do not measure the total effect of the ticket.
- **Why background stations fell too.** The data cannot separate three possible explanations:
  - less traffic improving air away from roads as well;
  - shocks common to both station types that the year and month fixed effects do not absorb, which DDD-S removes within a state-day;
  - the fuel-tax cut, which ran over the same dates.
- **The authors' estimate.** The results do not contradict the authors' traffic-station estimate (−0.088 on the index), which answers a different question. They show that a large part of the decline measured at traffic stations was also measured at background stations on the same pollutants.
- **Related work.** Aydin and Kürschner Rauck (2023, Swiss Finance Institute Research Paper 23-109) estimate differential PM effects at core traffic stations relative to less frequented locations, using hourly data and a different design. Their estimates and these are not directly comparable.

## Not part of the plan

These questions arose from the results. Any work on them will be labelled as not pre-specified:
- an ozone outcome at background stations;
- a breakdown of the covariate slopes behind the move from G3 to G4.

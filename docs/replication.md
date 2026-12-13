# Reproducing the archived regressions

This note documents how the 57 regressions in the replication package of Gohl and Schrauth (2024) were reproduced from the authors' prepared daily data. Their package ([Mendeley Data, doi:10.17632/hvk9hknxcm.1](https://doi.org/10.17632/hvk9hknxcm.1)) contains the Stata code (`Tables.do`) and the 11 result tables it writes. Each regression here mirrors one in `Tables.do`. How the journal version differs from the 2022 working paper is set out in [wp_vs_jue.md](wp_vs_jue.md).

## Result

All 57 regressions match in each of three independent implementations, covering the 62 coefficients reported in the archived tables:

- Observation counts are equal.
- Coefficients and standard errors round to the four printed decimals.

| Archived table | `Tables.do` section | Paper table | Models |
|---|---|---|---|
| `main_day_absolute.tex` | 2 | A.3 | 4 |
| `main_day.tex` | 3 | 1 | 7 |
| `Berlin_air.tex`, `traffic_berlin.tex` | 4 | A.1 (combined) | 3 + 3 |
| `statidinter.tex` | 5 | A.6 | 3 |
| `clusterstation.tex` | 6 | A.4 | 7 |
| `clusterstationyear.tex` | 7 | A.5 | 7 |
| `heterogeneity.tex` | 8 | 2 | 9 |
| `heterogeneity_inter.tex` | 9 | A.2 | 5 |
| `main_pollutant.tex` | 10 | A.8 | 6 |
| `dropobs.tex` | 11 (days left out) | | 3 |

The table numbers are those named in the section headers of `Tables.do`.

## The three implementations

| Implementation | Code | What it checks |
|---|---|---|
| Python | `src/nine_euro/hdfe.py` (estimator), `src/nine_euro/specs.py` (the 57 specifications) | Everything, including reghdfe's small-sample factors. |
| pyfixest 0.70.1 | `src/nine_euro/replicate.py --engine pyfixest`, on the samples built by `specs.py` | Coefficients, observation counts, and the sandwich variance before small-sample factors. |
| R, fixest 0.14.2 | `R/replicate_fixest.R` | Everything. Written from `Tables.do` alone, without access to the Python code. |

pyfixest counts the degrees of freedom absorbed by fixed effects differently from reghdfe. With its own count, its standard errors are up to 0.16% larger, so pyfixest is compared before that adjustment.

Agreement on the 62 coefficients:

| Comparison | Largest coefficient difference | Largest relative SE difference | N and cluster counts |
|---|---|---|---|
| Python vs R | 6.0e-12 | 9.7e-11 | identical |
| Python vs pyfixest | 1.0e-11 | 9.3e-8 (before small-sample factors) | identical |

The match criterion against the archive was set before any model was run: N is equal, and |estimate − printed value| ≤ 0.5e-4 for both coefficient and SE. The tolerances between implementations were set after the first full run and sit far above the differences seen then: coefficients agree to 1e-8 and SEs to a relative 1e-6. Both criteria are in `tests/test_replication.py`.

## How to run

The authors' `.dta` files are not redistributed. Download them from Mendeley into `third_party/gohl_schrauth_2024/dta/`. Then, from the repository root:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pytest
& "C:\Program Files\R\R-4.6.2\bin\Rscript.exe" R/replicate_fixest.R
```

- `pytest` runs all three comparisons in about 40 seconds. The R estimates are read from `results/fixest_estimates.csv`, which the R script rewrites.
- The R packages are pinned in `renv.lock`. Running `renv::restore()` once installs them into a project library.
- The estimates for each implementation are in `results/`. Re-runs reproduce these files byte for byte.

## Conventions needed to match Stata and reghdfe

**Sample.**
- An observation with a missing outcome, regressor, fixed effect or cluster is dropped.
- Singleton groups are then dropped one fixed effect after another, repeating until none are left (reghdfe's default).

**Collinear regressors.**
- When regressors are collinear, the one listed earlier is kept, as Stata's `_rmcoll` does.
- `i.year#c.meanfuel meanfuel` spans the same space as one fuel-price slope per year, and is estimated that way.

**Small-sample factors.** These follow reghdfe's source (`reghdfe.mata`, functions `estimate_dof`, `dof_update_nested` and `reghdfe_vce_cluster`, at [sergiocorreia/reghdfe](https://github.com/sergiocorreia/reghdfe) commit `29b2b20`):
- Clustered SEs use CR1 with factor (N − 1)/(N − K) · G/(G − 1). K is the number of regressors plus the parameters absorbed by fixed effects.
- Fixed effects nested within the cluster variable do not count towards K.
- When any fixed effect is nested, the constant still counts once (reghdfe's `nested_adj`). In `statidinter.tex` every fixed effect is nested within districts, so this matters there.
- `vce(robust)` uses HC1 with factor N/(N − K).
- The Python code counts the absorbed parameters as the exact rank of the fixed-effect dummies. The R code uses reghdfe's default pairwise count. The two give the same K in all 57 models.

**How Stata handles data.**
- *Float storage.* Results stored in `float` variables are rounded to single precision, and the code mirrors this: `replace meanfuel=meanfuel*100`, `replace aqi=log(aqi)`, and `gen`, which creates `float` by default (as for `clusteryear`).
- *Logs.* The log of zero or a negative number is missing.
- *Missing values in comparisons.* In Stata a missing value is greater than any number. Section 8 builds the high-transit indicator as `kr_shfahrl > r(p75)`, so a district with a missing transit share is coded as high-transit. The specifications follow the same rule. In the High PT model (Table 2, column 5), this concerns 231 of 5,554 station-days, at 2 of 37 stations.
- *Empty strings.* An empty string is missing. Station 300 has 20 rows with an empty district (`kreis`), so these rows drop out of district-clustered regressions.
- *Percentiles.* `r(p75)` from `summarize, detail` is the order statistic x₍⌊0.75n⌋+1₎. When 0.75n is a whole number, it is the mean of x₍0.75n₎ and x₍0.75n+1₎.
- *Abbreviations.* In the Berlin traffic section, `treat` abbreviates `treatgroup`.

## Notes for readers of the archived tables

- **Column titles in `heterogeneity_inter.tex`.** Line 918 of `Tables.do` gives six column titles for five models, so the titles from column 4 onward are off by one:
  - column 4 holds the weekend interaction but is titled "Low PT";
  - column 5 holds the background-station interaction but is titled "Weekend".

  The coefficient rows are labelled by variable, so the estimates themselves are unaffected.
- **Regressions not stored.** Lines 594 (section 6) and 739 (section 7) run a regression without `eststo`, so neither appears in an archived table. They are not among the 57.
- **Year filters.** Lines 806–808 and 887–889 drop the years 2017, 2020 and 2021. The distributed data cover only 2018, 2019 and 2022, so these lines remove nothing.
- **Two background-station estimates.** The archive reports two estimates for background stations:
  - Table 2, column 9: a separate regression on background stations with the background index gives −0.0241 (SE 0.0113).
  - Table A.2, column 5: a pooled model with traffic stations gives −0.1524 for traffic stations and an interaction of +0.1555 for background stations. Together these imply about +0.003 at background stations.

  The two come from different specifications. A later step of this project examines the difference.

## What the cross-check caught

The independent R implementation found two errors in an earlier version of the Python code. Both are fixed and covered by tests.

1. **Integer overflow.** The station-year cluster identifier `statid*year` was computed in the 16-bit integer type that the two variables have in the `.dta` file. The product overflowed and merged some clusters, for example 398 clusters instead of 399 in Table A.5, column 1. Two standard errors were then off in the fourth decimal. Stata computes the product in double precision, and stores it exactly as a float. R's cluster counts exposed the difference.
2. **Missing `nested_adj`.** Without reghdfe's `nested_adj` term, the standard errors in `statidinter.tex` differed from R's by 2e-5 in relative terms. They still rounded to the archive. The fix followed from reading reghdfe's source.

## Credit

The specifications, data and archived tables are by Niklas Gohl and Philipp Schrauth (2024), *Ticket to Paradise? The Effect of a Public Transport Subsidy on Air Quality*, Journal of Urban Economics. Their replication package is licensed under CC BY 4.0. Everything here builds on that package.

# Run from the repository root: Rscript R/replicate_fixest.R
# Sections and line references below refer to the distributed Tables.do.
library(fixest)
package_dir <- file.path("third_party", "gohl_schrauth_2024")
source(file.path("R", "reghdfe_vcov.R"))
source(file.path("R", "archive_tables.R"))

weather <- c("feiertag", "windspeed", "temperature", "niederschlag", "rainsq", "tempsq", "windsq")
common <- c("statid", "month", "year", "dow", "treatgroup", "post", "ferien", "meanfuel", weather)
air_common <- c(common, "bl", "typeofstation", "kreis")
air_fe <- c("year^bl", "month^bl", "dow", "statid")
station_first <- c("statid", "year^bl", "month^bl", "dow")
modifiers <- c("fua_core", "fua", "high_trans", "weekend")
pollutants <- c("lnpm10day", "lnpm25day", "lnno2day", "pm10day", "pm25day", "no2day")
subgroup_rhs <- c("ferien", "weekend", "post")

read_columns <- function(file, columns) {
  path <- file.path(package_dir, "dta", paste0(file, ".dta"))
  x <- as.data.frame(haven::read_dta(path, col_select = tidyselect::all_of(unique(columns))))
  # Empty Stata strings are missing, including the cluster key kreis. Convert
  # only here; each regression screens only its own variables below.
  for (nm in names(x)[vapply(x, is.character, logical(1))]) {
    x[[nm]][x[[nm]] %in% ""] <- NA_character_
  }
  x
}

read_air <- function(extra) read_columns("air_pollution", c(air_common, extra))

# The .dta storage type of meanfuel, aqi and aqiback is float. Stata evaluates
# expressions in double precision, then rounds a replace back to that type.
# Its unqualified gen also defaults to float. Haven supplies R doubles.
float32 <- function(x) {
  readBin(writeBin(as.double(x), raw(), size = 4L), "double", n = length(x), size = 4L)
}
log_float <- function(x) {
  x[!is.na(x) & x <= 0] <- NA_real_
  float32(log(x))
}
policy <- function(d) as.integer(d$treatgroup %in% 1 & d$post %in% 1)
scale_fuel <- function(d) {
  d$meanfuel <- float32(d$meanfuel * 100)
  # "treat" on line 322 abbreviates treatgroup. fuelinter is generated but
  # never enters a stored regression, so its missings do not screen the sample.
  d$fuelinter <- float32(d$meanfuel * d$treatgroup * d$post)
  d
}
prepare <- function(d) {
  d <- scale_fuel(d)
  d$inter <- policy(d)
  d
}
months <- function(d, values) d[d$month %in% values, , drop = FALSE]
no_school_break <- function(d) d[!d$ferien %in% 1, , drop = FALSE]
drop_years <- function(d) d[!d$year %in% c(2017, 2020, 2021), , drop = FALSE]

high_transit <- function(x) {
  # Lines 769-772, 860-863: unweighted summarize, detail before listwise
  # deletion. Type 2 averages the two order statistics if .75*n is integral
  # and otherwise takes the ceiling. Stata's missing x exceeds a finite p75.
  cutoff <- unname(quantile(x, .75, type = 2, na.rm = TRUE))
  stopifnot(is.finite(cutoff))
  as.integer(is.na(x) | x > cutoff)
}

fit_terms <- function(d, outcome = "aqi", extra = character(), fe = air_fe,
                      cluster = "kreis", terms = "inter") {
  # i.year#c.meanfuel meanfuel: base-year slope plus deviations for all
  # other years. Explicit fuel main effect and reference avoid redundancy.
  rhs <- unique(c(terms, extra, "meanfuel", "i(year, meanfuel, ref = TRUE)", weather))
  fml <- as.formula(paste(outcome, "~", paste(rhs, collapse = " + "), "|", paste(fe, collapse = " + ")))
  vc <- if (cluster == "robust") "hetero" else reformulate(cluster)
  required <- unique(c(all.vars(fml), if (cluster != "robust") cluster))
  d <- d[complete.cases(d[required]), required, drop = FALSE]
  # fixest omits constant/absorbed regressors; keep all their inputs in the
  # completeness screen. Iterative singleton removal follows listwise deletion.
  m <- feols(fml, d, vcov = vc, ssc = stata_ssc, fixef.rm = "singleton",
             fixef.tol = 1e-9, nthreads = 2, notes = FALSE)
  stopifnot(all(terms %in% names(coef(m))))
  ids <- if (cluster != "robust") d[[cluster]][obs(m)]
  se <- reghdfe_se(m, ids)
  data.frame(term = terms, estimate = unname(coef(m)[terms]), std_error = unname(se[terms]),
             nobs = nobs(m), n_clusters = if (is.null(ids)) NA_integer_ else length(unique(ids)),
             vcov = cluster)
}

# Tables.do 16-28. Section 2 works on levels; section 3 transforms this state.
section_1 <- function() {
  d <- prepare(read_air(c("aqi", "placebo")))
  no_school_break(d[d$typeofstation %in% 3, ])
}

september <- function(d, by_year = FALSE) {
  d <- months(d, 8:9)
  treated <- if (by_year) d$year %in% 2022 else d$treatgroup %in% 1
  d$inter <- as.integer(treated & d$month %in% 9)
  d
}

# Tables.do 34-100. Local data frames implement each preserve/restore.
section_2 <- function(d, store) {
  for (end in 6:8) {
    fe <- if (end == 7) air_fe else c("year^bl", "dow", "month^bl", "statid")
    store("main_day_absolute", months(d, 5:end), fe = fe, extra = if (end > 6) "ferien")
  }
  store("main_day_absolute", september(d), extra = "ferien")
}

# Seven stored fits at lines 115-217, 482-585, 627-730, in their original
# order. The month FE entered twice in placebo column 6 is absorbed by
# month#bl. Include it once, as duplicate occurrences span the same FE space.
seven_windows <- function(d, store, table, cluster) {
  main <- table == "main_day"
  for (end in 6:8) store(table, months(d, 5:end), cluster = cluster)
  for (end in 6:8) {
    p <- months(d[!d$year %in% 2022, ], 5:end)
    p$inter <- float32(p$placebo * p$post)
    fe <- if (end == 8) c("statid", "year^bl", "month^bl", "month", "dow") else station_first
    store(table, p, extra = c("post", if (main && end > 6) "ferien"), fe = fe, cluster = cluster)
  }
  store(table, september(d, by_year = !main), extra = if (main) "ferien", cluster = cluster)
}

# Tables.do 106-227. One in-place logarithm on section 1's filtered data.
section_3 <- function(d, store) {
  d$aqi <- log_float(d$aqi)
  seven_windows(d, store, "main_day", "kreis")
}

# Tables.do 236-310. Fresh air data, school holidays retained for Berlin.
section_4a <- function(store) {
  d <- prepare(read_air("aqi"))
  d <- d[d$typeofstation %in% 3, ]
  d$aqi <- log_float(d$aqi)
  d$interferien <- float32(d$inter * d$ferien)
  for (end in 6:8) {
    store("Berlin_air", months(d[d$bl %in% 11, ], 5:end),
          extra = c("ferien", "interferien"), cluster = "robust")
  }
}

# Tables.do 317-392. Load traffic data; drop school holidays, then restrict
# hours. The Stata condition hour > 20 also drops a missing hour.
section_4b <- function(store) {
  d <- no_school_break(read_columns("traffic_berlin", c(common, "hour", "lkfz_vol")))
  d <- scale_fuel(d)
  d <- d[!is.na(d$hour) & d$hour >= 6 & d$hour <= 20, ]
  for (end in 6:8) {
    p <- months(d, 5:end)
    p$inter <- policy(p)
    store("traffic_berlin", p, outcome = "lkfz_vol",
          fe = c("dow", "statid", "month", "year"), cluster = "robust")
  }
}

# Tables.do 400-466. New air state, retained through the first eight fits of
# section 8. The 0/1 product supplies the interaction column of i.inter#ferien
# given its main effects. After drop if ferien==1 it is zero on complete rows.
section_5 <- function(store) {
  d <- prepare(read_air(c("aqi", "placebo", "fua_core", "fua", "kr_shfahrl", "weekend")))
  d <- no_school_break(d[d$typeofstation %in% 3, ])
  d$aqi <- log_float(d$aqi)
  for (end in 6:8) {
    p <- months(d, 5:end)
    p$interferien <- p$inter * p$ferien
    store("statidinter", p, extra = c("ferien", "interferien"),
          fe = c("year^statid", "month^statid", "dow^statid", "statid"))
  }
  d
}

# Tables.do 472-611. The line 594 regression has no eststo and is restored.
section_6 <- function(d, store) {
  d$inter <- policy(d)
  seven_windows(d, store, "clusterstation", "statid")
  d$inter <- float32(d$treatgroup * d$post) # line 600, outside preserve
  d
}

# Tables.do 617-761. Station-year is an arithmetic product, not a composite
# key. Line 739 is also unstored. Lines 745 and 761 affect section 8.
section_7 <- function(d, store) {
  d$clusteryear <- float32(d$statid * d$year)
  d$inter <- policy(d)
  seven_windows(d, store, "clusterstationyear", "clusteryear")
  d$inter <- float32(d$treatgroup * d$post)
  months(d, 5:6)
}

# Tables.do 803-817 and 884-903 explicitly keep ferien==0, exclude three
# years, and start afresh. The pooled model has no station-type restriction.
background_sample <- function(extra) {
  d <- read_air(c(extra, "aqiback", "weekend"))
  prepare(drop_years(months(d[d$ferien %in% 0, ], 5:6)))
}

# Tables.do 767-836. First eight estimates inherit section 7's May-June data,
# including the logged AQI. Only the ninth switches to the background sample.
section_8 <- function(d, store) {
  d$high_trans <- high_transit(d$kr_shfahrl)
  for (x in modifiers) {
    for (value in c(1, 0)) {
      store("heterogeneity", d[d[[x]] %in% value, ], extra = subgroup_rhs, fe = station_first)
    }
  }
  d <- background_sample(character())
  d <- d[d$typeofstation %in% 1, ]
  d$aqiback <- log_float(d$aqiback)
  store("heterogeneity", d, outcome = "aqiback", extra = subgroup_rhs, fe = station_first)
}

# Tables.do 842-924. Recompute p75 on the reloaded traffic-station sample.
# The four preserved interaction variables are local to their fits. The fifth
# fit uses another reload and replaces the outcome for background stations.
section_9 <- function(store) {
  fit_interaction <- function(d, x) {
    term <- paste0("interhetero", x)
    d[[term]] <- float32(d[[x]] * d$inter)
    store("heterogeneity_inter", d, terms = c("inter", term),
          extra = c(x, "weekend", "post"), fe = station_first)
  }
  d <- prepare(months(read_air(c("aqi", "fua_core", "fua", "kr_shfahrl", "weekend")), 5:6))
  d <- no_school_break(d[d$typeofstation %in% 3, ])
  d$aqi <- log_float(d$aqi)
  d$high_trans <- high_transit(d$kr_shfahrl)
  for (x in modifiers) fit_interaction(d, x)
  d <- background_sample("aqi")
  d$background <- as.integer(d$typeofstation %in% 1)
  d$aqi <- log_float(d$aqi)
  bg <- d$background == 1
  d$aqi[bg] <- log_float(d$aqiback[bg])
  fit_interaction(d, "background")
}

# Tables.do 931-946 and 974-990 independently reload air pollution.
may_june_traffic <- function(extra) {
  d <- prepare(drop_years(no_school_break(months(read_air(c("weekend", extra)), 5:6))))
  d[d$typeofstation %in% 3, ]
}

# Tables.do 931-965. Use the six supplied outcome columns in the local's order.
section_10 <- function(store) {
  d <- may_june_traffic(pollutants)
  for (y in pollutants) store("main_pollutant", d, outcome = y, extra = subgroup_rhs, fe = station_first)
}

# Tables.do 974-1019. Both drops precede preserve, hence are cumulative.
# Missing day is greater than 31-i and fails day<=i, as in Stata.
section_11 <- function(store) {
  d <- may_june_traffic(c("aqi", "day"))
  d$aqi <- log_float(d$aqi)
  for (i in 0:2) {
    may <- d$month %in% 5 & (is.na(d$day) | d$day > 31-i)
    june <- d$month %in% 6 & !is.na(d$day) & d$day <= i
    d <- d[!(d$year %in% 2022 & (may | june)), ]
    store("dropobs", d, extra = subgroup_rhs, fe = station_first)
  }
}

run <- function() {
  start <- proc.time()[["elapsed"]]
  results <- list()
  store <- function(table, ...) {
    column <- length(results[[table]]) + 1L
    message(sprintf("%s [%d]", table, column))
    rows <- fit_terms(...)
    results[[table]][[column]] <<- data.frame(table, column, rows)
  }
  d <- section_1()
  section_2(d, store)
  section_3(d, store)
  section_4a(store)
  section_4b(store)
  d <- section_5(store)
  d <- section_6(d, store)
  d <- section_7(d, store)
  section_8(d, store)
  section_9(store)
  section_10(store)
  section_11(store)
  estimates <- do.call(rbind, lapply(results, function(tbl) do.call(rbind, tbl)))
  comparison <- compare_archive(estimates, file.path(package_dir, "tables"))
  dir.create("results", showWarnings = FALSE)
  write_results(estimates, "results/fixest_estimates.csv")
  write_results(comparison, "results/fixest_vs_archive.csv")
  matches <- aggregate(matches_archive ~ table + column, comparison, all)
  message(sprintf("%d/%d models match; %d coefficient rows; elapsed %.1f seconds.",
                  sum(matches$matches_archive), nrow(matches), nrow(comparison),
                  proc.time()[["elapsed"]] - start))
}

if (sys.nframe() == 0L) run()

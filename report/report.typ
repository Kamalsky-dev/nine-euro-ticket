// Text of the report. Every estimate comes from numbers.json, which python -m nine_euro.report writes
// from results/*.csv before it compiles this file.
#let n = json("numbers.json")
#let blue = rgb("#1b5fae")
#let title = "Did Germany’s €9 ticket clean the air?"

#set document(title: title, author: "Kamal Marandskiy", date: auto)
#set page(paper: "a4", margin: (x: 2.0cm, top: 2.1cm, bottom: 2.0cm), numbering: "1", footer-descent: 35%)
#set text(font: "Libertinus Serif", size: 10.4pt, lang: "en", region: "GB")
#set par(justify: true, leading: 0.62em, spacing: 0.85em)
#set heading(numbering: "1")
#set list(marker: text(fill: blue)[•], indent: 0.2em, body-indent: 0.55em, spacing: 0.7em)
#show heading.where(level: 1): it => block(above: 1.35em, below: 0.7em, text(size: 12.5pt, fill: blue, it))
#show link: set text(fill: blue)
#show figure.caption: it => block(width: 100%, align(left, text(size: 9pt)[*#it.supplement #context it.counter.display(it.numbering).* #it.body]))
#show figure.where(kind: table): set figure.caption(position: top)
#show figure: set block(above: 1.3em, below: 1.3em)
#let note(body) = block(above: 0.55em, width: 100%, align(left, text(size: 8.6pt, fill: luma(70), body)))
#let grid-table(columns, header, rows, align: auto) = {
  set text(size: 8.9pt)
  table(
    columns: columns, align: align, stroke: none, inset: (x: 4pt, y: 3.6pt),
    table.hline(stroke: 0.8pt), table.header(..header.map(h => strong(h))), table.hline(stroke: 0.4pt),
    ..rows.flatten(), table.hline(stroke: 0.8pt),
  )
}

#text(size: 19pt, weight: "bold")[#title]
#v(-0.5em)
#text(size: 12pt, fill: luma(60))[A replication and stress test of Gohl and Schrauth (2024)]
#v(-0.3em)
#text(size: 9.5pt, fill: luma(90))[Kamal Marandskiy, 24 December 2026]

#block(fill: rgb("#eef4fb"), inset: 11pt, radius: 3pt, width: 100%)[
  *Summary.* From June to August 2022, a €9 monthly ticket covered local and regional public transport in all of Germany. Gohl and Schrauth estimate that an index of air pollution at traffic stations fell by about #n.headline.percent in the ticket’s first month. This report reproduces their result, rebuilds their data from public sources and tests what the result can bear.

  - *The published numbers reproduce.* All #n.replication.regressions archived regressions match to every printed decimal, and an index and weather data rebuilt from raw measurements give almost the same estimate.
  - *The result for the index depends on the control for fuel prices.* A fuel-tax cut started on the same day as the ticket. With the published control the index falls; without it, there is no decline. NO#sub[2] falls in both cases, by about half as much without it.
  - *Changes of this size also occur without a ticket.* The same model applied to #n.years.count ordinary years gives estimates that vary about #n.years.ratio times as much as the usual standard errors suggest.

  One summer therefore cannot separate the effect of the ticket from ordinary variation between years. This does not show that the ticket had no effect.
]

= The study and its design

The ticket was valid everywhere in Germany from the same day, so no untreated region exists. Gohl and Schrauth (2024) compare years instead. They ask whether pollution changed differently from May to June in 2022 than it did in 2018 and 2019:

$ log y_(i t) = beta ("June"_t times "2022"_t) + bold(x)'_(i t) bold(gamma) + mu_i + lambda_(s, "year") + kappa_(s, "month") + delta_"weekday" + epsilon_(i t) $

Here $y_(i t)$ is the air quality index at traffic station $i$ on day $t$, where a higher value means more pollution, and $s$ is the federal state. The controls $bold(x)$ are public holidays, temperature, wind speed and precipitation with their squares, and the fuel price with a separate slope for each year. School holidays are left out. The published estimate of $beta$ is #n.headline.index with a standard error (SE) of #n.headline.se, clustered by district, from #n.replication.observations station-days. For NO#sub[2], the pollutant most closely tied to traffic, it is #n.headline.no2. All estimates in this report are changes in logs, so #n.headline.index is a fall of about #n.headline.percent.

Three features limit any answer from this design, whatever the estimate:

- *A second policy.* The fuel-tax cut ran on exactly the same dates, from 1 June to 31 August 2022.
- *One treated unit.* The whole country was treated at once, in one summer.
- *Two reference years.* The normal change from May to June is learned from 2018 and 2019 only.

= The published result reproduces

*From the authors’ prepared data.* I re-estimated all #n.replication.regressions regressions in the replication package with my own estimator in Python, with the package pyfixest, and in R. The R version was written from the authors’ Stata code alone. All #n.replication.coefficients reported coefficients and their standard errors match the archived tables to every printed decimal. The comparison was useful in its own right: it exposed an integer overflow in the first Python version that had merged some clusters.

*From raw data.* The package contains daily values but not the code that made them. I therefore inferred the definitions by comparing candidates with the archive, and rebuilt the panel from hourly data of the German Environment Agency (UBA) and daily data of the weather service (DWD). For 2018 and 2019, every pollution variable matches on at least #n.replication.match_early of station-days. For 2022, #n.replication.match_late_low to #n.replication.match_late_high match, depending on the pollutant. Whole station-years differ at some state networks, which fits a later revision of the measurements but cannot be confirmed. The weather controls match on #n.replication.weather_low to #n.replication.weather_high of station-days. With both rebuilt, the estimate hardly moves (@choices, second row).

= The index depends on the fuel-price control

*Many reasonable models.* A specification curve (Simonsohn, Simmons and Nelson 2020) estimates every combination of a fixed set of defensible choices: the controls for fuel prices and weather, school holidays, fixed effects, reference years, stations, and archived or rebuilt data. This gives #n.robustness.models models per outcome (@curve). For the index, the median is #n.robustness.index_median and #n.robustness.index_negative of the estimates are negative. For NO#sub[2], the median is #n.robustness.no2_median and #n.robustness.no2_negative are negative.

#figure(
  image("figures/specification_curve.svg", width: 100%),
  caption: [Estimates from #n.robustness.models models per outcome, grouped by the control for fuel prices and ordered by size. Grey bars are 95% intervals with district clustering.],
) <curve>

*One choice decides the sign for the index.* With one fuel-price slope per year, as published, all #n.robustness.models_per_option estimates are negative. Without fuel prices, all #n.robustness.models_per_option are positive. The reason is visible in the regression. In May and June 2022, days with dearer fuel had cleaner air: the slope is #n.robustness.headline_slope for each extra cent per litre. Prices were #n.robustness.price_fall cents per litre lower in June, net of the other controls, so the model expects the index to _rise_ by #n.robustness.price_part. It barely changed, and the gap is the estimated effect. When only price differences within the same week are used, the negative slope disappears (#n.robustness.week_slope). It therefore rests on slow movements over two months, which other causes can also produce.

The two versions answer different questions. With fuel prices, the estimate is meant to isolate the ticket, and it is as good as the fuel-price slope. Without them, it is the combined change under both policies.

#figure(
  grid-table((1fr, auto, auto), ([Model], [Air quality index], [NO#sub[2]]), n.choices, align: (left, right, right)),
  caption: [The headline estimate under other choices. Standard errors in brackets, clustered by district unless stated.],
) <choices>

*Shared shocks widen the intervals.* Weather and pollution episodes reach many stations at once, so stations on the same day are not independent observations. The published interval for the index, #n.robustness.district_ci, does not allow for this. Clustered by date it becomes #n.robustness.date_ci, and for NO#sub[2] #n.robustness.date_ci_no2. Both include zero.

*Flexible weather matters less.* Pollution depends on weather in ways that six terms may miss. Double machine learning (Chernozhukov et al. 2018; Clarke and Polselli 2026), with a lasso over splines, interactions and the three previous days, and with folds made of whole weeks, stays within one standard error of the published estimate for both outcomes. Boosted trees move further (#n.robustness.trees_index for the index, #n.robustness.trees_no2 for NO#sub[2]) but predict pollution less well than the original six terms.

*The difference was already moving in May.* Estimated week by week, the gap in the index between 2022 and the reference years moves by up to #n.robustness.may_range within May, before the ticket existed (@path). There is no visible drop at the start of June for either outcome. An estimate built on two monthly averages hides this.

#figure(
  image("figures/weekly_path.svg", width: 100%),
  caption: [Difference between 2022 and the reference years by week, relative to 25–31 May. Bars are 95% intervals with district clustering.],
) <path>

= Changes of this size also occur without a ticket

None of the standard errors above measures how much the change from May to June varies _between years_. With one treated summer, that is the variation that matters (Donald and Lang 2007; Conley and Taber 2011). The authors ran one check of this kind, with 2019 as a placebo year. I extended it to every year from 2007 to 2019, using data reported to the European Environment Agency. Each year is treated as if it had had a ticket and is compared with the two years before it. The main version leaves out fuel prices, because no daily series covers all years.

#figure(
  image("figures/normal_years.svg", width: 100%),
  caption: [The same model with each year as the treatment year. Bars are 95% intervals with district clustering; the dashed line marks 2022. The two rows have different scales.],
) <years>

- *Without fuel prices,* the index shows no decline in 2022 (#n.years.index). Of the #n.years.count normal years, #n.years.index_lower have a lower value, and their estimates range from #n.years.index_low to #n.years.index_high.
- *With fuel prices,* 2022 has the second-largest decline (#n.years.fuel), after #n.years.fuel_year (#n.years.fuel_year_estimate). This version uses weekly national prices, which are a poor substitute for the authors’ daily local ones: on the original data they alone move the estimate by #n.years.price_shift.
- *Standard errors are too small.* Without fuel prices, the normal-year estimates for the index have a standard deviation of #n.years.spread, against an average clustered standard error of #n.years.se. That is about #n.years.ratio times as much; with fuel prices it is about #n.years.fuel_ratio times.
- *As a yearly time series,* the weather-adjusted change in NO#sub[2] from May to June 2022 lies #n.years.series from the mean of the normal years. The 95% interval, which treats the year as the unit of observation, is #n.years.series_ci.

The reading rule was fixed before the data were downloaded. If three or more normal years show a decline at least as large, the design cannot separate an effect of the ticket from normal variation. That is the case for the main version.

#figure(
  [#grid-table(
    (1fr, auto, auto, auto, auto, auto, auto, auto),
    ([Outcome], [Fuel prices], [2022], [Rank], [_p_], [Spread], [SE, district], [SE, date]),
    n.years_table, align: (left, center, right, center, right, right, right, right),
  )
  #note[Rank 1 is the largest decline. _p_ is the share of all years with an estimate at least as large in absolute value; with #n.years.count normal years it cannot be below #n.years.floor. Spread is the standard deviation of the normal-year estimates; the last two columns are average standard errors. PM2.5 has enough stations only from 2014, and #n.years.pm25_share of its 2018–2019 station-days match the authors’ data, mainly because 12 stations are missing from the European data. The pollutant-specific estimates use different samples; on matched station-days, the two PM effects are statistically indistinguishable. † Not planned; added after the other results were known.]],
  caption: [2022 among the years without a ticket.],
) <ranks>

= Traffic and background stations

If fewer car trips cleaned the air, the decline should be larger next to busy roads than away from them. NO#sub[2] also fell at background stations: the estimate there is #n.background.decline, with a 95% interval of #n.background.decline_ci. Comparing stations in the same state on the same day, the _extra_ decline at traffic stations is #n.background.difference #n.background.difference_ci with the published fuel-price control, and #n.background.difference_none without fuel prices.

The comparison with normal years gives the same mixed answer (@ranks). Without fuel prices, the extra decline in 2022 (#n.years.difference) is larger than in any normal year. With fuel prices it shrinks to #n.years.difference_fuel, which ranks #n.years.difference_fuel_rank of #n.years.total. The only other outcome for which 2022 ranks first is PM10, and there only _with_ fuel prices. Something unusual may have happened to NO#sub[2] near roads in June 2022, but these data cannot say whether the ticket, the fuel price or something else caused it.

= What follows

*What the evidence supports.* The published computation is correct, and the decline in NO#sub[2] is more stable than the decline in the index. The evidence does not support a precise causal effect of the ticket on air quality. The design has one treated summer, a second policy on the same dates, and ordinary variation that can be as large as the effect it looks for.

*What would help.* A stronger test needs variation within 2022, such as differences in access to public transport or in ticket use, checked against the same normal years. Daily fuel prices for more years would make the version with fuel prices credible.

*Related evidence.* Studies of the ticket disagree. A master’s thesis reproduced the working-paper version of this study for about 30 cities and also found a decline (Marcus 2023). Aydin and Kürschner Rauck (2023) report lower particulate matter at busy stations relative to quieter ones, while a preprint for Leipzig finds no significant change after adjusting for weather (Cuesta-Mosquera et al. 2024). Liebensteiner et al. (2026) estimate that car traffic fell by 1–5%.

= Data, methods and reproducibility

- *Plans before results.* The background-station, rebuild, robustness and normal-year analyses were each specified in writing and committed to version control before they were run, and all planned results are reported. The comparison with fuel prices was added to the normal-year plan after the robustness results were known but before its data were downloaded. The breakdown of the fuel-price control and the entry marked † were not planned.
- *Reproducible numbers.* Every estimate in this report is read from result files that the project’s code writes. Downloaded files are pinned by SHA-256 hashes, and automated tests check the results against the archive and against independent implementations.
- *Data.* Replication package of Gohl and Schrauth (#link("https://doi.org/10.17632/hvk9hknxcm.1")[Mendeley Data], CC BY 4.0); Umweltbundesamt with data from the measurement networks of the federal states; Deutscher Wetterdienst, Climate Data Center (CC BY 4.0); European Environment Agency; Kultusministerkonferenz; European Commission, Weekly Oil Bulletin. The data were filtered, matched and reshaped for this project.

#heading(numbering: none)[References]
#set text(size: 9pt)
#set par(hanging-indent: 1.2em, spacing: 0.55em, justify: false)

Aydin, E. and Kürschner Rauck, K. (2023). Public transport subsidization and air pollution: Evidence from the 9-Euro-Ticket in Germany. Swiss Finance Institute Research Paper 23-109.

Chernozhukov, V. et al. (2018). Double/debiased machine learning for treatment and structural parameters. _Econometrics Journal_ 21(1).

Clarke, P. and Polselli, A. (2026). Double machine learning for static panel models with fixed effects. _Econometrics Journal_ 29(1).

Conley, T. and Taber, C. (2011). Inference with “difference in differences” with a small number of policy changes. _Review of Economics and Statistics_ 93(1).

Cuesta-Mosquera, A. et al. (2024). Do low-cost public transport tickets affect air pollution? Study case of the 9-euro-ticket in Germany. Preprint, #link("https://doi.org/10.31219/osf.io/uyc46")[doi:10.31219/osf.io/uyc46].

Donald, S. and Lang, K. (2007). Inference with difference-in-differences and other panel data. _Review of Economics and Statistics_ 89(2).

Gohl, N. and Schrauth, P. (2024). JUE insight: Ticket to paradise? The effect of a public transport subsidy on air quality. _Journal of Urban Economics_ 142, #link("https://doi.org/10.1016/j.jue.2024.103643")[doi:10.1016/j.jue.2024.103643].

Liebensteiner, M. et al. (2026). Almost fare free: Impact of a cheap public transport ticket on mobility patterns and train delays. _Journal of Public Economics_ 258, #link("https://doi.org/10.1016/j.jpubeco.2026.105655")[doi:10.1016/j.jpubeco.2026.105655].

Marcus, M. (2023). Germany’s 9-Euro-Ticket: Lasting effects of a temporary price shock? MPhil thesis presentation, University of Oxford, #link("https://presidente-carlos.github.io/files/seminar_series/HT_2023/milan.pdf")[slides].

Simonsohn, U., Simmons, J. and Nelson, L. (2020). Specification curve analysis. _Nature Human Behaviour_ 4.

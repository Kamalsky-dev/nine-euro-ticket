"""The PDF report: numbers and figures from the stored results, then the PDF.

Every estimate in the report is read from results/*.csv here and written to report/numbers.json, which
report/report.typ prints. The text itself contains no typed-in estimate (tests/test_report.py checks this).

Usage (from the repository root, with src/ on the Python path):
    python -m nine_euro.report    # writes report/numbers.json, report/figures/*.svg and report/report.pdf

The PDF needs Typst 0.13 or later: on the PATH, inside a Quarto or RStudio installation, or named in TYPST.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from . import RESULTS, ROOT, figures

OUT = ROOT / "report"
DATE = "2026-12-24"
DIFFERENCE = "log NO2, traffic minus background"
UNPLANNED = "not planned: A-fuel for the difference"
OUTCOMES = {"log index": "Air quality index", "log NO2": "NO₂", "log PM10": "PM10", "log PM2.5": "PM2.5", DIFFERENCE: "NO₂, traffic minus background"}


def read(name: str) -> pd.DataFrame:
    return pd.read_csv(RESULTS / f"{name}.csv")


# --- formatting --------------------------------------------------------------------------------

def signed(v: float) -> str:
    s = f"{v:+.3f}".replace("-", "−")
    return s


def se(v: float) -> str:
    return f"{v:.3f}"


def with_se(v: float, s: float) -> str:
    return f"{signed(v)} ({se(s)})"


def interval(row) -> str:
    return f"[{signed(row.ci_low)}, {signed(row.ci_high)}]"


def percent(v: float, digits: int = 0) -> str:
    return f"{100 * v:.{digits}f}%"


def change(v: float) -> str:
    """Size of a log change in per cent, without sign."""
    return f"{abs(100 * (np.exp(v) - 1)):.0f}%"


def ordinal(n: int) -> str:
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


# --- numbers -----------------------------------------------------------------------------------

def replication() -> dict:
    t = read("fixest_vs_archive")
    assert t.matches_archive.all()
    engines = read("python_estimates").merge(read("fixest_estimates"), on=["table", "column", "term"], suffixes=("", "_r"))
    assert len(engines) == len(t) and np.allclose(engines.estimate, engines.estimate_r, atol=1e-10)
    main = t[(t.table == "main_day") & (t.column == 1)].iloc[0]
    panel, weather = read("rebuild_mismatches"), read("weather_candidates")
    early = panel[(panel.level == "year") & panel.year.isin([2018, 2019])]
    late = panel[(panel.level == "year") & (panel.year == 2022)]
    chosen = weather[weather.selected].share
    return dict(regressions=len(t[["table", "column"]].drop_duplicates()), coefficients=len(t), observations=f"{main.nobs:,}",
                districts=int(main.n_clusters), match_early=percent(early.share.min(), 1), match_late_low=percent(late.share.min()),
                match_late_high=percent(late.share.max()), weather_low=percent(chosen.min(), 1), weather_high=percent(chosen.max(), 1))


def choices() -> list[list[str]]:
    """Table 1: the headline estimate under other choices, one row per choice."""
    outcomes = ["log index", "log NO2"]
    one, cl = read("robustness_one_change"), read("robustness_clustering")
    ml, w = read("causal_ml"), read("weather_checks")
    one = one.set_index(["outcome", "choice", "option"])
    cl = cl.set_index(["outcome", "clustering"])
    ml = ml.set_index(["outcome", "fuel", "learner"])

    def row(label, cells):
        return [label, *[with_se(*c) for c in cells]]

    def changed(choice, option):
        return [(one.estimate[o, choice, option], one.std_error[o, choice, option]) for o in outcomes]

    def clustered(name):
        return [(cl.estimate[o, name], cl.std_error[o, name]) for o in outcomes]

    both = one.xs("rebuilt", level="option")
    assert abs(both.estimate["log index"].iloc[0] - w[w.check.str.startswith("W3") & (w.outcome == "aqi")].estimate.iloc[0]) < 1e-6
    return [row("Published model", clustered("district (authors)")),
            row("Pollution and weather rebuilt from raw data", changed("data", "rebuilt")),
            row("One common fuel-price slope", changed("fuel", "common")),
            row("No fuel prices", changed("fuel", "none")),
            row("Flexible weather controls (double machine learning, lasso)",
                [(ml.estimate[o, "by year", "lasso"], ml.se_district[o, "by year", "lasso"]) for o in outcomes]),
            row("Published model, SE clustered by date", clustered("date")),
            row("Published model, SE clustered by calendar week", clustered("calendar week"))]


def robustness() -> dict:
    s = read("robustness_curve_summary").set_index(["outcome", "choice", "option"]).sort_index()
    cl = read("robustness_clustering").set_index(["outcome", "clustering"])
    f = read("robustness_fuel").set_index(["outcome", "term"]).loc[("log index", "fuel_2022")]
    weeks = read("robustness_fuel_by_week").set_index(["outcome", "fuel"])
    path = read("robustness_weekly_path")
    before = path[(path.outcome == "log index") & (path.block < 0)].estimate
    out = dict(models=int(s.models["log index", "all", "all"]), price_fall=f"{abs(f.price_shift_cents):.1f}",
               price_part=signed(f.contribution), week_slope=f"{weeks.slope_2022['log index', 'by year']:+.4f}",
               headline_slope=f"{f.slope_per_cent:+.4f}".replace("-", "−"), may_range=f"{before.max() - before.min():.2f}",
               district_ci=interval(cl.loc[("log index", "district (authors)")]), date_ci=interval(cl.loc[("log index", "date")]),
               date_ci_no2=interval(cl.loc[("log NO2", "date")]))
    for key, outcome in [("index", "log index"), ("no2", "log NO2")]:
        g = s.loc[(outcome, "all", "all")]
        out |= {f"{key}_median": signed(g["median"]), f"{key}_negative": percent(g.share_negative),
                f"{key}_low": signed(g.lowest), f"{key}_high": signed(g.highest)}
    ml = read("causal_ml").query("fuel == 'by year' and learner == 'trees'").set_index("outcome").estimate
    out |= dict(trees_index=signed(ml["log index"]), trees_no2=signed(ml["log NO2"]))
    by = s.loc[("log index", "fuel")]
    assert by.share_negative["by year"] == 1 and by.share_negative["none"] == 0      # the text says "all" and "none"
    return out | dict(models_per_option=int(by.models["none"]))


def years_table() -> list[list[str]]:
    """Table 2: 2022 among the years without a ticket."""
    s = read("normal_years_summary").set_index(["comparison", "outcome"])
    rows = []
    for comparison, fuel in [("A", "no"), ("A-fuel", "yes"), (UNPLANNED, "yes")]:
        for outcome, label in OUTCOMES.items():
            if (comparison, outcome) not in s.index:
                continue
            r = s.loc[(comparison, outcome)]
            rows.append([label + (" †" if comparison == UNPLANNED else ""), fuel, signed(r.estimate_2022),
                         f"{int(r.rank_from_lowest)} of {int(r.normal_years) + 1}", se(r.p_two_sided), se(r.normal_sd),
                         se(r.mean_se_district), se(r.mean_se_date)])
    return rows


def normal_years() -> dict:
    s = read("normal_years_summary").set_index(["comparison", "outcome"])
    series = read("normal_years_series_summary")
    price = read("normal_years_price_check").set_index(["outcome", "price"])
    values = read("normal_years_values")
    pm25 = values[(values.compared_with == "archive") & (values.variable == "pm25day") & (values.years == "2018-2019")].iloc[0]
    a, f = s.loc[("A", "log index")], s.loc[("A-fuel", "log index")]
    no2 = series[(series.outcome == "log NO2") & ~series.trend_removed].iloc[0]
    years = str(f.years_at_least_as_low).split()
    assert len(years) == 1
    return dict(count=int(a.normal_years), total=int(a.normal_years) + 1, floor=se(1 / (a.normal_years + 1)), index=signed(a.estimate_2022),
                index_rank=ordinal(int(a.rank_from_lowest)), index_lower=len(a.years_at_least_as_low.split()),
                index_low=signed(a.normal_lowest), index_high=signed(a.normal_highest), spread=se(a.normal_sd),
                se=se(a.mean_se_district), ratio=f"{a.normal_sd / a.mean_se_district:.0f}", fuel=signed(f.estimate_2022),
                fuel_year=years[0], fuel_year_estimate=signed(f.normal_lowest), fuel_ratio=f"{f.normal_sd / f.mean_se_district:.0f}",
                fuel_spread=se(f.normal_sd), series=signed(no2.deviation_2022), series_ci=interval(no2),
                price_shift=signed(price["shift"]["log index", "Bulletin, national"]), pm25_share=percent(pm25.share),
                pm25_both=percent(pm25.share_where_both), difference=signed(s.estimate_2022["A", DIFFERENCE]),
                difference_fuel=signed(s.estimate_2022[UNPLANNED, DIFFERENCE]),
                difference_fuel_rank=ordinal(int(s.rank_from_lowest[UNPLANNED, DIFFERENCE])))


def background() -> dict:
    b = read("background_estimates").query("outcome == 'log NO2'").set_index(["model", "quantity"])
    r = read("normal_years_reconcile").set_index("fuel_prices")
    return dict(decline=signed(b.estimate["DDD-F", "background"]), decline_ci=interval(b.loc[("DDD-F", "background")]),
                difference=signed(b.estimate["DDD-S", "difference"]), difference_ci=interval(b.loc[("DDD-S", "difference")]),
                difference_none=signed(r.estimate["none"]))


def numbers() -> dict:
    h = read("robustness_clustering").set_index(["outcome", "clustering"]).loc[("log index", "district (authors)")]
    n = read("robustness_clustering").set_index(["outcome", "clustering"]).loc[("log NO2", "district (authors)")]
    return dict(date=DATE, headline=dict(index=signed(h.estimate), se=se(h.std_error), percent=change(h.estimate),
                                         no2=signed(n.estimate), no2_percent=change(n.estimate)),
                replication=replication(), choices=choices(), robustness=robustness(), years=normal_years(),
                years_table=years_table(), background=background())


# --- output ------------------------------------------------------------------------------------

def draw() -> None:
    """The figures at the width of the text, as vector graphics."""
    style = {"font.size": 7.5, "axes.titlesize": 8.5, "svg.hashsalt": "nine-euro", "svg.fonttype": "path"}
    with plt.rc_context(style):
        for name, fig in [("specification_curve", figures.curve((6.7, 2.9))), ("weekly_path", figures.weekly_path((6.7, 2.4))),
                          ("normal_years", figures.normal_years((6.7, 4.1)))]:
            fig.savefig(OUT / "figures" / f"{name}.svg", metadata={"Date": None, "Creator": None})
            plt.close(fig)


def typst() -> str | None:
    """The Typst program: named in TYPST, on the PATH, or the copy that ships with Quarto and RStudio."""
    found = os.environ.get("TYPST") or shutil.which("typst")
    if found:
        return found
    for base in ["C:/Program Files/RStudio/resources/app/bin/quarto", "C:/Program Files/Quarto"]:
        for path in Path(base).glob("bin/tools/**/typst.exe"):
            return str(path)
    return None


def main() -> None:
    (OUT / "figures").mkdir(parents=True, exist_ok=True)
    text = json.dumps(numbers(), ensure_ascii=False, indent=1)
    (OUT / "numbers.json").write_text(text + "\n", encoding="utf-8", newline="\n")
    draw()
    program = typst()
    if program is None:
        raise SystemExit("Typst not found: install it, or set TYPST to its path")
    stamp = str(int(pd.Timestamp(DATE, tz="UTC").timestamp()))
    subprocess.run([program, "compile", "--ignore-system-fonts", "--creation-timestamp", stamp, str(OUT / "report.typ")], check=True)


if __name__ == "__main__":
    main()

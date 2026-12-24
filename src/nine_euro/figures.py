"""Figures for the write-ups, drawn from the stored results only.

Usage (from the repository root, with src/ on the Python path):
    python -m nine_euro.figures    # writes docs/figures/*.png
"""
from __future__ import annotations

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import pandas as pd

from . import RESULTS, ROOT

OUT = ROOT / "docs" / "figures"
INK, MUTED, GRID = "#191919", "#666666", "#e4e4e4"
BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
FUEL = {"by year": (BLUE, "one slope per year\n(authors)"), "common": (ORANGE, "one common\nslope"),
        "none": (AQUA, "none")}
plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 9, "axes.edgecolor": MUTED, "axes.labelcolor": INK, "text.color": INK,
    "xtick.color": MUTED, "ytick.color": MUTED, "axes.spines.top": False, "axes.spines.right": False,
    "axes.titlesize": 10, "axes.titleweight": "bold", "axes.titlelocation": "left", "figure.dpi": 100,
})


def save(fig, name: str) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT / f"{name}.png", dpi=200, facecolor="white", metadata={"Software": None})
    plt.close(fig)


def percent(ax, axis: str = "y") -> None:
    """Log changes shown as 100 x log points."""
    getattr(ax, f"{axis}axis").set_major_formatter(lambda v, _: f"{100 * v:+.0f}".replace("-", "−") if abs(v) > 1e-9 else "0")


def curve(size=(9, 4)):
    """Estimates sorted within each fuel-price option, options side by side."""
    t = pd.read_csv(RESULTS / "robustness_curve.csv")
    fig, axes = plt.subplots(1, 2, figsize=size, sharey=True, layout="constrained")
    for ax, outcome, title in zip(axes, ["log index", "log NO2"], ["Air quality index", "NO₂"]):
        ax.axhline(0, color=INK, lw=0.8)
        start, ticks = 0, []
        for option, (color, label) in FUEL.items():
            g = t[(t.outcome == outcome) & (t.fuel == option)].sort_values("estimate").reset_index(drop=True)
            x = start + g.index.to_numpy()
            ax.vlines(x, g.ci_low, g.ci_high, color="#d9d9d9", lw=0.7, zorder=1)
            ax.scatter(x, g.estimate, s=8, color=color, zorder=2, linewidths=0)
            ticks.append((start + len(g) / 2, label))
            if g.authors.any():
                i = int(g.index[g.authors][0])
                ax.scatter(x[i], g.estimate[i], s=38, color=color, edgecolors=INK, linewidths=1, zorder=4)
                ax.annotate(f"authors' model: {100 * g.estimate[i]:.1f}".replace("-", "−"), (x[i], g.estimate[i]),
                            xytext=(x[i] + 38, g.estimate[i] - 0.095), fontsize=8.5, va="center",
                            arrowprops=dict(arrowstyle="-", color=INK, lw=0.8))
            start += len(g) + 25
        ax.set_xticks(*zip(*ticks))
        ax.tick_params(axis="x", labelcolor=INK, length=0)
        ax.set_title(title)
        ax.set_xlabel("Control for fuel prices" + (" (144 models each, ordered by estimate)" if size[0] > 8 else ""))
        ax.grid(axis="y", color=GRID, lw=0.6)
        ax.set_axisbelow(True)
        percent(ax)
    axes[0].set_ylabel("Change in June 2022 (100 × log points)")
    return fig


def clustering(size=(9, 2.9)):
    t = pd.read_csv(RESULTS / "robustness_clustering.csv")
    fig, axes = plt.subplots(1, 2, figsize=size, sharey=True, sharex=True, layout="constrained")
    for ax, outcome, title in zip(axes, ["log index", "log NO2"], ["Air quality index", "NO₂"]):
        g = t[t.outcome == outcome].reset_index(drop=True)
        ax.axvline(0, color=INK, lw=0.8)
        ax.hlines(g.index, g.ci_low, g.ci_high, color=BLUE, lw=2)
        ax.scatter(g.estimate, g.index, s=36, color=BLUE, zorder=3, edgecolors="white", linewidths=1)
        ax.set_title(title)
        ax.set_yticks(g.index, g.clustering)
        ax.tick_params(axis="y", labelcolor=INK, length=0)
        ax.grid(axis="x", color=GRID, lw=0.6)
        ax.set_axisbelow(True)
        ax.set_xlabel("Change in June 2022 (100 × log points)")
        percent(ax, "x")
    axes[0].invert_yaxis()
    axes[0].set_ylabel("Standard errors clustered by")
    return fig


def weekly_path(size=(9, 3.4)):
    t = pd.read_csv(RESULTS / "robustness_weekly_path.csv")
    fig, axes = plt.subplots(1, 2, figsize=size, sharey=True, layout="constrained")
    for ax, outcome, title in zip(axes, ["log index", "log NO2"], ["Air quality index", "NO₂"]):
        g = t[t.outcome == outcome].sort_values("block")
        ax.axhline(0, color=INK, lw=0.8)
        ax.axvline(-0.5, color=MUTED, lw=0.9, ls=(0, (4, 3)))
        ax.text(-0.42, 0.97, "ticket and fuel-tax cut\nstart, 1 June", transform=ax.get_xaxis_transform(), fontsize=8,
                color=MUTED, va="top")
        ax.vlines(g.block, g.ci_low, g.ci_high, color=BLUE, lw=2)
        ax.scatter(g.block, g.estimate, s=36, color=BLUE, zorder=3, edgecolors="white", linewidths=1)
        ax.set_title(title)
        ax.set_ylim(top=0.31)
        ax.set_xticks(g.block, [d.replace(" ", "\n").replace("-", "–") for d in g.days], fontsize=8)
        ax.grid(axis="y", color=GRID, lw=0.6)
        ax.set_axisbelow(True)
        percent(ax)
    axes[0].set_ylabel("2022 minus 2018/19, relative to\n25–31 May (100 × log points)")
    return fig


def normal_years(size=(9, 5.6)):
    """The same model with every year as the treatment year: without and with fuel prices."""
    t = pd.read_csv(RESULTS / "normal_years_estimates.csv")
    fig, axes = plt.subplots(2, 2, figsize=size, sharex=True, sharey="row", layout="constrained")
    for row, (comparison, label) in zip(axes, [("A", "without fuel prices"), ("A-fuel", "with fuel prices")]):
        for ax, outcome, title in zip(row, ["log index", "log NO2"], ["Air quality index", "NO₂"]):
            g = t[(t.comparison == comparison) & (t.outcome == outcome)].reset_index(drop=True)
            now = g[g.year == 2022].iloc[0]
            ax.axhline(0, color=INK, lw=0.8)
            ax.axhline(now.estimate, color=BLUE, lw=0.9, ls=(0, (4, 3)), zorder=1)
            for part, color, name in [(g[g.year != 2022], "#8c8c8c", "years without a ticket"), (g[g.year == 2022], BLUE, "2022")]:
                ax.vlines(part.year, part.ci_low, part.ci_high, color=color, lw=2)
                ax.scatter(part.year, part.estimate, s=36, color=color, zorder=3, edgecolors="white", linewidths=1, label=name)
            ax.set_title(f"{title}, {label}")
            ax.set_xticks([2007, 2010, 2013, 2016, 2019, 2022])
            ax.grid(axis="y", color=GRID, lw=0.6)
            ax.set_axisbelow(True)
            percent(ax)
    axes[0, 0].legend(frameon=False, fontsize=8, loc="upper right", ncols=2)
    fig.supylabel("Change in June of the year shown (100 × log points)", fontsize=plt.rcParams["font.size"])
    return fig


def main() -> None:
    save(curve(), "specification_curve")
    save(clustering(), "clustering")
    save(weekly_path(), "weekly_path")
    save(normal_years(), "normal_years")


if __name__ == "__main__":
    main()

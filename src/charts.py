"""Publication-quality static charts for the ruble-sanctions analysis."""

from __future__ import annotations

from pathlib import Path

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd

from . import OUTPUTS

# Restrained palette: one dark neutral for data, one accent red for events.
COLOR_LINE = "#1F2937"   # near-black slate
COLOR_EVENT = "#B91C1C"  # dark red
COLOR_GRID = "#E5E7EB"   # light gray
COLOR_TEXT = "#111827"   # near-black
COLOR_MUTED = "#6B7280"  # gray for captions and secondary text

SOURCE_CAPTION = (
    "Source: Central Bank of Russia (daily reference rate); "
    "U.S. Treasury OFAC (event dates)."
)


def _style_axes(ax: plt.Axes) -> None:
    """Apply a clean, FT-style look to a matplotlib axis."""
    ax.set_facecolor("white")
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(COLOR_MUTED)
        ax.spines[side].set_linewidth(0.8)
    ax.tick_params(colors=COLOR_TEXT, labelsize=9, length=4, width=0.8)
    ax.grid(
        True, axis="y", color=COLOR_GRID, linewidth=0.7, zorder=0
    )
    ax.set_axisbelow(True)


def _setup_figure(figsize: tuple[float, float]) -> tuple[plt.Figure, plt.Axes]:
    fig, ax = plt.subplots(figsize=figsize, dpi=180)
    fig.patch.set_facecolor("white")
    plt.rcParams["font.family"] = "DejaVu Sans"
    _style_axes(ax)
    return fig, ax


def _add_caption(fig: plt.Figure, text: str) -> None:
    fig.text(
        0.08, 0.02, text,
        fontsize=8, color=COLOR_MUTED, ha="left", va="bottom",
    )


def _save(fig: plt.Figure, filename: str) -> Path:
    out = OUTPUTS / filename
    fig.savefig(out, dpi=180, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return out


def chart_full_timeline(
    rates: pd.DataFrame,
    events: pd.DataFrame,
) -> Path:
    """2014-present line chart with annotated event markers."""
    fig, ax = _setup_figure((12, 6.2))

    data = rates.dropna(subset=["cbr_rub_per_usd"])
    ax.plot(
        data["date"], data["cbr_rub_per_usd"],
        color=COLOR_LINE, linewidth=1.2, zorder=3,
    )

    # Event markers
    y_top = data["cbr_rub_per_usd"].max() * 1.12
    for _, row in events.iterrows():
        ev_date = pd.Timestamp(row["date"])
        ax.axvline(
            ev_date, color=COLOR_EVENT, linewidth=0.7,
            alpha=0.55, zorder=2,
        )
    # Label only a curated subset so the chart stays readable. The 2022
    # cluster is collapsed to a single label because half a dozen actions
    # hit within two weeks — they are individually shown in the zoom chart.
    highlight = [
        "EO 13661 expansion",
        "Sectoral sanctions begin",
        "Oligarchs designations",
        "Invasion-day sanctions",
        "G7 oil price cap in force",
        "Two-year anniversary wave",
        "Energy sector escalation",
    ]
    label_rows = events[events["short_label"].isin(highlight)].reset_index(drop=True)
    display_label = {
        "Invasion-day sanctions": "Feb 2022 invasion package",
    }
    for _, row in label_rows.iterrows():
        ev_date = pd.Timestamp(row["date"])
        label = display_label.get(row["short_label"], row["short_label"])
        ax.annotate(
            label,
            xy=(ev_date, y_top),
            xytext=(0, -6),
            textcoords="offset points",
            rotation=90,
            ha="center", va="top",
            fontsize=7.5, color=COLOR_EVENT,
        )

    ax.set_ylim(0, y_top * 1.05)
    ax.set_title(
        "Russian ruble against the US dollar, 2014–present",
        fontsize=14, color=COLOR_TEXT, weight="bold", loc="left", pad=14,
    )
    ax.set_ylabel("RUB per 1 USD", fontsize=10, color=COLOR_TEXT)
    ax.set_xlabel("")

    ax.xaxis.set_major_locator(mdates.YearLocator(base=1))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))

    _add_caption(
        fig,
        "Vertical marks indicate major U.S. Treasury OFAC sanctions "
        "announcements. " + SOURCE_CAPTION,
    )
    return _save(fig, "01_rub_usd_timeline.png")


def chart_2022_zoom(rates: pd.DataFrame, events: pd.DataFrame) -> Path:
    """Zoomed view of the 2022 invasion-and-response window."""
    fig, ax = _setup_figure((11, 5.8))

    mask = (rates["date"] >= "2022-02-01") & (rates["date"] <= "2022-12-31")
    data = rates.loc[mask].dropna(subset=["cbr_rub_per_usd"])

    ax.plot(
        data["date"], data["cbr_rub_per_usd"],
        color=COLOR_LINE, linewidth=1.4, zorder=3,
    )

    # Three February actions land within a week, so they are bracketed
    # together. Subsequent events are labeled individually.
    vlines = [
        "2022-02-22", "2022-02-24", "2022-02-28",
        "2022-03-08", "2022-04-06", "2022-12-05",
    ]
    for d in vlines:
        ax.axvline(
            pd.Timestamp(d), color=COLOR_EVENT,
            linewidth=0.8, alpha=0.7, zorder=2,
        )

    single_labels = [
        ("2022-03-08", "U.S. energy import ban"),
        ("2022-04-06", "Sberbank + Alfa-Bank SDN"),
        ("2022-12-05", "G7 oil price cap in force"),
    ]
    y_min = data["cbr_rub_per_usd"].min()
    y_max = data["cbr_rub_per_usd"].max()
    y_top = y_max + (y_max - y_min) * 0.22
    band = y_top - y_min

    # Bracket callout for the February cluster, pushed up into the
    # headroom so it does not collide with follow-on event labels.
    feb_mid = pd.Timestamp("2022-02-25")
    cluster_y = y_top
    ax.annotate(
        "Feb 22\u2013Mar 1, 2022: invasion package,\n"
        "Sberbank/VTB sanctions, CBR reserves frozen",
        xy=(feb_mid, y_max),
        xytext=(feb_mid, cluster_y),
        ha="center", va="top",
        fontsize=8.5, color=COLOR_EVENT,
        arrowprops={
            "arrowstyle": "-",
            "color": COLOR_EVENT,
            "linewidth": 0.7,
            "alpha": 0.7,
        },
    )

    for date_str, label in single_labels:
        ev = pd.Timestamp(date_str)
        if ev < data["date"].min() or ev > data["date"].max():
            continue
        ax.annotate(
            label,
            xy=(ev, y_min + band * 0.78),
            xytext=(4, 0),
            textcoords="offset points",
            rotation=90, ha="left", va="top",
            fontsize=8.5, color=COLOR_EVENT,
        )

    ax.set_ylim(y_min - band * 0.05, y_top + band * 0.05)
    ax.set_title(
        "Ruble collapse and rebound, February–December 2022",
        fontsize=14, color=COLOR_TEXT, weight="bold", loc="left", pad=14,
    )
    ax.set_ylabel("RUB per 1 USD", fontsize=10, color=COLOR_TEXT)
    ax.set_xlabel("")

    ax.xaxis.set_major_locator(mdates.MonthLocator(interval=1))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
    plt.setp(ax.get_xticklabels(), rotation=30, ha="right")

    _add_caption(fig, SOURCE_CAPTION)
    return _save(fig, "02_rub_usd_2022_zoom.png")


def chart_event_study(summary: pd.DataFrame) -> Path:
    """Average ruble path in a +/- 30 day window around each event."""
    fig, ax = _setup_figure((10, 5.6))

    ax.axhline(100, color=COLOR_MUTED, linewidth=0.7, linestyle="--", zorder=2)
    ax.axvline(0, color=COLOR_EVENT, linewidth=0.8, alpha=0.6, zorder=2)

    ax.plot(
        summary["offset_days"], summary["mean_index"],
        color=COLOR_LINE, linewidth=1.6, label="Mean across events", zorder=4,
    )
    ax.plot(
        summary["offset_days"], summary["median_index"],
        color=COLOR_EVENT, linewidth=1.2, linestyle=":", label="Median",
        zorder=4,
    )

    ax.set_title(
        "Ruble response around sanctions announcements",
        fontsize=14, color=COLOR_TEXT, weight="bold", loc="left", pad=14,
    )
    ax.set_ylabel("RUB per USD, indexed to 100 on event day",
                  fontsize=10, color=COLOR_TEXT)
    ax.set_xlabel("Days relative to event", fontsize=10, color=COLOR_TEXT)

    leg = ax.legend(
        loc="upper left", frameon=False, fontsize=9, labelcolor=COLOR_TEXT,
    )
    for t in leg.get_texts():
        t.set_color(COLOR_TEXT)

    _add_caption(
        fig,
        "Higher values indicate ruble depreciation (more RUB per USD). "
        "Rates forward-filled across weekends/holidays. "
        + SOURCE_CAPTION,
    )
    return _save(fig, "03_event_study.png")

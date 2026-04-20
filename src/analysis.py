"""Build the analysis-ready dataset and run event-study normalisations."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from . import DATA_PROCESSED


def merge_sources(cbr: pd.DataFrame, ecb: pd.DataFrame) -> pd.DataFrame:
    """Combine CBR (primary) and ECB (cross-check) into one daily frame.

    Both inputs must have columns ``date`` and ``rub_per_usd``. The output
    uses CBR as the canonical series and carries ECB alongside for
    validation. Date coverage is the union of both.
    """
    cbr = cbr.rename(columns={"rub_per_usd": "cbr_rub_per_usd"})
    ecb = ecb.rename(columns={"rub_per_usd": "ecb_rub_per_usd"})
    merged = pd.merge(cbr, ecb, on="date", how="outer").sort_values("date")
    merged = merged.reset_index(drop=True)
    return merged


def report_cross_source_gap(merged: pd.DataFrame) -> dict:
    """Summarise the gap between CBR and ECB-derived USD/RUB.

    Returns a dict with mean, median, max absolute percent difference, and
    the number of days where they disagree by more than 1%. The function
    restricts to dates where both sources publish to keep the comparison
    fair (ECB skips weekends and euro-area holidays).
    """
    both = merged.dropna(subset=["cbr_rub_per_usd", "ecb_rub_per_usd"]).copy()
    both["pct_diff"] = (
        (both["cbr_rub_per_usd"] - both["ecb_rub_per_usd"]).abs()
        / both["ecb_rub_per_usd"]
        * 100.0
    )
    return {
        "overlap_days": int(len(both)),
        "mean_pct_diff": float(both["pct_diff"].mean()),
        "median_pct_diff": float(both["pct_diff"].median()),
        "max_pct_diff": float(both["pct_diff"].max()),
        "days_over_1_pct": int((both["pct_diff"] > 1.0).sum()),
    }


def save_processed(merged: pd.DataFrame) -> Path:
    """Persist the analysis dataset as CSV under ``data/processed/``."""
    out = DATA_PROCESSED / "rub_usd_daily.csv"
    merged.to_csv(out, index=False, float_format="%.6f")
    return out


def event_study(
    rates: pd.DataFrame,
    event_dates: list[pd.Timestamp],
    window: int = 30,
) -> pd.DataFrame:
    """Compute the average normalised ruble path around sanctions events.

    For each event, the ruble rate is indexed to 100 at ``t = 0`` (the
    trading day on or immediately after the announcement) and the series
    from ``-window`` to ``+window`` calendar days is extracted. The mean
    and median across events are returned alongside the sample count at
    each offset.
    """
    rates = rates.sort_values("date").set_index("date")
    rates = rates["cbr_rub_per_usd"].asfreq("D").ffill()

    frames: list[pd.Series] = []
    for ev in event_dates:
        ev = pd.Timestamp(ev).normalize()
        if ev not in rates.index:
            continue
        base = rates.loc[ev]
        if not base or pd.isna(base):
            continue
        start = ev - pd.Timedelta(days=window)
        end = ev + pd.Timedelta(days=window)
        window_slice = rates.loc[start:end]
        normalised = (window_slice / base) * 100.0
        offsets = (window_slice.index - ev).days
        frames.append(pd.Series(normalised.values, index=offsets))

    if not frames:
        return pd.DataFrame()

    combined = pd.concat(frames, axis=1)
    combined.columns = [f"event_{i}" for i in range(len(frames))]

    summary = pd.DataFrame(
        {
            "offset_days": combined.index,
            "mean_index": combined.mean(axis=1).values,
            "median_index": combined.median(axis=1).values,
            "n_events": combined.notna().sum(axis=1).values,
        }
    ).sort_values("offset_days").reset_index(drop=True)
    return summary

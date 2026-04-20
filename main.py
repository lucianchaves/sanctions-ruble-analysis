"""Entry point. Run ``python main.py`` from the project root.

The script downloads primary-source exchange rate data, merges it with the
curated sanctions event list, writes a cleaned CSV, and renders the three
charts that sit in ``outputs/``.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

import pandas as pd

from src import DATA_PROCESSED
from src.analysis import (
    event_study,
    merge_sources,
    report_cross_source_gap,
    save_processed,
)
from src.charts import (
    chart_2022_zoom,
    chart_event_study,
    chart_full_timeline,
)
from src.fetchers import fetch_cbr_usd, fetch_ecb_history
from src.parsers import parse_cbr_usd, parse_ecb_history

START_DATE = dt.date(2014, 1, 1)


def load_events() -> pd.DataFrame:
    """Load the curated sanctions event list."""
    events = pd.read_csv(DATA_PROCESSED / "sanctions_events.csv")
    events["date"] = pd.to_datetime(events["date"])
    return events.sort_values("date").reset_index(drop=True)


def build_dataset() -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    """Download raw data, parse, merge, and return the analysis frame."""
    today = dt.date.today()
    print(f"[1/4] Downloading CBR daily USD rate {START_DATE} -> {today} ...")
    cbr_raw = fetch_cbr_usd(START_DATE, today)
    cbr = parse_cbr_usd(cbr_raw)
    print(f"      CBR rows: {len(cbr):,} ({cbr['date'].min().date()} "
          f"-> {cbr['date'].max().date()})")

    print("[2/4] Downloading ECB historical reference rates ...")
    ecb_raw = fetch_ecb_history()
    ecb = parse_ecb_history(ecb_raw)
    ecb = ecb[ecb["date"] >= pd.Timestamp(START_DATE)].reset_index(drop=True)
    print(f"      ECB rows: {len(ecb):,} ({ecb['date'].min().date()} "
          f"-> {ecb['date'].max().date()})")

    print("[3/4] Merging and cross-validating ...")
    merged = merge_sources(cbr, ecb)
    gap = report_cross_source_gap(merged)
    print(
        "      overlap={overlap_days}, mean |%Δ|={mean_pct_diff:.3f}%, "
        "median={median_pct_diff:.3f}%, max={max_pct_diff:.3f}%, "
        "days>1%={days_over_1_pct}".format(**gap)
    )
    save_processed(merged)
    events = load_events()
    return merged, events, gap


def build_charts(merged: pd.DataFrame, events: pd.DataFrame) -> list[Path]:
    """Render the three PNG charts and return their paths."""
    print("[4/4] Rendering charts ...")
    outputs: list[Path] = []
    outputs.append(chart_full_timeline(merged, events))
    outputs.append(chart_2022_zoom(merged, events))
    study = event_study(merged, events["date"].tolist(), window=30)
    outputs.append(chart_event_study(study))
    for p in outputs:
        print(f"      wrote {p.relative_to(p.parents[1])}")
    return outputs


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Build the ruble-sanctions analysis and charts.",
    )
    parser.add_argument(
        "--dump-gap", action="store_true",
        help="Also print the cross-source gap as JSON.",
    )
    args = parser.parse_args(argv)

    merged, events, gap = build_dataset()
    build_charts(merged, events)

    if args.dump_gap:
        print(json.dumps(gap, indent=2))

    return 0


if __name__ == "__main__":
    sys.exit(main())

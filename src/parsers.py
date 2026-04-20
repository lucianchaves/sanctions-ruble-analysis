"""Parse CBR and ECB XML into tidy pandas frames."""

from __future__ import annotations

import datetime as dt
import re
from xml.etree import ElementTree as ET

import pandas as pd


_CBR_VALUE_RE = re.compile(r"^[-+]?\d+(?:[.,]\d+)?$")


def _to_float(s: str | None) -> float:
    """Convert a CBR string ("32,6587") or ECB string ("1.176") to float."""
    if s is None:
        return float("nan")
    s = s.strip().replace(",", ".")
    if not _CBR_VALUE_RE.match(s.replace(".", "", 1).replace("-", "", 1)):
        # tolerate unexpected content by returning NaN rather than raising
        try:
            return float(s)
        except ValueError:
            return float("nan")
    return float(s)


def parse_cbr_usd(xml_bytes: bytes) -> pd.DataFrame:
    """Parse CBR ``XML_dynamic`` output into a DataFrame.

    Handles both a single ``ValCurs`` response and the synthetic
    ``ValCursList`` envelope produced by :func:`fetchers.fetch_cbr_usd`.

    Returns a DataFrame with columns ``date`` (``datetime64[ns]``) and
    ``rub_per_usd`` (``float``), sorted and de-duplicated by date.
    """
    # CBR serves windows-1251; decode then strip the declaration so
    # ElementTree accepts the bytes without choking on the encoding.
    text = xml_bytes.decode("windows-1251", errors="replace")
    text = re.sub(r"<\?xml[^>]+\?>", "", text, count=1).strip()
    root = ET.fromstring(text)

    records: list[dict] = []
    # Iterate every <Record> regardless of whether it lives directly
    # under <ValCurs> or nested inside <ValCursList>.
    for rec in root.iter("Record"):
        date_str = rec.attrib.get("Date")
        if not date_str:
            continue
        try:
            date = dt.datetime.strptime(date_str, "%d.%m.%Y").date()
        except ValueError:
            continue
        vunit = rec.findtext("VunitRate") or rec.findtext("Value")
        nominal = rec.findtext("Nominal") or "1"
        value = _to_float(vunit)
        nom = _to_float(nominal) or 1.0
        rub_per_usd = value / nom if nom else float("nan")
        records.append({"date": date, "rub_per_usd": rub_per_usd})

    df = pd.DataFrame(records)
    if df.empty:
        return df
    df["date"] = pd.to_datetime(df["date"])
    df = df.dropna(subset=["rub_per_usd"])
    df = df.drop_duplicates(subset="date").sort_values("date").reset_index(drop=True)
    return df


def parse_ecb_history(xml_bytes: bytes) -> pd.DataFrame:
    """Parse ECB daily FX XML into a DataFrame with ``rub_per_usd``.

    ECB publishes rates as EUR base (one euro buys X units of each currency).
    USD/RUB is derived as ``EURRUB / EURUSD``. Rows missing either leg are
    skipped.
    """
    root = ET.fromstring(xml_bytes)
    ns = {"ecb": "http://www.ecb.int/vocabulary/2002-08-01/eurofxref"}

    rows: list[dict] = []
    for day in root.iter(f"{{{ns['ecb']}}}Cube"):
        day_date = day.attrib.get("time")
        if not day_date:
            continue
        rub = usd = None
        for ccy in day.findall(f"{{{ns['ecb']}}}Cube"):
            code = ccy.attrib.get("currency")
            rate = _to_float(ccy.attrib.get("rate"))
            if code == "USD":
                usd = rate
            elif code == "RUB":
                rub = rate
        if usd and rub:
            rows.append({"date": day_date, "rub_per_usd": rub / usd})

    df = pd.DataFrame(rows)
    if df.empty:
        return df
    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values("date").reset_index(drop=True)
    return df

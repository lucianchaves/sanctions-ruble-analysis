"""Download primary-source FX data with local caching.

Two sources are fetched:

1. Central Bank of Russia (CBR) — the official daily reference rate for
   RUB per USD, retrieved via the CBR's ``XML_dynamic.asp`` endpoint. This
   is the primary source.

2. European Central Bank (ECB) — the euro foreign exchange reference rates
   history. USD/RUB is derived as ``EURRUB / EURUSD`` for cross-validation
   against the CBR. ECB is used rather than a market data aggregator because
   it is itself a central-bank primary source published daily at a stable
   URL.

Raw responses are cached under ``data/raw/`` keyed by download date so the
script is reproducible and network-light on re-runs.
"""

from __future__ import annotations

import datetime as dt
import re
import time
from pathlib import Path

import requests

_XML_DECL_RE = re.compile(rb"<\?xml[^>]+\?>")

from . import DATA_RAW

USER_AGENT = (
    "sanctions-ruble-analysis/1.0 (+github.com/lucianchaves) "
    "python-requests"
)

CBR_USD_ID = "R01235"  # CBR internal identifier for US Dollar
CBR_DYNAMIC_URL = "https://www.cbr.ru/scripts/XML_dynamic.asp"
ECB_HIST_URL = "https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist.xml"


def _http_get(url: str, params: dict | None = None, retries: int = 3,
              timeout: int = 45) -> bytes:
    """GET ``url`` with simple exponential backoff.

    Returns the raw response body as bytes. Raises the last exception if all
    retries are exhausted so the caller can surface a meaningful error.
    """
    last_exc: Exception | None = None
    for attempt in range(retries):
        try:
            r = requests.get(
                url,
                params=params,
                timeout=timeout,
                headers={"User-Agent": USER_AGENT},
            )
            r.raise_for_status()
            return r.content
        except requests.RequestException as exc:
            last_exc = exc
            if attempt < retries - 1:
                time.sleep(2 ** attempt)
    assert last_exc is not None
    raise last_exc


def _cache_path(name: str) -> Path:
    """Return today's cache path for a given source name."""
    stamp = dt.date.today().isoformat()
    return DATA_RAW / f"{name}_{stamp}.xml"


def _today_cached(name: str) -> Path | None:
    """Return the cache file for today if it already exists, else None."""
    p = _cache_path(name)
    return p if p.exists() and p.stat().st_size > 0 else None


def fetch_cbr_usd(
    start: dt.date,
    end: dt.date,
    chunk_years: int = 2,
) -> bytes:
    """Fetch daily RUB per USD from the CBR for ``[start, end]``.

    The CBR endpoint accepts a date range, but long ranges occasionally
    truncate. We split the request into ``chunk_years``-year chunks and
    concatenate the resulting XML fragments in a single envelope.

    Returns a bytes payload containing a synthetic ``<ValCursList>`` that
    wraps the per-chunk ``ValCurs`` responses so the parser can iterate
    once. The combined payload is cached daily.
    """
    cached = _today_cached("cbr_usd")
    if cached is not None:
        return cached.read_bytes()

    parts: list[bytes] = []
    cur_start = start
    while cur_start <= end:
        cur_end = min(
            dt.date(cur_start.year + chunk_years, cur_start.month, 1)
            - dt.timedelta(days=1),
            end,
        )
        params = {
            "date_req1": cur_start.strftime("%d/%m/%Y"),
            "date_req2": cur_end.strftime("%d/%m/%Y"),
            "VAL_NM_RQ": CBR_USD_ID,
        }
        chunk = _http_get(CBR_DYNAMIC_URL, params=params)
        # Strip any per-chunk XML declaration; we add one on the envelope.
        parts.append(_XML_DECL_RE.sub(b"", chunk, count=1).strip())
        cur_start = cur_end + dt.timedelta(days=1)

    envelope = (
        b'<?xml version="1.0" encoding="windows-1251"?><ValCursList>'
        + b"".join(parts)
        + b"</ValCursList>"
    )
    _cache_path("cbr_usd").write_bytes(envelope)
    return envelope


def fetch_ecb_history() -> bytes:
    """Download the full ECB daily FX reference rates XML (EUR base)."""
    cached = _today_cached("ecb_hist")
    if cached is not None:
        return cached.read_bytes()
    payload = _http_get(ECB_HIST_URL)
    _cache_path("ecb_hist").write_bytes(payload)
    return payload

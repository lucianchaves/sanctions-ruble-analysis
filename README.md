# Sanctions & the Ruble

A short, reproducible look at how the Russian ruble has moved alongside the
major Western sanctions waves since 2014. One Python script pulls daily USD/RUB
from the Central Bank of Russia, cross-checks it against the European Central
Bank's reference rates, merges the series with a hand-curated list of the
largest OFAC actions, and produces three static charts.

Author: **Lucian Barbosa Chaves**

## Research question

Since January 2014, how has the ruble's exchange rate against the US dollar
moved around the dates of major U.S. and allied sanctions announcements? Can
the big sanctions waves be seen in the data, and how durable is the response?

This project does not try to prove causation. Exchange rates move for a lot of
reasons: oil prices, the Central Bank of Russia's policy rate, capital
controls, war news, wider dollar cycles. What I can do with public primary
sources is line up the announcements with the daily price series and let the
reader see, for themselves, what the market did around each event.

## Data sources

Everything traces back to a central bank publication or a U.S. Treasury press
release.

**Exchange rate (primary): Central Bank of Russia.** Daily official reference
rate, fetched from the CBR's `XML_dynamic.asp` endpoint for currency
`R01235` (US dollar). Values are RUB per 1 USD.

- Endpoint: `https://www.cbr.ru/scripts/XML_dynamic.asp`
- CBR homepage: `https://www.cbr.ru/eng/`

**Exchange rate (cross-check): European Central Bank.** ECB publishes daily
euro reference rates. USD/RUB is derived as `EURRUB / EURUSD` from ECB's
historical XML file.

- Endpoint: `https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist.xml`

**Sanctions events:** curated list in `data/processed/sanctions_events.csv`.
Every row carries a direct link to the U.S. Treasury press release that
announced the action. Sources are OFAC and the Treasury Department press
center:

- OFAC Recent Actions: `https://ofac.treasury.gov/recent-actions`
- OFAC SDN List: `https://sanctionslist.ofac.treas.gov/`
- Treasury press releases: `https://home.treasury.gov/news/press-releases`

The event list covers 14 major actions between March 2014 and January 2025.
It is deliberately trimmed to the announcements that moved the news cycle and
materially expanded the sanctions regime. It is not a full inventory of every
designation, and it does not include UK- or EU-only actions.

### Why not yfinance?

I initially planned to use Yahoo Finance (`RUB=X`) as the cross-check source.
Yahoo's rate-limiting blocked all requests from the build environment at the
time I was setting this up, so I switched to ECB. ECB is arguably a better
choice anyway: it is itself a central bank, it publishes at a stable URL, and
it does not depend on an intermediary like yfinance.

## Data integrity notes

- **Caching.** The first time `main.py` runs, it downloads raw XML from CBR
  and ECB into `data/raw/` with the download date baked into the filename.
  Subsequent runs on the same day reuse the cache. Delete that directory to
  force a fresh fetch.
- **Primary-source check.** CBR is the reference rate published by the
  Russian central bank itself. ECB is used only to cross-validate. No
  data-aggregator source is in the pipeline.
- **ECB stopped publishing RUB after 2 March 2022.** The ECB ceased
  publishing a euro reference rate for the Russian ruble in early March 2022
  because the Moscow FX market was no longer functioning in a way that
  permitted a clean reference fix. That is why the cross-check goes dark in
  the `rub_usd_daily.csv` output from that date onward. The CBR series
  continues uninterrupted.
- **Snapshot timing differs.** CBR sets its daily rate on the Moscow
  interbank market (with Monday's rate fixed the previous Friday). ECB fixes
  at roughly 14:15 CET. On calm days the two agree to within half a percent.
  On volatile days (December 2014, February/March 2022) the intraday timing
  gap shows up as a meaningful percentage difference. Across the 2014-2022
  overlap period the median absolute gap is 0.54%, the mean is 0.80%, and
  there are days in the low double digits (the December 2014 "Black Tuesday"
  ruble crash shows a gap of ~20% because CBR and ECB caught the market at
  very different moments that day). Those are real volatility signatures,
  not data errors.
- **Holiday and weekend handling.** For the event-study chart the daily
  CBR series is resampled to calendar days and forward-filled. That is the
  right treatment for measuring how far the market had moved by day +N, but
  it means flat segments on weekends are not missing data; they are the
  previous trading day's rate carried forward.
- **Event dates.** Every date in the event CSV is the date of the Treasury
  press release, which in turn is the date of the OFAC designation or
  executive order. Where a designation and an executive order were signed
  on different days (the March 2022 and January 2025 actions, for example),
  the date used is the OFAC announcement date because that is what the
  market traded on.

## Setup and run

Python 3.11 or later is recommended. The code avoids 3.11-only syntax so 3.10
works too.

```
pip install -r requirements.txt
python main.py
```

That's the whole thing. On a normal connection the full run (fetch, parse,
merge, render three charts) finishes in about five to ten seconds when the
raw files are cached, and around fifteen seconds on a cold cache.

Optional flag:

```
python main.py --dump-gap
```

which prints the CBR-vs-ECB disagreement statistics as JSON after the run.

## Findings

A few things stand out once the data is in one place. These are read off the
charts and the CSV; they are observations, not a causal model.

1. **The long trajectory is one-way.** The ruble went into 2014 at about
   33 per USD and trades in the mid-70s to low-100s in 2025-26. The
   average CBR rate from January 2014 through the February 2022 invasion
   was 62.5 RUB/USD. The average since the invasion is 82.4. That is a
   32% weaker ruble on average, in a country that was already running
   capital controls and a tight monetary policy for much of the period.

2. **Two shocks dominate, and they line up with the two sanctions waves.**
   The first big move is late 2014 into early 2015, when the sectoral
   sanctions bit at the same time as the oil price collapse. The second
   is the three weeks in late February and early March 2022, when the
   ruble went from the high 70s to 120 per USD on the invasion and the
   Central Bank of Russia reserves freeze. Every other sanctions action
   in the list sits inside noisier, smaller moves.

3. **The event study leans one direction, but it is noisy.** Across all
   14 events, the average peak depreciation in the 30 trading days after
   an announcement is about 15%, and the median is around 7%. Twelve of
   fourteen events showed some ruble weakening over that window. The
   headline mean is heavily pulled by the February 2022 cluster, and
   removing those events brings the average down closer to 4-5%. Readers
   who want to know what a "typical" sanctions day does to the rate
   should look at the median line in the third chart, not the mean.

4. **The 2022 rebound was not the market saying the sanctions did not
   work.** By late June 2022 the CBR rate was back near 51 RUB/USD,
   stronger than before the invasion. That move was driven by Russia's
   mandatory FX conversion rules for exporters, sharp import
   compression, a 20% CBR policy rate, and an oil and gas windfall that
   was still flowing through pre-cap buyers. The price signal at that
   moment said more about capital controls than about demand for rubles.
   By late 2023 the rate was back through 90 and by early 2025 above
   100.

5. **Post-invasion weakening has been gradual, not episodic.** The
   January 2025 energy sector escalation, and the 2024 and 2023
   anniversary waves, do not show obvious one-day breaks in the price
   series. That is consistent with a regime where the near-term pricing
   impact of a single OFAC designation is now much smaller than the
   ongoing drag from the larger sanctions architecture, oil revenues
   working through the price cap, and capital outflow pressure.

The core conclusion is the boring one: sanctions are a force on the ruble,
visible on the biggest wave days, but not the only force and often not even
the dominant one on any given week.

## Repo structure

```
.
├── README.md
├── requirements.txt
├── .gitignore
├── main.py
├── src/
│   ├── __init__.py
│   ├── fetchers.py     CBR and ECB downloaders with retry and cache
│   ├── parsers.py      XML to pandas
│   ├── analysis.py     merge, cross-source validation, event study
│   └── charts.py       the three PNGs
├── data/
│   ├── raw/            cached XML downloads (gitignored)
│   └── processed/
│       ├── sanctions_events.csv    curated event list with Treasury URLs
│       └── rub_usd_daily.csv       merged CBR + ECB daily series
└── outputs/
    ├── 01_rub_usd_timeline.png
    ├── 02_rub_usd_2022_zoom.png
    └── 03_event_study.png
```

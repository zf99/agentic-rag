# Market: share prices and earnings releases

Price data: Yahoo Finance chart API (v8), daily closes of AAPL, SPY and QQQ from 2018-12-31 to 2026-12-21 (price cutoff). One source only, not checked against a second.

## Annual total return (%; calendar years)

| Ticker | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 to 2026-12-21 | Evidence |
|---|---|---|---|---|---|---|---|---|---|
| AAPL | 89.0 | 82.3 | 34.6 | -26.4 | 49.0 | 30.7 | 9.1 | 26.2 | [E026] |
| SPY | 31.2 | 18.3 | 28.7 | -18.2 | 26.2 | 24.9 | 17.7 | 8.5 | [E026] |
| QQQ | 39.0 | 48.4 | 27.4 | -32.6 | 54.9 | 25.6 | 20.8 | 10.9 | [E026] |

- Total return (%) = 100 x (adj_close at year end / adj_close at the last trading day of the previous year - 1); dividends reinvested, calendar years, not fiscal years.
- "2026 to 2026-12-21" = the same calculation from the last trading day of 2025 to the price cutoff (2026-12-21), a partial year, not a full year.

## One-day moves after quarterly earnings releases

| Ticker | Releases | Days up | Days down | Mean absolute move (%) | Largest rise (%) | Largest fall (%) | Mean absolute move on all trading days (%) | Evidence |
|---|---|---|---|---|---|---|---|---|
| AAPL | 32 | 15 | 17 | 3.3 | 10.5 | -7.4 | 1.3 | [E025] [E024] |

- Move = stock's close-to-close total return in percent on the first trading day after each regular quarterly earnings release (8-K Item 2.02) was filed; 32 regular releases since 2019 with a reaction day inside the price data.
- Releases = COUNT(*); Days up = number of moves above zero; Days down = number below zero.
- Mean absolute move (%) = AVG(ABS(stock_return_pct)); Largest rise (%) = MAX(stock_return_pct); Largest fall (%) = MIN(stock_return_pct).
- Mean absolute move on all trading days (%) = AVG(ABS(r)) over every AAPL trading day in prices_daily, where r = 100 x (adj_close / adj_close of the trading day before - 1) (2,004 daily returns, [E024]).

Note: about four release days a year — a small sample. The figures describe what happened on those days; they do not establish that the release caused the move and support no forecast.

# Market: share prices and earnings releases

Source: prices_daily and views annual_returns / earnings_reactions (Yahoo Finance chart API v8, not checked against a second source). Price cutoff: 2026-12-21 [E047]. Returns are total returns with dividends reinvested (adj_close), calendar years, not fiscal years.

## Annual total return (%)

| Ticker | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 to 2026-12-21 | Evidence |
|---|---|---|---|---|---|---|---|---|---|
| AAPL | 89.0 | 82.3 | 34.6 | -26.4 | 49.0 | 30.7 | 9.1 | 26.2 | [E040] |
| MSFT | 57.6 | 42.5 | 52.5 | -28.0 | 58.2 | 12.9 | 15.6 | -4.4 | [E040] |
| GOOGL | 28.2 | 30.9 | 65.3 | -39.1 | 58.3 | 36.0 | 66.0 | -7.0 | [E040] |
| SPY | 31.2 | 18.3 | 28.7 | -18.2 | 26.2 | 24.9 | 17.7 | 8.5 | [E040] |
| QQQ | 39.0 | 48.4 | 27.4 | -32.6 | 54.9 | 25.6 | 20.8 | 10.9 | [E040] |

Annual total return = 100 x (adj_close at year end / adj_close at the last trading day of the previous year - 1). The column "2026 to 2026-12-21" is the return from the end of 2025 to the price cutoff (is_partial = 1), not a full year.

## One-day moves after quarterly earnings releases

Regular quarterly releases since 2019 (is_regular_release = 1). A move is the stock's total return on the first trading day after the release was filed (stock_return_pct in earnings_reactions).

| Ticker | Releases | Days up | Days down | Mean absolute move (%) | Largest rise (%) | Largest fall (%) | Mean absolute move on all trading days (%) | Evidence |
|---|---|---|---|---|---|---|---|---|
| AAPL | 32 | 15 | 17 | 3.3 | 10.5 | -7.4 | 1.3 | [E039] [E038] |
| MSFT | 32 | 16 | 16 | 4.0 | 15.5 | -10.0 | 1.3 | [E039] [E038] |
| GOOGL | 32 | 17 | 15 | 5.4 | 10.2 | -12.6 | 1.4 | [E039] [E038] |

Releases = COUNT(*) of regular releases with a reaction day; Days up / Days down = number of moves above / below zero; Mean absolute move = AVG(ABS(stock_return_pct)); Largest rise = MAX(stock_return_pct); Largest fall = MIN(stock_return_pct). Mean absolute move on all trading days = AVG(ABS(r)) over every trading day of the ticker in prices_daily, where r = 100 x (adj_close / adj_close of the trading day before - 1), computed with LAG. All 32 regular releases per company have a reaction day in prices_daily [E048].

This is a description of a small sample (about four days a year per company). It gives no reason for a move, does not set a move against what the company reported, and supports no forecast.

# Market: share prices and earnings releases

Prices: Yahoo Finance chart API (v8), daily closes 2018-12-31 to 2026-12-21 (price cutoff, market_meta 'price_cutoff_date'). One source, not checked against a second. Returns use adj_close (dividends reinvested). Calendar years, not fiscal years.

## Annual total return

| Ticker | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 to 2026-12-21 | Evidence |
|---|---|---|---|---|---|---|---|---|---|
| AAPL | 89.0 | 82.3 | 34.6 | -26.4 | 49.0 | 30.7 | 9.1 | 26.2 | [E048] |
| MSFT | 57.6 | 42.5 | 52.5 | -28.0 | 58.2 | 12.9 | 15.6 | -4.4 | [E048] |
| GOOGL | 28.2 | 30.9 | 65.3 | -39.1 | 58.3 | 36.0 | 66.0 | -7.0 | [E048] |
| SPY | 31.2 | 18.3 | 28.7 | -18.2 | 26.2 | 24.9 | 17.7 | 8.5 | [E048] |
| QQQ | 39.0 | 48.4 | 27.4 | -32.6 | 54.9 | 25.6 | 20.8 | 10.9 | [E048] |

Annual total return = 100 x (adj_close at year-end / adj_close at previous year-end - 1); dividends reinvested. The column "2026 to 2026-12-21" is the return from the last trading day of 2025 to the price cutoff 2026-12-21, not a full calendar year.

## One-day moves after quarterly earnings releases

Reaction day = first trading day whose close-to-close return can reflect the 8-K Item 2.02 filing; regular quarterly releases only (is_regular_release = 1).

| Ticker | Releases | Days up | Days down | Mean absolute move (%) | Largest rise (%) | Largest fall (%) | Mean absolute move on all trading days (%) | Evidence |
|---|---|---|---|---|---|---|---|---|
| AAPL | 32 | 15 | 17 | 3.3 | 10.5 | -7.4 | 1.3 | [E046] |
| MSFT | 32 | 16 | 16 | 4.0 | 15.5 | -10.0 | 1.3 | [E046] |
| GOOGL | 32 | 17 | 15 | 5.4 | 10.2 | -12.6 | 1.4 | [E046] |

Move = stock_return_pct = 100 x (adj_close on reaction day / adj_close on previous trading day - 1). Releases = COUNT(*). Days up = moves above zero; days down = moves below zero. Mean absolute move = AVG(ABS(stock_return_pct)). Largest rise = MAX(stock_return_pct); largest fall = MIN(stock_return_pct). Mean absolute move on all trading days = AVG(ABS(r)) over every trading day of that ticker, r = 100 x (adj_close / adj_close of the prior trading day - 1).

Note: a small sample (about four days per company and year). The figures describe what happened on those days; they do not establish that a release caused the move and support no forecast.

### Cost

| run | data | mode | tokens | cache hits (% of prompt) | completion tokens | of which reasoning | model calls | minutes | CNY | CNY at off-peak prices |
|---|---|---|---|---|---|---|---|---|---|---|
| `dev01-v1-aapl` | v1 | isolated | 5,562,167 | 93 | 116,993 | 44,115 | 97 | 5.9 | 1.95 (peak) | 0.97 |
| `dev02-v1` | v1 | isolated | 3,213,315 | 78 | 249,176 | 117,663 | 100 | 6.6 | 3.42 (peak) | 1.71 |
| `final-v1-a` | v1 | isolated | 1,326,714 | 58 | 138,962 | 58,033 | 67 | 3.1 | 1.06 | 1.06 |
| `final-v1-b` | v1 | isolated | 1,289,125 | 57 | 142,241 | 60,254 | 64 | 2.8 | 1.07 | 1.07 |
| `final-v1-c` | v1 | isolated | 1,577,985 | 64 | 150,768 | 64,964 | 72 | 3.3 | 1.13 | 1.13 |
| `abl-v1-oldloop` | v1 | old-loop | 327,938 | 67 | 22,703 | 9,464 | 6 | 1.7 | 0.39 (peak) | 0.19 |
| `abl-v1-oldloop-raised` | v1 | old-loop | 417,044 | 72 | 25,709 | 11,726 | 6 | 1.9 | 0.44 (peak) | 0.22 |
| `abl-v1-single` | v1 | single | 923,577 | 83 | 59,889 | 28,558 | 16 | 3.1 | 0.40 | 0.40 |
| `abl-v1-single-2` | v1 | single | 711,238 | 75 | 53,923 | 27,863 | 12 | 2.6 | 0.39 | 0.39 |
| `abl-v1-fork` | v1 | fork | 1,745,344 | 66 | 145,681 | 55,768 | 65 | 2.6 | 1.15 | 1.15 |
| `abl-v1-fork-2` | v1 | fork | 1,712,038 | 67 | 146,712 | 56,724 | 63 | 2.8 | 1.13 | 1.13 |
| `neg-v1-aapl` | v1 | isolated | 608,503 | 69 | 55,989 | 27,746 | 34 | 2.4 | 0.40 | 0.40 |
| `dev03-v2-msft` | v2 | isolated | 1,300,528 | 69 | 105,996 | 46,399 | 53 | 4.9 | 1.62 (peak) | 0.81 |
| `dev04-v2` | v2 | isolated | 3,303,886 | 65 | 335,059 | 119,886 | 113 | 7.8 | 4.81 (peak) | 2.40 |
| `final-v2-1c †` | v2 | isolated | 2,548,660 | 60 | 304,323 | 145,195 | 100 | 10.2 | 4.29 (peak) | 2.14 |
| `abl-v2-oldloop-raised` | v2 | old-loop | 776,046 | 72 | 34,893 | 9,846 | 9 | 2.3 | 0.71 (peak) | 0.35 |
| `dev05-v2-aapl-prices` | v2 + prices | isolated | 1,266,523 | 69 | 101,348 | 47,505 | 56 | 3.0 | 0.78 | 0.78 |
| `final-v2-prices-a` | v2 + prices | isolated | 2,772,603 | 64 | 266,759 | 119,528 | 110 | 4.8 | 1.99 | 1.99 |
| `final-v2-prices-b` | v2 + prices | isolated | 2,579,810 | 60 | 272,214 | 123,344 | 103 | 3.9 | 2.03 | 2.03 |
| `abl-v2-prices-single` | v2 + prices | single | 1,058,456 | 85 | 57,359 | 15,529 | 22 | 2.8 | 0.39 | 0.39 |

### Depth: what each run read and what its report uses

| run | SQL calls | searches | quotations checked by tool | quotations in report | filings quoted | pages quoted | figures in sentences | tables | report (KB) |
|---|---|---|---|---|---|---|---|---|---|
| `dev01-v1-aapl` | 35 | 21 | 147 | 30 | 2 | 18 | 57 | 6 | 19.9 |
| `dev02-v1` | 60 | 83 | 239 | 75 | 6 | 56 | 94 | 21 | 44.6 |
| `final-v1-a` | 24 | 70 | 178 | 61 | 6 | 48 | 87 | 16 | 34.3 |
| `final-v1-b` | 24 | 71 | 208 | 50 | 6 | 35 | 109 | 16 | 31.5 |
| `final-v1-c` | 25 | 71 | 215 | 68 | 6 | 45 | 138 | 16 | 34.7 |
| `abl-v1-oldloop` | 7 | 18 | n/a | 72 | 6 | 32 | 91 | 15 | 27.7 |
| `abl-v1-oldloop-raised` | 6 | 23 | n/a | 70 | 6 | 36 | 88 | 16 | 31.3 |
| `abl-v1-single` | 9 | 25 | 68 | 69 | 6 | 43 | 80 | 16 | 34.7 |
| `abl-v1-single-2` | 10 | 24 | 73 | 48 | 6 | 37 | 102 | 16 | 30.1 |
| `abl-v1-fork` | 25 | 70 | 204 | 71 | 6 | 48 | 82 | 16 | 36.6 |
| `abl-v1-fork-2` | 16 | 71 | 217 | 66 | 6 | 47 | 94 | 16 | 37.4 |
| `neg-v1-aapl` | 10 | 24 | 58 | 25 | 2 | 20 | 39 | 5 | 15.4 |
| `dev03-v2-msft` | 20 | 49 | 135 | 27 | 4 | 21 | 45 | 9 | 20.7 |
| `dev04-v2` | 64 | 131 | 388 | 57 | 11 | 47 | 172 | 27 | 47.2 |
| `final-v2-1c †` | 36 | 129 | 363 | 93 | 11 | 76 | 86 | 27 | 55.3 |
| `abl-v2-oldloop-raised` | 30 | 27 | n/a | 73 | 11 | 42 | 117 | 27 | 47.2 |
| `dev05-v2-aapl-prices` | 24 | 48 | 126 | 17 | 4 | 15 | 57 | 10 | 18.6 |
| `final-v2-prices-a` | 42 | 128 | 346 | 44 | 11 | 38 | 237 | 29 | 44.9 |
| `final-v2-prices-b` | 40 | 131 | 374 | 64 | 11 | 52 | 228 | 29 | 46.3 |
| `abl-v2-prices-single` | 18 | 20 | 39 | 43 | 11 | 32 | 89 | 29 | 42.0 |

### Where the money went (CNY per agent role)

| run | lead | financial_analyst | filing_reader | fact_checker | all |
|---|---|---|---|---|---|
| `dev01-v1-aapl` | 0.15 | 0.17 | 0.64 | 0.99 | 1.95 |
| `dev02-v1` | 0.41 | 0.59 | 1.89 | 0.53 | 3.42 |
| `final-v1-a` | 0.09 | 0.09 | 0.79 | 0.09 | 1.06 |
| `final-v1-b` | 0.07 | 0.10 | 0.80 | 0.10 | 1.07 |
| `final-v1-c` | 0.12 | 0.10 | 0.81 | 0.10 | 1.13 |
| `abl-v1-single` | 0.40 | n/a | n/a | n/a | 0.40 |
| `abl-v1-single-2` | 0.39 | n/a | n/a | n/a | 0.39 |
| `abl-v1-fork` | 0.09 | 0.13 | 0.85 | 0.09 | 1.15 |
| `abl-v1-fork-2` | 0.09 | 0.10 | 0.83 | 0.11 | 1.13 |
| `neg-v1-aapl` | 0.06 | 0.03 | 0.24 | 0.08 | 0.40 |
| `dev03-v2-msft` | 0.20 | 0.15 | 1.02 | 0.25 | 1.62 |
| `dev04-v2` | 0.39 | 1.08 | 2.89 | 0.45 | 4.81 |
| `final-v2-1c †` | 0.70 | 0.45 | 2.78 | 0.36 | 4.29 |
| `dev05-v2-aapl-prices` | 0.10 | 0.08 | 0.49 | 0.10 | 0.78 |
| `final-v2-prices-a` | 0.19 | 0.28 | 1.34 | 0.18 | 1.99 |
| `final-v2-prices-b` | 0.17 | 0.29 | 1.42 | 0.16 | 2.03 |
| `abl-v2-prices-single` | 0.39 | n/a | n/a | n/a | 0.39 |

† went on from the state in which another run ended: every figure is the sum of both parts.
(peak): started in DeepSeek's peak hours, when every token costs twice the normal price. "CNY at off-peak prices" halves those, so that all rows are comparable.

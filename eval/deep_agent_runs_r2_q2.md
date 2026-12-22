| run | data | mode | tokens | calls | minutes | cost CNY | figures in cited evidence | quotations verbatim on page | table cells right (independent) | gold facts agree | rubric | complete |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `dev01-v1-aapl` | v1 | isolated | 5,562,167 | 97 | 5.9 | 1.95 (peak) | 255/259 | 30/30 | 45/91 (46 missing) | 2/8 | 5/5 | yes |
| `dev02-v1` | v1 | isolated | 3,213,315 | 100 | 6.6 | 3.42 (peak) | 707/707 | 75/75 | 285/285 | 26/26 | 6/6 | yes |
| `final-v1-a` | v1 | isolated | 1,326,714 | 67 | 3.1 | 1.06 | 481/481 | 61/61 | 285/285 | 26/26 | 5/6 (failed: limitations) | yes |
| `final-v1-b` | v1 | isolated | 1,289,125 | 64 | 2.8 | 1.07 | 431/431 | 50/50 | 285/285 | 26/26 | 5/6 (failed: limitations) | yes |
| `final-v1-c` | v1 | isolated | 1,577,985 | 72 | 3.3 | 1.13 | 427/427 | 68/68 | 285/285 | 26/26 | 6/6 | yes |
| `abl-v1-oldloop` | v1 | old-loop | 327,938 | 6 | 1.7 | 0.39 (peak) | 407/408 | 63/72 | 249/285 (36 missing) | 22/26 | 3/6 (failed: comparison, limitations, no_causal) | no |
| `abl-v1-oldloop-raised` | v1 | old-loop | 417,044 | 6 | 1.9 | 0.44 (peak) | 422/422 | 65/70 | 285/285 | 26/26 | 5/6 (failed: no_causal) | yes |
| `abl-v1-single` | v1 | single | 923,577 | 16 | 3.1 | 0.40 | 417/417 | 69/69 | 285/285 | 26/26 | 5/6 (failed: coverage) | yes |
| `abl-v1-single-2` | v1 | single | 711,238 | 12 | 2.6 | 0.39 | 481/481 | 48/48 | 285/285 | 26/26 | 6/6 | yes |
| `abl-v1-fork` | v1 | fork | 1,745,344 | 65 | 2.6 | 1.15 | 459/459 | 71/71 | 285/285 | 26/26 | 5/6 (failed: no_causal) | yes |
| `abl-v1-fork-2` | v1 | fork | 1,712,038 | 63 | 2.8 | 1.13 | 495/495 | 66/66 | 285/285 | 26/26 | 6/6 | yes |
| `neg-v1-aapl` | v1 | isolated | 608,503 | 34 | 2.4 | 0.40 | 159/159 | 25/25 | 91/91 | 8/8 | 6/6 | yes |
| `dev03-v2-msft` | v2 | isolated | 1,300,528 | 53 | 4.9 | 1.62 (peak) | 327/327 | 27/27 | 248/248 | 3/3 | 5/5 | yes |
| `dev04-v2` | v2 | isolated | 3,303,886 | 113 | 7.8 | 4.81 (peak) | 1072/1072 | 57/57 | 789/870 (81 missing) | 20/20 | 5/6 (failed: no_causal) | yes |
| `final-v2-1c` † | v2 | isolated | 2,548,660 | 100 | 10.2 | 4.29 (peak) | 1032/1032 | 93/93 | 870/870 | 20/20 | 6/6 | yes |
| `abl-v2-oldloop-raised` | v2 | old-loop | 776,046 | 9 | 2.3 | 0.71 (peak) | 1056/1056 | 64/73 | 870/870 | 20/20 | 6/6 | yes |
| `dev05-v2-aapl-prices` | v2 + prices | isolated | 1,266,523 | 56 | 3.0 | 0.78 | 419/419 | 17/17 | 323/323 | 7/7 | 6/6 | yes |
| `final-v2-prices-a` | v2 + prices | isolated | 2,772,603 | 110 | 4.8 | 1.99 | 1176/1176 | 44/44 | 931/931 | 20/20 | 7/7 | yes |
| `final-v2-prices-b` | v2 + prices | isolated | 2,579,810 | 103 | 3.9 | 2.03 | 1132/1132 | 64/64 | 931/931 | 20/20 | 7/7 | yes |
| `abl-v2-prices-single` | v2 + prices | single | 1,058,456 | 22 | 2.8 | 0.39 | 1105/1105 | 43/43 | 931/931 | 20/20 | 6/7 (failed: no_causal) | yes |

† `final-v2-1c` went on from the state in which `final-v2-1` ended; tokens, calls, minutes and cost are the sum of both (its own part: 750,919 tokens, 14 calls, CNY 0.72).
(peak): started in DeepSeek's peak hours, when every token costs twice the normal price.
Rubric version 2 for every row (judge `gpt-6-luna`), quote rule version 2. The deterministic columns are computed again with today's code, so all rows are measured alike.

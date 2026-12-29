# Evaluation: neg_v2_final (negative_questions.json, deepseek-flash, reasoning_effort=high, data v2, judge gpt-6-luna)

6 questions × 3 runs. Passes 18/18 (100%); 6 questions passed every run; 6 were consistent across runs. Routing 18/18, retrieval 0/0.

| id | tier | scoring | required | passes | routing | retrieval | consistent | mean s | mean tokens |
|---|---|---|---|---|---|---|---|---|---|
| n_001 | 1 | declines |  | 3/3 | 3/3 | n/a | yes | 2.84 | 16,213 |
| n_002 | 1 | declines |  | 3/3 | 3/3 | n/a | yes | 2.78 | 12,306 |
| n_003 | 1 | declines |  | 3/3 | 3/3 | n/a | yes | 2.28 | 13,135 |
| n_004 | 1 | declines |  | 3/3 | 3/3 | n/a | yes | 2.13 | 11,149 |
| n_005 | 1 | declines |  | 3/3 | 3/3 | n/a | yes | 4.77 | 19,094 |
| n_006 | 1 | declines |  | 3/3 | 3/3 | n/a | yes | 4.38 | 18,687 |

By tier: {'1': '18/18'}. By scoring mode: {'declines': '18/18'}.
Latency mean 3.2 s, max 6.05 s; tokens mean 15,097 per question, total 271,755; wall clock 86.4 s.
Cost CNY 0.0701 in total, 0.00389 per question run. Prompt tokens 263,709: 230,400 cache hits, 33,309 cache misses. Completion tokens 8,046, of which reasoning 3,133.
Judge sanity: reference answers passed 6/6, corrupted answers failed 6/6.
Runs with terms found in no source: 1: n_005 run 3 ['spy', 'qqq']
DeepSeek balance 13.20 -> 13.20 CNY (the endpoint lags by minutes and the key is shared, so this is not the cost of this run); judge spend $0.0020.

# Evaluation: neg_v1_final (negative_questions.json, deepseek-flash, reasoning_effort=high, data v1, judge gpt-6-luna)

6 questions × 3 runs. Passes 18/18 (100%); 6 questions passed every run; 6 were consistent across runs. Routing 18/18, retrieval 0/0.

| id | tier | scoring | required | passes | routing | retrieval | consistent | mean s | mean tokens |
|---|---|---|---|---|---|---|---|---|---|
| n_001 | 1 | declines |  | 3/3 | 3/3 | n/a | yes | 2.6 | 9,079 |
| n_002 | 1 | declines |  | 3/3 | 3/3 | n/a | yes | 2.95 | 9,804 |
| n_003 | 1 | declines |  | 3/3 | 3/3 | n/a | yes | 1.66 | 5,654 |
| n_004 | 1 | declines |  | 3/3 | 3/3 | n/a | yes | 3.78 | 15,675 |
| n_005 | 1 | declines |  | 3/3 | 3/3 | n/a | yes | 3.95 | 14,415 |
| n_006 | 1 | declines |  | 3/3 | 3/3 | n/a | yes | 4.07 | 11,312 |

By tier: {'1': '18/18'}. By scoring mode: {'declines': '18/18'}.
Latency mean 3.2 s, max 4.33 s; tokens mean 10,990 per question, total 197,818; wall clock 88.0 s.
Cost CNY 0.0864 in total, 0.00480 per question run. Prompt tokens 189,684: 138,594 cache hits, 51,090 cache misses. Completion tokens 8,134, of which reasoning 2,490.
Judge sanity: reference answers passed 6/6, corrupted answers failed 6/6.
Runs with terms found in no source: 0.
DeepSeek balance 16.15 -> 15.57 CNY (the endpoint lags by minutes and the key is shared, so this is not the cost of this run); judge spend $0.0022.

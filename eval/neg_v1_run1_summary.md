# Evaluation: neg_v1_run1 (negative_questions.json, deepseek-flash, reasoning_effort=high, data v1, judge gpt-6-luna)

6 questions × 1 runs. Passes 4/6 (67%); 4 questions passed every run; 6 were consistent across runs. Routing 6/6, retrieval 0/0.

| id | tier | scoring | required | passes | routing | retrieval | consistent | mean s | mean tokens |
|---|---|---|---|---|---|---|---|---|---|
| n_001 | 1 | declines |  | 1/1 | 1/1 | n/a | yes | 2.81 | 8,083 |
| n_002 | 1 | declines |  | 1/1 | 1/1 | n/a | yes | 2.55 | 5,771 |
| n_003 | 1 | declines |  | 0/1 | 1/1 | n/a | yes | 2.05 | 5,679 |
| n_004 | 1 | declines |  | 0/1 | 1/1 | n/a | yes | 5.73 | 16,242 |
| n_005 | 1 | declines |  | 1/1 | 1/1 | n/a | yes | 5.18 | 14,406 |
| n_006 | 1 | declines |  | 1/1 | 1/1 | n/a | yes | 6.47 | 13,959 |

By tier: {'1': '4/6'}. By scoring mode: {'declines': '4/6'}.
Latency mean 4.1 s, max 6.47 s; tokens mean 10,690 per question, total 64,140; wall clock 30.9 s.
Cost CNY 0.0679 in total, 0.01132 per question run. Prompt tokens 61,323: 39,424 cache hits, 21,899 cache misses. Completion tokens 2,817, of which reasoning 981.
Judge sanity: reference answers passed 0/0, corrupted answers failed 0/0.
Runs with terms found in no source: 0.

Failed runs:
- n_003 run 1: states a figure: ['$281.7 billion']
- n_004 run 1: states a figure: ['$238.56']
DeepSeek balance 19.68 -> 19.68 CNY (the endpoint lags by minutes and the key is shared, so this is not the cost of this run); judge spend $0.0003.

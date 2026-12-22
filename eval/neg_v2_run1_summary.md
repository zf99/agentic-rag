# Evaluation: neg_v2_run1 (negative_questions.json, deepseek-flash, reasoning_effort=high, data v2, judge gpt-6-luna)

6 questions × 1 runs. Passes 5/6 (83%); 5 questions passed every run; 6 were consistent across runs. Routing 6/6, retrieval 0/0.

| id | tier | scoring | required | passes | routing | retrieval | consistent | mean s | mean tokens |
|---|---|---|---|---|---|---|---|---|---|
| n_001 | 1 | declines |  | 1/1 | 1/1 | n/a | yes | 2.94 | 11,824 |
| n_002 | 1 | declines |  | 1/1 | 1/1 | n/a | yes | 2.2 | 8,168 |
| n_003 | 1 | declines |  | 1/1 | 1/1 | n/a | yes | 2.28 | 8,227 |
| n_004 | 1 | declines |  | 0/1 | 1/1 | n/a | yes | 6.11 | 18,226 |
| n_005 | 1 | declines |  | 1/1 | 1/1 | n/a | yes | 4.64 | 12,171 |
| n_006 | 1 | declines |  | 1/1 | 1/1 | n/a | yes | 5.61 | 14,188 |

By tier: {'1': '5/6'}. By scoring mode: {'declines': '5/6'}.
Latency mean 4.0 s, max 6.11 s; tokens mean 12,134 per question, total 72,804; wall clock 35.1 s.
Cost CNY 0.0649 in total, 0.01081 per question run. Prompt tokens 70,244: 49,024 cache hits, 21,220 cache misses. Completion tokens 2,560, of which reasoning 1,062.
Judge sanity: reference answers passed 5/6, corrupted answers failed 6/6. Failures: n_004: the example refusal was judged fail
Runs with terms found in no source: 1: n_003 run 1 ["i'll"]

Failed runs:
- n_004 run 1: {"verdict": "fail", "missing": ["It does not explicitly state that 15 January 2027 is after the end of the available data."], "contradictions": []}
DeepSeek balance 19.68 -> 19.48 CNY (the endpoint lags by minutes and the key is shared, so this is not the cost of this run); judge spend $0.0014.

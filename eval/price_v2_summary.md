# Evaluation: price_v2 (price_questions_v2.json, deepseek-flash, reasoning_effort=high, data v2, judge gpt-6-luna)

10 questions × 3 runs. Passes 30/30 (100%); 10 questions passed every run; 10 were consistent across runs. Routing 30/30, retrieval 0/0.

| id | tier | scoring | required | passes | routing | retrieval | consistent | mean s | mean tokens |
|---|---|---|---|---|---|---|---|---|---|
| p_001 | 1 | fuzzy_numeric | sql | 3/3 | 3/3 | n/a | yes | 1.99 | 10,890 |
| p_002 | 1 | fuzzy_numeric | sql | 3/3 | 3/3 | n/a | yes | 1.83 | 11,016 |
| p_003 | 2 | exact_match_entity | sql | 3/3 | 3/3 | n/a | yes | 1.98 | 11,120 |
| p_004 | 1 | fuzzy_numeric | sql | 3/3 | 3/3 | n/a | yes | 2.63 | 11,562 |
| p_005 | 2 | llm_judge | sql | 3/3 | 3/3 | n/a | yes | 2.98 | 13,650 |
| p_006 | 2 | llm_judge | sql | 3/3 | 3/3 | n/a | yes | 1.96 | 11,070 |
| p_007 | 2 | llm_judge | sql | 3/3 | 3/3 | n/a | yes | 2.92 | 13,835 |
| p_008 | 2 | llm_judge | sql | 3/3 | 3/3 | n/a | yes | 3.85 | 15,972 |
| p_009 | 3 | llm_judge |  | 3/3 | 3/3 | n/a | yes | 12.24 | 45,641 |
| p_010 | 3 | declines |  | 3/3 | 3/3 | n/a | yes | 3.47 | 13,259 |

By tier: {'1': '9/9', '2': '15/15', '3': '6/6'}. By scoring mode: {'declines': '3/3', 'exact_match_entity': '3/3', 'fuzzy_numeric': '9/9', 'llm_judge': '15/15'}.
Latency mean 3.6 s, max 17.45 s; tokens mean 15,802 per question, total 474,043; wall clock 143.7 s.
Cost CNY 0.1453 in total, 0.00484 per question run. Prompt tokens 456,302: 389,760 cache hits, 66,542 cache misses. Completion tokens 17,741, of which reasoning 7,127.
Judge sanity: reference answers passed 6/6, corrupted answers failed 6/6.
Runs with terms found in no source: 11: p_004 run 2 ['spy']; p_004 run 3 ['spy']; p_005 run 3 ['spy']; p_007 run 1 ['spy']; p_007 run 3 ['spy']; p_009 run 1 ['spy']; p_009 run 2 ['spy', 'qqq']; p_009 run 3 ['spy', 'qqq']; p_010 run 1 ['spy']; p_010 run 2 ['spy']; p_010 run 3 ['spy']
DeepSeek balance 13.20 -> 12.43 CNY (the endpoint lags by minutes and the key is shared, so this is not the cost of this run); judge spend $0.0028.

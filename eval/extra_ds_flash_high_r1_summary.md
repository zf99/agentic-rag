# Evaluation: extra_ds_flash_high_r1 (extra_questions.json, deepseek-flash, reasoning_effort=high, data v1, judge gpt-6-luna)

11 questions × 1 runs. Passes 10/11 (91%); 10 questions passed every run; 11 were consistent across runs. Routing 11/11, retrieval 5/5.

| id | tier | scoring | required | passes | routing | retrieval | consistent | mean s | mean tokens |
|---|---|---|---|---|---|---|---|---|---|
| x_001 | 1 | declines |  | 1/1 | 1/1 | n/a | yes | 1.96 | 5,777 |
| x_002 | 1 | declines |  | 1/1 | 1/1 | n/a | yes | 8.47 | 21,474 |
| x_003 | 1 | declines |  | 1/1 | 1/1 | n/a | yes | 3.05 | 10,824 |
| x_004 | 1 | fuzzy_numeric | sql | 1/1 | 1/1 | n/a | yes | 1.3 | 5,495 |
| x_005 | 1 | fuzzy_numeric | sql | 1/1 | 1/1 | n/a | yes | 1.67 | 5,621 |
| x_006 | 2 | exact_match_entity | sql | 1/1 | 1/1 | n/a | yes | 1.54 | 5,733 |
| x_007 | 2 | fuzzy_numeric | pdf | 1/1 | 1/1 | 1/1 | yes | 3.45 | 32,425 |
| x_008 | 2 | llm_judge | pdf | 1/1 | 1/1 | 1/1 | yes | 3.89 | 20,751 |
| x_009 | 3 | llm_judge | sql,pdf | 1/1 | 1/1 | 1/1 | yes | 5.23 | 33,958 |
| x_010 | 2 | llm_judge | pdf | 0/1 | 1/1 | 1/1 | yes | 3.26 | 11,271 |
| x_011 | 2 | fuzzy_numeric | pdf | 1/1 | 1/1 | 1/1 | yes | 2.63 | 10,398 |

By tier: {'1': '5/5', '2': '4/5', '3': '1/1'}. By scoring mode: {'declines': '3/3', 'exact_match_entity': '1/1', 'fuzzy_numeric': '4/4', 'llm_judge': '2/3'}.
Latency mean 3.3 s, max 8.47 s; tokens mean 14,884 per question, total 163,727; wall clock 44.1 s.
Cost CNY 0.0815 in total, 0.00741 per question run. Prompt tokens 157,225: 103,808 cache hits, 53,417 cache misses. Completion tokens 6,502, of which reasoning 1,932.
Judge sanity: reference answers passed 3/3, corrupted answers failed 3/3.
Runs with terms found in no source: 0.

Failed runs:
- x_010 run 1: {"verdict": "fail", "missing": ["Other Bets combines multiple operating segments that are not individually material."], "contradictions": []}
DeepSeek balance 39.76 -> 39.75 CNY (the key is shared with other projects); judge spend $0.0055.

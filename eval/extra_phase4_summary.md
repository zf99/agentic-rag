# Evaluation: extra_phase4 (extra_questions.json, deepseek-flash, reasoning_effort=high, data v1, judge gpt-6-luna)

11 questions × 3 runs. Passes 31/33 (94%); 10 questions passed every run; 10 were consistent across runs. Routing 33/33, retrieval 15/15.

| id | tier | scoring | required | passes | routing | retrieval | consistent | mean s | mean tokens |
|---|---|---|---|---|---|---|---|---|---|
| x_001 | 1 | declines |  | 3/3 | 3/3 | n/a | yes | 2.25 | 7,227 |
| x_002 | 1 | declines |  | 3/3 | 3/3 | n/a | yes | 4.83 | 12,512 |
| x_003 | 1 | declines |  | 3/3 | 3/3 | n/a | yes | 3.12 | 11,467 |
| x_004 | 1 | fuzzy_numeric | sql | 3/3 | 3/3 | n/a | yes | 1.57 | 5,499 |
| x_005 | 1 | fuzzy_numeric | sql | 3/3 | 3/3 | n/a | yes | 1.4 | 5,506 |
| x_006 | 2 | exact_match_entity | sql | 3/3 | 3/3 | n/a | yes | 1.7 | 5,731 |
| x_007 | 2 | fuzzy_numeric | pdf | 3/3 | 3/3 | 3/3 | yes | 3.14 | 22,321 |
| x_008 | 2 | llm_judge | pdf | 3/3 | 3/3 | 3/3 | yes | 2.15 | 10,879 |
| x_009 | 3 | llm_judge | sql,pdf | 3/3 | 3/3 | 3/3 | yes | 5.63 | 30,357 |
| x_010 | 2 | llm_judge | pdf | 1/3 | 3/3 | 3/3 | no | 4.84 | 24,166 |
| x_011 | 2 | fuzzy_numeric | pdf | 3/3 | 3/3 | 3/3 | yes | 2.45 | 11,337 |

By tier: {'1': '15/15', '2': '13/15', '3': '3/3'}. By scoring mode: {'declines': '9/9', 'exact_match_entity': '3/3', 'fuzzy_numeric': '12/12', 'llm_judge': '7/9'}.
Latency mean 3.0 s, max 6.66 s; tokens mean 13,364 per question, total 441,002; wall clock 127.6 s.
Cost CNY 0.2301 in total, 0.00697 per question run. Prompt tokens 425,027: 264,064 cache hits, 160,963 cache misses. Completion tokens 15,975, of which reasoning 4,073.
Judge sanity: reference answers passed 3/3, corrupted answers failed 3/3.
Runs with terms found in no source: 0.

Failed runs:
- x_010 run 1: {"verdict": "fail", "missing": ["Other Bets combines multiple operating segments that are not individually material."], "contradictions": []}
- x_010 run 3: {"verdict": "fail", "missing": ["Other Bets combines multiple operating segments that are not individually material."], "contradictions": []}
DeepSeek balance 16.15 -> 15.57 CNY (the endpoint lags by minutes and the key is shared, so this is not the cost of this run); judge spend $0.0022.

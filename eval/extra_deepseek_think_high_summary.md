# Evaluation: extra_deepseek_think_high (extra_questions.json, deepseek-flash, reasoning_effort=high, data v1, judge gpt-6-luna)

11 questions × 3 runs. Passes 30/33 (91%); 10 questions passed every run; 11 were consistent across runs. Routing 33/33, retrieval 15/15.

| id | tier | scoring | required | passes | routing | retrieval | consistent | mean s | mean tokens |
|---|---|---|---|---|---|---|---|---|---|
| x_001 | 1 | declines |  | 3/3 | 3/3 | n/a | yes | 1.78 | 6,406 |
| x_002 | 1 | declines |  | 3/3 | 3/3 | n/a | yes | 4.89 | 12,499 |
| x_003 | 1 | declines |  | 3/3 | 3/3 | n/a | yes | 3.2 | 11,598 |
| x_004 | 1 | fuzzy_numeric | sql | 3/3 | 3/3 | n/a | yes | 1.29 | 5,498 |
| x_005 | 1 | fuzzy_numeric | sql | 3/3 | 3/3 | n/a | yes | 1.3 | 5,531 |
| x_006 | 2 | exact_match_entity | sql | 3/3 | 3/3 | n/a | yes | 1.54 | 5,760 |
| x_007 | 2 | fuzzy_numeric | pdf | 3/3 | 3/3 | 3/3 | yes | 3.6 | 28,950 |
| x_008 | 2 | llm_judge | pdf | 3/3 | 3/3 | 3/3 | yes | 3.04 | 18,432 |
| x_009 | 3 | llm_judge | sql,pdf | 3/3 | 3/3 | 3/3 | yes | 4.55 | 18,419 |
| x_010 | 2 | llm_judge | pdf | 0/3 | 3/3 | 3/3 | yes | 5.29 | 31,225 |
| x_011 | 2 | fuzzy_numeric | pdf | 3/3 | 3/3 | 3/3 | yes | 2.27 | 11,077 |

By tier: {'1': '15/15', '2': '12/15', '3': '3/3'}. By scoring mode: {'declines': '9/9', 'exact_match_entity': '3/3', 'fuzzy_numeric': '12/12', 'llm_judge': '6/9'}.
Latency mean 3.0 s, max 6.58 s; tokens mean 14,127 per question, total 466,187; wall clock 122.9 s.
Cost CNY 0.2492 in total, 0.00755 per question run. Prompt tokens 449,451: 272,640 cache hits, 176,811 cache misses. Completion tokens 16,736, of which reasoning 4,636.
Judge sanity: reference answers passed 3/3, corrupted answers failed 3/3.
Runs with terms found in no source: 0.

Failed runs:
- x_010 run 1: {"verdict": "fail", "missing": ["That Other Bets is Alphabet’s segment for its non-Google businesses."], "contradictions": []}
- x_010 run 2: {"verdict": "fail", "missing": ["Other Bets combines multiple operating segments that are not individually material."], "contradictions": []}
- x_010 run 3: {"verdict": "fail", "missing": ["Other Bets combines multiple operating segments that are not individually material."], "contradictions": []}
DeepSeek balance 39.74 -> 39.47 CNY (the key is shared with other projects); judge spend $0.0173.

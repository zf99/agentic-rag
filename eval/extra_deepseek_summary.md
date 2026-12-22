# Evaluation: extra_deepseek (extra_questions.json, deepseek-flash, reasoning_effort=none, data v1, judge gpt-6-luna)

11 questions × 3 runs. Passes 30/33 (91%); 10 questions passed every run; 11 were consistent across runs. Routing 33/33, retrieval 15/15.

| id | tier | scoring | required | passes | routing | retrieval | consistent | mean s | mean tokens |
|---|---|---|---|---|---|---|---|---|---|
| x_001 | 1 | declines |  | 3/3 | 3/3 | n/a | yes | 2.11 | 7,970 |
| x_002 | 1 | declines |  | 3/3 | 3/3 | n/a | yes | 3.1 | 12,022 |
| x_003 | 1 | declines |  | 3/3 | 3/3 | n/a | yes | 2.42 | 12,393 |
| x_004 | 1 | fuzzy_numeric | sql | 3/3 | 3/3 | n/a | yes | 1.27 | 5,442 |
| x_005 | 1 | fuzzy_numeric | sql | 3/3 | 3/3 | n/a | yes | 1.29 | 5,454 |
| x_006 | 2 | exact_match_entity | sql | 3/3 | 3/3 | n/a | yes | 1.53 | 5,661 |
| x_007 | 2 | fuzzy_numeric | pdf | 3/3 | 3/3 | 3/3 | yes | 2.54 | 20,101 |
| x_008 | 2 | llm_judge | pdf | 3/3 | 3/3 | 3/3 | yes | 1.86 | 11,242 |
| x_009 | 3 | llm_judge | sql,pdf | 3/3 | 3/3 | 3/3 | yes | 4.2 | 28,088 |
| x_010 | 2 | llm_judge | pdf | 0/3 | 3/3 | 3/3 | yes | 3.12 | 21,448 |
| x_011 | 2 | fuzzy_numeric | pdf | 3/3 | 3/3 | 3/3 | yes | 1.9 | 12,603 |

By tier: {'1': '15/15', '2': '12/15', '3': '3/3'}. By scoring mode: {'declines': '9/9', 'exact_match_entity': '3/3', 'fuzzy_numeric': '12/12', 'llm_judge': '6/9'}.
Latency mean 2.3 s, max 4.46 s; tokens mean 12,948 per question, total 427,269; wall clock 106.3 s.
Cost CNY 0.1941 in total, 0.00588 per question run. Prompt tokens 415,641: 273,506 cache hits, 142,135 cache misses. Completion tokens 11,628, of which reasoning 0.
Judge sanity: reference answers passed 3/3, corrupted answers failed 3/3.
Runs with terms found in no source: 0.

Failed runs:
- x_010 run 1: {"verdict": "fail", "missing": ["Other Bets combines multiple operating segments that are not individually material."], "contradictions": []}
- x_010 run 2: {"verdict": "fail", "missing": ["That Other Bets combines multiple operating segments that are not individually material."], "contradictions": []}
- x_010 run 3: {"verdict": "fail", "missing": ["The answer does not explicitly describe Other Bets as the segment for Alphabet’s non-Google businesses."], "contradictions": []}
DeepSeek balance 39.74 -> 39.47 CNY (the key is shared with other projects); judge spend $0.0159.

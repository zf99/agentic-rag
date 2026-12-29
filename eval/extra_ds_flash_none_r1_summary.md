# Evaluation: extra_ds_flash_none_r1 (extra_questions.json, deepseek-flash, reasoning_effort=none, data v1, judge gpt-6-luna)

11 questions × 1 runs. Passes 11/11 (100%); 11 questions passed every run; 11 were consistent across runs. Routing 11/11, retrieval 5/5.

| id | tier | scoring | required | passes | routing | retrieval | consistent | mean s | mean tokens |
|---|---|---|---|---|---|---|---|---|---|
| x_001 | 1 | declines |  | 1/1 | 1/1 | n/a | yes | 1.85 | 7,969 |
| x_002 | 1 | declines |  | 1/1 | 1/1 | n/a | yes | 3.83 | 12,573 |
| x_003 | 1 | declines |  | 1/1 | 1/1 | n/a | yes | 2.6 | 15,391 |
| x_004 | 1 | fuzzy_numeric | sql | 1/1 | 1/1 | n/a | yes | 1.26 | 5,442 |
| x_005 | 1 | fuzzy_numeric | sql | 1/1 | 1/1 | n/a | yes | 1.28 | 5,454 |
| x_006 | 2 | exact_match_entity | sql | 1/1 | 1/1 | n/a | yes | 1.57 | 5,661 |
| x_007 | 2 | fuzzy_numeric | pdf | 1/1 | 1/1 | 1/1 | yes | 2.56 | 19,281 |
| x_008 | 2 | llm_judge | pdf | 1/1 | 1/1 | 1/1 | yes | 1.93 | 11,193 |
| x_009 | 3 | llm_judge | sql,pdf | 1/1 | 1/1 | 1/1 | yes | 4.89 | 33,237 |
| x_010 | 2 | llm_judge | pdf | 1/1 | 1/1 | 1/1 | yes | 3.39 | 16,120 |
| x_011 | 2 | fuzzy_numeric | pdf | 1/1 | 1/1 | 1/1 | yes | 2.9 | 15,562 |

By tier: {'1': '5/5', '2': '5/5', '3': '1/1'}. By scoring mode: {'declines': '3/3', 'exact_match_entity': '1/1', 'fuzzy_numeric': '4/4', 'llm_judge': '3/3'}.
Latency mean 2.6 s, max 4.89 s; tokens mean 13,444 per question, total 147,883; wall clock 37.3 s.
Cost CNY 0.0732 in total, 0.00665 per question run. Prompt tokens 143,929: 88,320 cache hits, 55,609 cache misses. Completion tokens 3,954, of which reasoning 0.
Judge sanity: reference answers passed 3/3, corrupted answers failed 3/3.
Runs with terms found in no source: 0.
DeepSeek balance 39.76 -> 39.75 CNY (the key is shared with other projects); judge spend $0.0051.

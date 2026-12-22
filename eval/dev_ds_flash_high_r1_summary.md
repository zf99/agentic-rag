# Evaluation: dev_ds_flash_high_r1 (dev_questions_with_answers.json, deepseek-flash, reasoning_effort=high, data v1, judge gpt-6-luna)

10 questions × 1 runs. Passes 9/10 (90%); 9 questions passed every run; 10 were consistent across runs. Routing 10/10, retrieval 5/5.

| id | tier | scoring | required | passes | routing | retrieval | consistent | mean s | mean tokens |
|---|---|---|---|---|---|---|---|---|---|
| q_001 | 1 | fuzzy_numeric | sql | 1/1 | 1/1 | n/a | yes | 1.4 | 5,518 |
| q_006 | 1 | llm_judge | pdf | 1/1 | 1/1 | 1/1 | yes | 4.18 | 12,413 |
| q_008 | 1 | fuzzy_numeric | sql | 1/1 | 1/1 | n/a | yes | 1.5 | 5,795 |
| q_011 | 2 | exact_match_entity | sql | 1/1 | 1/1 | n/a | yes | 1.93 | 5,967 |
| q_012 | 2 | llm_judge | sql,pdf | 1/1 | 1/1 | 1/1 | yes | 3.08 | 21,215 |
| q_014 | 2 | llm_judge | sql,pdf | 1/1 | 1/1 | 1/1 | yes | 3.31 | 10,812 |
| q_017 | 2 | llm_judge | pdf | 1/1 | 1/1 | 1/1 | yes | 5.07 | 24,727 |
| q_018 | 2 | exact_match_entity | sql | 1/1 | 1/1 | n/a | yes | 1.69 | 6,008 |
| q_022 | 3 | llm_judge | sql | 1/1 | 1/1 | n/a | yes | 8.73 | 11,552 |
| q_025 | 3 | llm_judge | sql,pdf | 0/1 | 1/1 | 1/1 | yes | 9.09 | 42,675 |

By tier: {'1': '3/3', '2': '5/5', '3': '1/2'}. By scoring mode: {'exact_match_entity': '2/2', 'fuzzy_numeric': '2/2', 'llm_judge': '5/6'}.
Latency mean 4.0 s, max 9.09 s; tokens mean 14,668 per question, total 146,682; wall clock 56.8 s.
Cost CNY 0.0826 in total, 0.00826 per question run. Prompt tokens 138,736: 89,728 cache hits, 49,008 cache misses. Completion tokens 7,946, of which reasoning 2,072.
Judge sanity: reference answers passed 6/6, corrupted answers failed 6/6.
Runs with terms found in no source: 0.

Failed runs:
- q_025 run 1: {"verdict": "fail", "missing": ["The answer does not characterize subscriptions as a source of recurring revenue.", "It does not explicitly synthesize Services as a key growth driver, though it reports the filing’s growth drivers and margin data."], "contradictions": []}
DeepSeek balance 39.76 -> 39.74 CNY (the key is shared with other projects); judge spend $0.0067.

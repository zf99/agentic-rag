# Evaluation: dev_ds_flash_none_r1 (dev_questions_with_answers.json, deepseek-flash, reasoning_effort=none, data v1, judge gpt-6-luna)

10 questions × 1 runs. Passes 9/10 (90%); 9 questions passed every run; 10 were consistent across runs. Routing 10/10, retrieval 5/5.

| id | tier | scoring | required | passes | routing | retrieval | consistent | mean s | mean tokens |
|---|---|---|---|---|---|---|---|---|---|
| q_001 | 1 | fuzzy_numeric | sql | 1/1 | 1/1 | n/a | yes | 1.36 | 5,437 |
| q_006 | 1 | llm_judge | pdf | 1/1 | 1/1 | 1/1 | yes | 3.97 | 12,352 |
| q_008 | 1 | fuzzy_numeric | sql | 1/1 | 1/1 | n/a | yes | 1.63 | 5,728 |
| q_011 | 2 | exact_match_entity | sql | 1/1 | 1/1 | n/a | yes | 1.78 | 5,898 |
| q_012 | 2 | llm_judge | sql,pdf | 1/1 | 1/1 | 1/1 | yes | 3.47 | 21,512 |
| q_014 | 2 | llm_judge | sql,pdf | 1/1 | 1/1 | 1/1 | yes | 2.82 | 10,545 |
| q_017 | 2 | llm_judge | pdf | 1/1 | 1/1 | 1/1 | yes | 4.54 | 45,483 |
| q_018 | 2 | exact_match_entity | sql | 1/1 | 1/1 | n/a | yes | 1.81 | 5,885 |
| q_022 | 3 | llm_judge | sql | 1/1 | 1/1 | n/a | yes | 2.75 | 6,978 |
| q_025 | 3 | llm_judge | sql,pdf | 0/1 | 1/1 | 1/1 | yes | 6.19 | 27,739 |

By tier: {'1': '3/3', '2': '5/5', '3': '1/2'}. By scoring mode: {'exact_match_entity': '2/2', 'fuzzy_numeric': '2/2', 'llm_judge': '5/6'}.
Latency mean 3.0 s, max 6.19 s; tokens mean 14,756 per question, total 147,557; wall clock 45.1 s.
Cost CNY 0.0752 in total, 0.00752 per question run. Prompt tokens 141,943: 91,008 cache hits, 50,935 cache misses. Completion tokens 5,614, of which reasoning 0.
Judge sanity: reference answers passed 6/6, corrupted answers failed 6/6.
Runs with terms found in no source: 0.

Failed runs:
- q_025 run 1: {"verdict": "fail", "missing": ["The 10-K’s subscription services provide recurring revenue.", "iCloud is not named explicitly among the Services examples."], "contradictions": []}
DeepSeek balance 39.76 -> 39.74 CNY (the key is shared with other projects); judge spend $0.0062.

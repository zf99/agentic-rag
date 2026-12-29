# Evaluation: dev_deepseek_think_high (dev_questions_with_answers.json, deepseek-flash, reasoning_effort=high, data v1, judge gpt-6-luna)

10 questions × 3 runs. Passes 25/30 (83%); 7 questions passed every run; 8 were consistent across runs. Routing 30/30, retrieval 15/15.

| id | tier | scoring | required | passes | routing | retrieval | consistent | mean s | mean tokens |
|---|---|---|---|---|---|---|---|---|---|
| q_001 | 1 | fuzzy_numeric | sql | 3/3 | 3/3 | n/a | yes | 1.37 | 5,493 |
| q_006 | 1 | llm_judge | pdf | 3/3 | 3/3 | 3/3 | yes | 4.29 | 18,482 |
| q_008 | 1 | fuzzy_numeric | sql | 3/3 | 3/3 | n/a | yes | 1.63 | 5,815 |
| q_011 | 2 | exact_match_entity | sql | 3/3 | 3/3 | n/a | yes | 1.82 | 6,041 |
| q_012 | 2 | llm_judge | sql,pdf | 3/3 | 3/3 | 3/3 | yes | 3.36 | 21,937 |
| q_014 | 2 | llm_judge | sql,pdf | 2/3 | 3/3 | 3/3 | no | 3.65 | 10,845 |
| q_017 | 2 | llm_judge | pdf | 3/3 | 3/3 | 3/3 | yes | 6.08 | 40,809 |
| q_018 | 2 | exact_match_entity | sql | 3/3 | 3/3 | n/a | yes | 1.62 | 5,938 |
| q_022 | 3 | llm_judge | sql | 2/3 | 3/3 | n/a | no | 6.68 | 11,430 |
| q_025 | 3 | llm_judge | sql,pdf | 0/3 | 3/3 | 3/3 | yes | 7.68 | 27,944 |

By tier: {'1': '9/9', '2': '14/15', '3': '2/6'}. By scoring mode: {'exact_match_entity': '6/6', 'fuzzy_numeric': '6/6', 'llm_judge': '13/18'}.
Latency mean 3.8 s, max 9.45 s; tokens mean 15,473 per question, total 464,203; wall clock 153.5 s.
Cost CNY 0.2486 in total, 0.00829 per question run. Prompt tokens 441,860: 288,384 cache hits, 153,476 cache misses. Completion tokens 22,343, of which reasoning 5,356.
Judge sanity: reference answers passed 6/6, corrupted answers failed 6/6.
Runs with terms found in no source: 0.

Failed runs:
- q_014 run 3: {"verdict": "fail", "missing": ["Intelligent Cloud’s definition does not specifically name SQL Server and Windows Server."], "contradictions": []}
- q_022 run 1: {"verdict": "fail", "missing": ["Microsoft increased revenue by $36.6B; Apple increased revenue by $25.1B."], "contradictions": []}
- q_025 run 1: {"verdict": "fail", "missing": ["The 10-K’s strategic significance of Services as a key growth driver.", "That Services provides recurring revenue from subscriptions."], "contradictions": []}
- q_025 run 2: {"verdict": "fail", "missing": ["The 10-K’s subscription-based Services revenue provides recurring revenue."], "contradictions": []}
- q_025 run 3: {"verdict": "fail", "missing": ["The 10-K’s emphasis on Services’ recurring revenue from subscriptions.", "A clear characterization of Services as a key growth driver."], "contradictions": []}
DeepSeek balance 39.74 -> 39.43 CNY (the key is shared with other projects); judge spend $0.0191.

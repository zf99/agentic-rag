# Evaluation: dev_phase4 (dev_questions_with_answers.json, deepseek-flash, reasoning_effort=high, data v1, judge gpt-6-luna)

10 questions × 3 runs. Passes 25/30 (83%); 8 questions passed every run; 9 were consistent across runs. Routing 30/30, retrieval 15/15.

| id | tier | scoring | required | passes | routing | retrieval | consistent | mean s | mean tokens |
|---|---|---|---|---|---|---|---|---|---|
| q_001 | 1 | fuzzy_numeric | sql | 3/3 | 3/3 | n/a | yes | 1.49 | 5,492 |
| q_006 | 1 | llm_judge | pdf | 3/3 | 3/3 | 3/3 | yes | 4.98 | 14,856 |
| q_008 | 1 | fuzzy_numeric | sql | 3/3 | 3/3 | n/a | yes | 1.81 | 5,790 |
| q_011 | 2 | exact_match_entity | sql | 3/3 | 3/3 | n/a | yes | 2.01 | 5,981 |
| q_012 | 2 | llm_judge | sql,pdf | 3/3 | 3/3 | 3/3 | yes | 3.4 | 18,853 |
| q_014 | 2 | llm_judge | sql,pdf | 1/3 | 3/3 | 3/3 | no | 3.72 | 11,404 |
| q_017 | 2 | llm_judge | pdf | 3/3 | 3/3 | 3/3 | yes | 5.36 | 34,322 |
| q_018 | 2 | exact_match_entity | sql | 3/3 | 3/3 | n/a | yes | 1.94 | 5,979 |
| q_022 | 3 | llm_judge | sql | 3/3 | 3/3 | n/a | yes | 6.44 | 11,428 |
| q_025 | 3 | llm_judge | sql,pdf | 0/3 | 3/3 | 3/3 | yes | 8.96 | 38,545 |

By tier: {'1': '9/9', '2': '13/15', '3': '3/6'}. By scoring mode: {'exact_match_entity': '6/6', 'fuzzy_numeric': '6/6', 'llm_judge': '13/18'}.
Latency mean 4.0 s, max 10.73 s; tokens mean 15,265 per question, total 457,952; wall clock 164.8 s.
Cost CNY 0.2553 in total, 0.00851 per question run. Prompt tokens 435,048: 276,864 cache hits, 158,184 cache misses. Completion tokens 22,904, of which reasoning 5,233.
Judge sanity: reference answers passed 6/6, corrupted answers failed 6/6.
Runs with terms found in no source: 0.

Failed runs:
- q_014 run 1: {"verdict": "fail", "missing": ["Intelligent Cloud’s definition does not explicitly name SQL Server, Windows Server, or GitHub."], "contradictions": []}
- q_014 run 3: {"verdict": "fail", "missing": ["The Intelligent Cloud definition does not name SQL Server, Windows Server, or GitHub."], "contradictions": []}
- q_025 run 1: {"verdict": "fail", "missing": ["The 10-K’s emphasis on recurring revenue from Services subscriptions."], "contradictions": []}
- q_025 run 2: {"verdict": "fail", "missing": ["The 10-K’s strategic importance of Services as a key growth driver, including recurring subscription revenue and Apple Music specifically."], "contradictions": ["The answer says the 10-K does not explicitly label Services as strategically important, whereas the reference says it highlights Services as a key growth driver."]}
- q_025 run 3: {"verdict": "fail", "missing": ["The 10-K’s Services discussion is characterized as reflecting recurring revenue from subscriptions."], "contradictions": ["The answer says the filing does not explicitly label Services as strategically important, whereas the reference says the 10-K highlights Services as a key growth driver."]}
DeepSeek balance 16.15 -> 14.26 CNY (the endpoint lags by minutes and the key is shared, so this is not the cost of this run); judge spend $0.0043.

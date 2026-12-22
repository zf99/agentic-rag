# Evaluation: dev_deepseek_v4pro (dev_questions_with_answers.json, deepseek-v4-pro, reasoning_effort=none, data v1, judge gpt-6-luna)

10 questions × 3 runs. Passes 21/30 (70%); 6 questions passed every run; 8 were consistent across runs. Routing 30/30, retrieval 15/15.

| id | tier | scoring | required | passes | routing | retrieval | consistent | mean s | mean tokens |
|---|---|---|---|---|---|---|---|---|---|
| q_001 | 1 | fuzzy_numeric | sql | 3/3 | 3/3 | n/a | yes | 2.95 | 5,429 |
| q_006 | 1 | llm_judge | pdf | 1/3 | 3/3 | 3/3 | no | 8.71 | 13,851 |
| q_008 | 1 | fuzzy_numeric | sql | 3/3 | 3/3 | n/a | yes | 3.81 | 5,681 |
| q_011 | 2 | exact_match_entity | sql | 3/3 | 3/3 | n/a | yes | 4.3 | 5,975 |
| q_012 | 2 | llm_judge | sql,pdf | 3/3 | 3/3 | 3/3 | yes | 5.58 | 11,947 |
| q_014 | 2 | llm_judge | sql,pdf | 0/3 | 3/3 | 3/3 | yes | 7.65 | 16,523 |
| q_017 | 2 | llm_judge | pdf | 2/3 | 3/3 | 3/3 | no | 7.31 | 16,370 |
| q_018 | 2 | exact_match_entity | sql | 3/3 | 3/3 | n/a | yes | 4.43 | 5,954 |
| q_022 | 3 | llm_judge | sql | 3/3 | 3/3 | n/a | yes | 7.84 | 9,703 |
| q_025 | 3 | llm_judge | sql,pdf | 0/3 | 3/3 | 3/3 | yes | 11.69 | 28,109 |

By tier: {'1': '7/9', '2': '11/15', '3': '3/6'}. By scoring mode: {'exact_match_entity': '6/6', 'fuzzy_numeric': '6/6', 'llm_judge': '9/18'}.
Latency mean 6.4 s, max 12.86 s; tokens mean 11,954 per question, total 358,625; wall clock 234.9 s.
Cost CNY 0.6299 in total, 0.02100 per question run. Prompt tokens 344,588: 255,232 cache hits, 89,356 cache misses. Completion tokens 14,037, of which reasoning 0.
Judge sanity: reference answers passed 6/6, corrupted answers failed 6/6.
Runs with terms found in no source: 0.

Failed runs:
- q_006 run 1: {"verdict": "fail", "missing": ["The answer does not explicitly identify geopolitical tensions as a source of supply-chain disruption; tariffs and trade restrictions do not fully capture that risk.", "The answer does not explicitly state that component supply constraints can affect product availability."], "contradictions": []}
- q_006 run 2: {"verdict": "fail", "missing": ["Explicitly identifies geopolitical tensions as a source of supply chain disruption.", "States that component supply constraints can affect product availability."], "contradictions": []}
- q_014 run 1: {"verdict": "fail", "missing": ["Intelligent Cloud includes GitHub."], "contradictions": []}
- q_014 run 2: {"verdict": "fail", "missing": ["Intelligent Cloud includes GitHub."], "contradictions": []}
- q_014 run 3: {"verdict": "fail", "missing": ["Intelligent Cloud includes GitHub."], "contradictions": []}
- q_017 run 1: {"verdict": "fail", "missing": ["The increase was approximately 11.7%."], "contradictions": []}
- q_025 run 1: {"verdict": "fail", "missing": ["The 10-K highlights recurring revenue from subscriptions, including Apple Music and iCloud, as part of Services’ strategic importance."], "contradictions": ["The answer says the 10-K does not characterize Services as strategically important, whereas the reference says it highlights Services as a key growth driver."]}
- q_025 run 2: {"verdict": "fail", "missing": ["The 10-K’s emphasis on recurring revenue from subscriptions.", "Apple Music as an example of Services.", "The reference characterizes Services as a key growth driver."], "contradictions": ["The answer says the 10-K does not characterize Services as strategically important, whereas the reference says it highlights Services as a key growth driver with higher margins and recurring revenue."]}
- q_025 run 3: {"verdict": "fail", "missing": ["The 10-K’s characterization of Services as a key growth driver.", "That Services generates recurring revenue from subscriptions."], "contradictions": ["The answer says the 10-K does not characterize Services’ strategic role, whereas the reference says it highlights Services as a key growth driver with higher margins and recurring subscription revenue."]}
DeepSeek balance 39.14 -> 38.12 CNY (the key is shared with other projects); judge spend $0.0073.

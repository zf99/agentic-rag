# Evaluation: dev_deepseek (dev_questions_with_answers.json, deepseek-flash, reasoning_effort=none, data v1, judge gpt-6-luna)

10 questions × 3 runs. Passes 23/30 (77%); 7 questions passed every run; 9 were consistent across runs. Routing 30/30, retrieval 15/15.

| id | tier | scoring | required | passes | routing | retrieval | consistent | mean s | mean tokens |
|---|---|---|---|---|---|---|---|---|---|
| q_001 | 1 | fuzzy_numeric | sql | 3/3 | 3/3 | n/a | yes | 1.29 | 5,442 |
| q_006 | 1 | llm_judge | pdf | 3/3 | 3/3 | 3/3 | yes | 3.81 | 12,448 |
| q_008 | 1 | fuzzy_numeric | sql | 3/3 | 3/3 | n/a | yes | 1.51 | 5,730 |
| q_011 | 2 | exact_match_entity | sql | 3/3 | 3/3 | n/a | yes | 1.77 | 5,888 |
| q_012 | 2 | llm_judge | sql,pdf | 3/3 | 3/3 | 3/3 | yes | 2.86 | 21,491 |
| q_014 | 2 | llm_judge | sql,pdf | 0/3 | 3/3 | 3/3 | yes | 2.81 | 10,546 |
| q_017 | 2 | llm_judge | pdf | 3/3 | 3/3 | 3/3 | yes | 4.14 | 33,306 |
| q_018 | 2 | exact_match_entity | sql | 3/3 | 3/3 | n/a | yes | 1.69 | 5,887 |
| q_022 | 3 | llm_judge | sql | 2/3 | 3/3 | n/a | no | 2.92 | 8,422 |
| q_025 | 3 | llm_judge | sql,pdf | 0/3 | 3/3 | 3/3 | yes | 6.39 | 35,787 |

By tier: {'1': '9/9', '2': '12/15', '3': '2/6'}. By scoring mode: {'exact_match_entity': '6/6', 'fuzzy_numeric': '6/6', 'llm_judge': '11/18'}.
Latency mean 2.9 s, max 7.06 s; tokens mean 14,495 per question, total 434,839; wall clock 134.9 s.
Cost CNY 0.1909 in total, 0.00636 per question run. Prompt tokens 418,283: 299,612 cache hits, 118,671 cache misses. Completion tokens 16,556, of which reasoning 0.
Judge sanity: reference answers passed 6/6, corrupted answers failed 6/6.
Runs with terms found in no source: 1: q_011 run 3 ['fy2024', 'fy2025']

Failed runs:
- q_014 run 1: {"verdict": "fail", "missing": ["Intelligent Cloud includes GitHub."], "contradictions": []}
- q_014 run 2: {"verdict": "fail", "missing": ["Intelligent Cloud’s definition does not explicitly name SQL Server, Windows Server, or GitHub."], "contradictions": []}
- q_014 run 3: {"verdict": "fail", "missing": ["Intelligent Cloud explicitly includes SQL Server, Windows Server, and GitHub."], "contradictions": []}
- q_022 run 2: {"verdict": "fail", "missing": [], "contradictions": ["The answer labels hedging gains (losses) as a fourth segment and says four segments reconcile to consolidated revenue. The reference identifies three operating segments; hedging is a reconciliation item."]}
- q_025 run 1: {"verdict": "fail", "missing": ["The 10-K’s recurring-revenue contribution from subscriptions."], "contradictions": ["The answer says the 10-K contains no explicit statement of Services’ strategic importance, whereas the reference characterizes it as highlighting Services as a key growth driver."]}
- q_025 run 2: {"verdict": "fail", "missing": ["The 10-K’s strategic significance of recurring revenue from subscriptions."], "contradictions": []}
- q_025 run 3: {"verdict": "fail", "missing": ["The 10-K’s recurring revenue from subscriptions, including iCloud, as part of Services’ strategic importance."], "contradictions": ["The answer says the filing does not contain an explicit statement of Services’ strategic importance, whereas the reference says it highlights Services as a key growth driver."]}
DeepSeek balance 39.74 -> 39.43 CNY (the key is shared with other projects); judge spend $0.0185.

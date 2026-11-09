# Evaluation: dev (dev_questions_with_answers.json)

10 questions × 3 runs. Passes 29/30 (97%); 9 questions passed every run; 9 were consistent across runs. Routing 30/30, retrieval 15/15. Judge agreement 94%.

| id | tier | scoring | required | passes | routing | retrieval | consistent | mean s | mean tokens |
|---|---|---|---|---|---|---|---|---|---|
| q_001 | 1 | fuzzy_numeric | sql | 3/3 | 3/3 | n/a | yes | 1.87 | 5,785 |
| q_006 | 1 | llm_judge | pdf | 3/3 | 3/3 | 3/3 | yes | 8.89 | 19,805 |
| q_008 | 1 | fuzzy_numeric | sql | 3/3 | 3/3 | n/a | yes | 2.4 | 6,021 |
| q_011 | 2 | exact_match_entity | sql | 3/3 | 3/3 | n/a | yes | 2.45 | 6,216 |
| q_012 | 2 | llm_judge | sql,pdf | 3/3 | 3/3 | 3/3 | yes | 3.89 | 12,855 |
| q_014 | 2 | llm_judge | sql,pdf | 3/3 | 3/3 | 3/3 | yes | 6.86 | 17,280 |
| q_017 | 2 | llm_judge | pdf | 3/3 | 3/3 | 3/3 | yes | 9.35 | 33,640 |
| q_018 | 2 | exact_match_entity | sql | 3/3 | 3/3 | n/a | yes | 2.22 | 6,150 |
| q_022 | 3 | llm_judge | sql | 3/3 | 3/3 | n/a | yes | 7.87 | 15,401 |
| q_025 | 3 | llm_judge | sql,pdf | 2/3 | 3/3 | 3/3 | no | 14.06 | 36,137 |

By tier: {'1': '9/9', '2': '15/15', '3': '5/6'}. By scoring mode: {'exact_match_entity': '6/6', 'fuzzy_numeric': '6/6', 'llm_judge': '17/18'}.
Latency mean 6.0 s, max 15.88 s; tokens mean 15,929 per question, total 477,873; wall clock 446.9 s.
Judge sanity: reference answers passed 6/6, corrupted answers failed 6/6.
Runs with terms found in no source: 0.

Failed runs:
- q_025 run 1: {"verdict": "fail", "missing": ["recurring revenue from subscriptions", "iCloud"], "contradictions": []}

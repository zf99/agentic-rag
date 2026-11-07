# Dev-set evaluation

10 questions × 3 runs. Passes 29/30 (97%); 9 questions passed every run; 9 were consistent across runs. Routing 30/30, retrieval 15/15. Judge agreement 94%.

| id | tier | scoring | required | passes | routing | retrieval | consistent | mean s | mean tokens |
|---|---|---|---|---|---|---|---|---|---|
| q_001 | 1 | fuzzy_numeric | sql | 3/3 | 3/3 | n/a | yes | 2.63 | 5,289 |
| q_006 | 1 | llm_judge | pdf | 3/3 | 3/3 | 3/3 | yes | 9.88 | 19,224 |
| q_008 | 1 | fuzzy_numeric | sql | 3/3 | 3/3 | n/a | yes | 2.44 | 5,587 |
| q_011 | 2 | exact_match_entity | sql | 3/3 | 3/3 | n/a | yes | 2.93 | 5,770 |
| q_012 | 2 | llm_judge | sql,pdf | 3/3 | 3/3 | 3/3 | yes | 5.02 | 12,673 |
| q_014 | 2 | llm_judge | sql,pdf | 3/3 | 3/3 | 3/3 | yes | 7.11 | 14,095 |
| q_017 | 2 | llm_judge | pdf | 3/3 | 3/3 | 3/3 | yes | 12.07 | 55,938 |
| q_018 | 2 | exact_match_entity | sql | 3/3 | 3/3 | n/a | yes | 3.99 | 5,733 |
| q_022 | 3 | llm_judge | sql | 3/3 | 3/3 | n/a | yes | 6.77 | 10,627 |
| q_025 | 3 | llm_judge | sql,pdf | 2/3 | 3/3 | 3/3 | no | 12.66 | 33,704 |

By tier: {'1': '9/9', '2': '15/15', '3': '5/6'}. By scoring mode: {'exact_match_entity': '6/6', 'fuzzy_numeric': '6/6', 'llm_judge': '17/18'}.
Latency mean 6.5 s, max 14.85 s; tokens mean 16,864 per question, total 505,922; wall clock 363.5 s.
Judge sanity: reference answers passed 6/6, corrupted answers failed 6/6.

Failed runs:
- q_025 run 2: {"verdict": "fail", "missing": ["recurring revenue from subscriptions", "iCloud"], "contradictions": []}

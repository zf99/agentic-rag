# Evaluation: dev (dev_questions_with_answers.json)

10 questions × 3 runs. Passes 28/30 (93%); 8 questions passed every run; 8 were consistent across runs. Routing 30/30, retrieval 15/15. Judge agreement 89%.

| id | tier | scoring | required | passes | routing | retrieval | consistent | mean s | mean tokens |
|---|---|---|---|---|---|---|---|---|---|
| q_001 | 1 | fuzzy_numeric | sql | 3/3 | 3/3 | n/a | yes | 1.42 | 5,416 |
| q_006 | 1 | llm_judge | pdf | 3/3 | 3/3 | 3/3 | yes | 7.55 | 19,416 |
| q_008 | 1 | fuzzy_numeric | sql | 3/3 | 3/3 | n/a | yes | 2.11 | 5,776 |
| q_011 | 2 | exact_match_entity | sql | 3/3 | 3/3 | n/a | yes | 2.29 | 6,003 |
| q_012 | 2 | llm_judge | sql,pdf | 3/3 | 3/3 | 3/3 | yes | 5.35 | 16,474 |
| q_014 | 2 | llm_judge | sql,pdf | 2/3 | 3/3 | 3/3 | no | 5.1 | 11,169 |
| q_017 | 2 | llm_judge | pdf | 3/3 | 3/3 | 3/3 | yes | 8.59 | 32,556 |
| q_018 | 2 | exact_match_entity | sql | 3/3 | 3/3 | n/a | yes | 2.35 | 5,951 |
| q_022 | 3 | llm_judge | sql | 3/3 | 3/3 | n/a | yes | 6.15 | 10,805 |
| q_025 | 3 | llm_judge | sql,pdf | 2/3 | 3/3 | 3/3 | no | 13.25 | 40,024 |

By tier: {'1': '9/9', '2': '14/15', '3': '5/6'}. By scoring mode: {'exact_match_entity': '6/6', 'fuzzy_numeric': '6/6', 'llm_judge': '16/18'}.
Latency mean 5.4 s, max 15.52 s; tokens mean 15,359 per question, total 460,770; wall clock 286.9 s.
Judge sanity: reference answers passed 6/6, corrupted answers failed 6/6.

Failed runs:
- q_014 run 3: {"verdict": "fail", "missing": ["GitHub in the Intelligent Cloud segment definition"], "contradictions": []}
- q_025 run 1: {"verdict": "fail", "missing": ["iCloud", "recurring revenue from subscriptions"], "contradictions": []}

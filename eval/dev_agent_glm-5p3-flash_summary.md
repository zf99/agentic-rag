# Evaluation: dev_agent_glm-5p3-flash (dev_questions_with_answers.json)

10 questions × 3 runs. Passes 30/30 (100%); 10 questions passed every run; 10 were consistent across runs. Routing 30/30, retrieval 15/15.

| id | tier | scoring | required | passes | routing | retrieval | consistent | mean s | mean tokens |
|---|---|---|---|---|---|---|---|---|---|
| q_001 | 1 | fuzzy_numeric | sql | 3/3 | 3/3 | n/a | yes | 2.23 | 5,140 |
| q_006 | 1 | llm_judge | pdf | 3/3 | 3/3 | 3/3 | yes | 16.39 | 12,655 |
| q_008 | 1 | fuzzy_numeric | sql | 3/3 | 3/3 | n/a | yes | 2.88 | 5,479 |
| q_011 | 2 | exact_match_entity | sql | 3/3 | 3/3 | n/a | yes | 4.87 | 5,885 |
| q_012 | 2 | llm_judge | sql,pdf | 3/3 | 3/3 | 3/3 | yes | 7.64 | 17,107 |
| q_014 | 2 | llm_judge | sql,pdf | 3/3 | 3/3 | 3/3 | yes | 8.2 | 15,384 |
| q_017 | 2 | llm_judge | pdf | 3/3 | 3/3 | 3/3 | yes | 14.14 | 39,089 |
| q_018 | 2 | exact_match_entity | sql | 3/3 | 3/3 | n/a | yes | 3.68 | 5,730 |
| q_022 | 3 | llm_judge | sql | 3/3 | 3/3 | n/a | yes | 9.92 | 12,185 |
| q_025 | 3 | llm_judge | sql,pdf | 3/3 | 3/3 | 3/3 | yes | 19.98 | 46,883 |

By tier: {'1': '9/9', '2': '15/15', '3': '6/6'}. By scoring mode: {'exact_match_entity': '6/6', 'fuzzy_numeric': '6/6', 'llm_judge': '18/18'}.
Latency mean 9.0 s, max 25.06 s; tokens mean 16,554 per question, total 496,617; wall clock 354.9 s.
Runs with terms found in no source: 0.

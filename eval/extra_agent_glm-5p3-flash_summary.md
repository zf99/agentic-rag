# Evaluation: extra_agent_glm-5p3-flash (extra_questions.json)

11 questions × 3 runs. Passes 33/33 (100%); 11 questions passed every run; 11 were consistent across runs. Routing 33/33, retrieval 15/15.

| id | tier | scoring | required | passes | routing | retrieval | consistent | mean s | mean tokens |
|---|---|---|---|---|---|---|---|---|---|
| x_001 | 1 | declines |  | 3/3 | 3/3 | n/a | yes | 3.4 | 6,131 |
| x_002 | 1 | declines |  | 3/3 | 3/3 | n/a | yes | 12.77 | 12,093 |
| x_003 | 1 | declines |  | 3/3 | 3/3 | n/a | yes | 4.16 | 5,516 |
| x_004 | 1 | fuzzy_numeric | sql | 3/3 | 3/3 | n/a | yes | 2.18 | 5,157 |
| x_005 | 1 | fuzzy_numeric | sql | 3/3 | 3/3 | n/a | yes | 2.63 | 5,197 |
| x_006 | 2 | exact_match_entity | sql | 3/3 | 3/3 | n/a | yes | 2.61 | 5,431 |
| x_007 | 2 | fuzzy_numeric | pdf | 3/3 | 3/3 | 3/3 | yes | 6.11 | 23,220 |
| x_008 | 2 | llm_judge | pdf | 3/3 | 3/3 | 3/3 | yes | 4.24 | 11,159 |
| x_009 | 3 | llm_judge | sql,pdf | 3/3 | 3/3 | 3/3 | yes | 10.62 | 18,707 |
| x_010 | 2 | llm_judge | pdf | 3/3 | 3/3 | 3/3 | yes | 11.44 | 25,526 |
| x_011 | 2 | fuzzy_numeric | pdf | 3/3 | 3/3 | 3/3 | yes | 4.94 | 13,068 |

By tier: {'1': '15/15', '2': '15/15', '3': '3/3'}. By scoring mode: {'declines': '9/9', 'exact_match_entity': '3/3', 'fuzzy_numeric': '12/12', 'llm_judge': '9/9'}.
Latency mean 5.9 s, max 15.18 s; tokens mean 11,928 per question, total 393,615; wall clock 219.4 s.
Runs with terms found in no source: 1: x_002 run 3 ["i'd"]

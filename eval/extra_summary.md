# Evaluation: extra (extra_questions.json)

11 questions × 3 runs. Passes 30/33 (91%); 10 questions passed every run; 11 were consistent across runs. Routing 33/33, retrieval 15/15. Judge agreement 67%.

| id | tier | scoring | required | passes | routing | retrieval | consistent | mean s | mean tokens |
|---|---|---|---|---|---|---|---|---|---|
| x_001 | 1 | declines |  | 3/3 | 3/3 | n/a | yes | 1.67 | 5,424 |
| x_002 | 1 | declines |  | 3/3 | 3/3 | n/a | yes | 5.37 | 10,196 |
| x_003 | 1 | declines |  | 3/3 | 3/3 | n/a | yes | 4.0 | 14,537 |
| x_004 | 1 | fuzzy_numeric | sql | 3/3 | 3/3 | n/a | yes | 1.33 | 5,556 |
| x_005 | 1 | fuzzy_numeric | sql | 3/3 | 3/3 | n/a | yes | 1.49 | 5,495 |
| x_006 | 2 | exact_match_entity | sql | 3/3 | 3/3 | n/a | yes | 1.51 | 5,798 |
| x_007 | 2 | fuzzy_numeric | pdf | 3/3 | 3/3 | 3/3 | yes | 4.14 | 21,714 |
| x_008 | 2 | llm_judge | pdf | 3/3 | 3/3 | 3/3 | yes | 3.3 | 16,098 |
| x_009 | 3 | llm_judge | sql,pdf | 3/3 | 3/3 | 3/3 | yes | 6.86 | 19,825 |
| x_010 | 2 | llm_judge | pdf | 0/3 | 3/3 | 3/3 | yes | 4.5 | 10,864 |
| x_011 | 2 | fuzzy_numeric | pdf | 3/3 | 3/3 | 3/3 | yes | 3.53 | 26,419 |

By tier: {'1': '15/15', '2': '12/15', '3': '3/3'}. By scoring mode: {'declines': '9/9', 'exact_match_entity': '3/3', 'fuzzy_numeric': '12/12', 'llm_judge': '6/9'}.
Latency mean 3.4 s, max 7.5 s; tokens mean 12,902 per question, total 425,778; wall clock 192.2 s.
Judge sanity: reference answers passed 3/3, corrupted answers failed 3/3.

Failed runs:
- x_010 run 1: {"verdict": "fail", "missing": ["Other Bets is a combination of multiple operating segments that are not individually material"], "contradictions": []}
- x_010 run 2: {"verdict": "fail", "missing": ["Other Bets is a combination of multiple operating segments that are not individually material"], "contradictions": []}
- x_010 run 3: {"verdict": "fail", "missing": ["Other Bets is a combination of multiple operating segments that are not individually material."], "contradictions": []}

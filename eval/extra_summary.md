# Evaluation: extra (extra_questions.json)

11 questions × 3 runs. Passes 30/33 (91%); 10 questions passed every run; 11 were consistent across runs. Routing 33/33, retrieval 15/15. Judge agreement 78%.

| id | tier | scoring | required | passes | routing | retrieval | consistent | mean s | mean tokens |
|---|---|---|---|---|---|---|---|---|---|
| x_001 | 1 | declines |  | 3/3 | 3/3 | n/a | yes | 2.21 | 5,653 |
| x_002 | 1 | declines |  | 3/3 | 3/3 | n/a | yes | 7.02 | 10,801 |
| x_003 | 1 | declines |  | 3/3 | 3/3 | n/a | yes | 4.12 | 15,493 |
| x_004 | 1 | fuzzy_numeric | sql | 3/3 | 3/3 | n/a | yes | 2.58 | 5,786 |
| x_005 | 1 | fuzzy_numeric | sql | 3/3 | 3/3 | n/a | yes | 1.93 | 5,749 |
| x_006 | 2 | exact_match_entity | sql | 3/3 | 3/3 | n/a | yes | 2.34 | 6,006 |
| x_007 | 2 | fuzzy_numeric | pdf | 3/3 | 3/3 | 3/3 | yes | 5.25 | 22,661 |
| x_008 | 2 | llm_judge | pdf | 3/3 | 3/3 | 3/3 | yes | 4.36 | 16,371 |
| x_009 | 3 | llm_judge | sql,pdf | 3/3 | 3/3 | 3/3 | yes | 8.22 | 25,910 |
| x_010 | 2 | llm_judge | pdf | 0/3 | 3/3 | 3/3 | yes | 8.8 | 22,108 |
| x_011 | 2 | fuzzy_numeric | pdf | 3/3 | 3/3 | 3/3 | yes | 3.73 | 18,873 |

By tier: {'1': '15/15', '2': '12/15', '3': '3/3'}. By scoring mode: {'declines': '9/9', 'exact_match_entity': '3/3', 'fuzzy_numeric': '12/12', 'llm_judge': '6/9'}.
Latency mean 4.6 s, max 11.77 s; tokens mean 14,128 per question, total 466,231; wall clock 305.0 s.
Judge sanity: reference answers passed 3/3, corrupted answers failed 3/3.
Runs with terms found in no source: 0.

Failed runs:
- x_010 run 1: {"verdict": "fail", "missing": ["combination of multiple operating segments that are not individually material"], "contradictions": []}
- x_010 run 2: {"verdict": "fail", "missing": ["Other Bets is a combination of multiple operating segments that are not individually material"], "contradictions": []}
- x_010 run 3: {"verdict": "fail", "missing": ["Other Bets is a combination of multiple operating segments that are not individually material"], "contradictions": []}

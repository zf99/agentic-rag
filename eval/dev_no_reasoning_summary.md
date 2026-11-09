# Evaluation: dev_no_reasoning (dev_questions_with_answers.json, reasoning_effort=none)

Run on the prompt of commit 0416bb8, before the grounding rule and the [p. N] page markers. Its reasoning-on counterpart is that commit's dev run (28/30, mean 15,359 tokens, 5.4 s), not the final `dev_summary.md`.

10 questions × 3 runs. Passes 27/30 (90%); 9 questions passed every run; 10 were consistent across runs. Routing 30/30, retrieval 15/15.

| id | tier | scoring | required | passes | routing | retrieval | consistent | mean s | mean tokens |
|---|---|---|---|---|---|---|---|---|---|
| q_001 | 1 | fuzzy_numeric | sql | 3/3 | 3/3 | n/a | yes | 1.63 | 5,301 |
| q_006 | 1 | llm_judge | pdf | 3/3 | 3/3 | 3/3 | yes | 4.03 | 12,105 |
| q_008 | 1 | fuzzy_numeric | sql | 3/3 | 3/3 | n/a | yes | 2.5 | 5,602 |
| q_011 | 2 | exact_match_entity | sql | 3/3 | 3/3 | n/a | yes | 2.51 | 5,844 |
| q_012 | 2 | llm_judge | sql,pdf | 3/3 | 3/3 | 3/3 | yes | 3.93 | 15,306 |
| q_014 | 2 | llm_judge | sql,pdf | 3/3 | 3/3 | 3/3 | yes | 3.62 | 13,641 |
| q_017 | 2 | llm_judge | pdf | 3/3 | 3/3 | 3/3 | yes | 4.48 | 30,415 |
| q_018 | 2 | exact_match_entity | sql | 3/3 | 3/3 | n/a | yes | 2.34 | 5,797 |
| q_022 | 3 | llm_judge | sql | 3/3 | 3/3 | n/a | yes | 4.26 | 11,064 |
| q_025 | 3 | llm_judge | sql,pdf | 0/3 | 3/3 | 3/3 | yes | 9.6 | 72,335 |

By tier: {'1': '9/9', '2': '15/15', '3': '3/6'}. By scoring mode: {'exact_match_entity': '6/6', 'fuzzy_numeric': '6/6', 'llm_judge': '15/18'}.
Latency mean 3.9 s, max 16.26 s; tokens mean 17,741 per question, total 532,231; wall clock 206.7 s.

Failed runs:
- q_025 run 1: {"verdict": "fail", "missing": ["recurring revenue from subscriptions"], "contradictions": []}
- q_025 run 2: {"verdict": "fail", "missing": ["recurring revenue from subscriptions", "explicit characterization of Services as a key growth driver"], "contradictions": []}
- q_025 run 3: {"verdict": "fail", "missing": ["recurring revenue from subscriptions"], "contradictions": []}

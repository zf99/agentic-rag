# Evaluation: q014x10_ds_flash_high (dev_questions_with_answers.json, deepseek-flash, reasoning_effort=high, data v1, judge gpt-6-luna)

1 questions × 10 runs. Passes 6/10 (60%); 0 questions passed every run; 0 were consistent across runs. Routing 10/10, retrieval 10/10.

| id | tier | scoring | required | passes | routing | retrieval | consistent | mean s | mean tokens |
|---|---|---|---|---|---|---|---|---|---|
| q_014 | 2 | llm_judge | sql,pdf | 6/10 | 10/10 | 10/10 | no | 3.66 | 11,396 |

By tier: {'2': '6/10'}. By scoring mode: {'llm_judge': '6/10'}.
Latency mean 3.7 s, max 5.24 s; tokens mean 11,396 per question, total 113,963; wall clock 55.3 s.
Cost CNY 0.0848 in total, 0.00848 per question run. Prompt tokens 106,485: 52,608 cache hits, 53,877 cache misses. Completion tokens 7,478, of which reasoning 1,212.
Runs with terms found in no source: 0.

Failed runs:
- q_014 run 1: {"verdict": "fail", "missing": ["The Intelligent Cloud definition does not explicitly identify SQL Server and Windows Server."], "contradictions": []}
- q_014 run 2: {"verdict": "fail", "missing": ["Intelligent Cloud includes GitHub."], "contradictions": []}
- q_014 run 3: {"verdict": "fail", "missing": ["The Intelligent Cloud definition does not explicitly mention SQL Server, Windows Server, or GitHub."], "contradictions": []}
- q_014 run 4: {"verdict": "fail", "missing": ["Intelligent Cloud’s listed components include SQL Server, Windows Server, and GitHub."], "contradictions": []}
DeepSeek balance 39.14 -> 38.66 CNY (the key is shared with other projects); judge spend $0.0048.

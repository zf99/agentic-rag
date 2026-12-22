# Evaluation: q014x10_ds_flash_none (dev_questions_with_answers.json, deepseek-flash, reasoning_effort=none, data v1, judge gpt-6-luna)

1 questions × 10 runs. Passes 4/10 (40%); 0 questions passed every run; 0 were consistent across runs. Routing 10/10, retrieval 10/10.

| id | tier | scoring | required | passes | routing | retrieval | consistent | mean s | mean tokens |
|---|---|---|---|---|---|---|---|---|---|
| q_014 | 2 | llm_judge | sql,pdf | 4/10 | 10/10 | 10/10 | no | 2.8 | 10,597 |

By tier: {'2': '4/10'}. By scoring mode: {'llm_judge': '4/10'}.
Latency mean 2.8 s, max 3.33 s; tokens mean 10,597 per question, total 105,969; wall clock 52.4 s.
Cost CNY 0.0494 in total, 0.00494 per question run. Prompt tokens 100,406: 74,752 cache hits, 25,654 cache misses. Completion tokens 5,563, of which reasoning 0.
Runs with terms found in no source: 0.

Failed runs:
- q_014 run 4: {"verdict": "fail", "missing": ["Intelligent Cloud’s definition does not explicitly mention GitHub."], "contradictions": []}
- q_014 run 5: {"verdict": "fail", "missing": ["Intelligent Cloud explicitly includes SQL Server, Windows Server, and GitHub."], "contradictions": []}
- q_014 run 6: {"verdict": "fail", "missing": ["Intelligent Cloud’s definition should explicitly include GitHub; it is not named in the answer."], "contradictions": []}
- q_014 run 7: {"verdict": "fail", "missing": ["GitHub as an Intelligent Cloud offering"], "contradictions": []}
- q_014 run 8: {"verdict": "fail", "missing": ["The Intelligent Cloud definition does not name SQL Server, Windows Server, or GitHub."], "contradictions": []}
- q_014 run 10: {"verdict": "fail", "missing": ["Intelligent Cloud includes GitHub."], "contradictions": []}
DeepSeek balance 39.14 -> 38.66 CNY (the key is shared with other projects); judge spend $0.0047.

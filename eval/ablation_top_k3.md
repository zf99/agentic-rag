# Ablation: search top_k = 3 (PDF questions)

Run on an earlier prompt than `dev_summary.md` (before the theme, ratio-format and calculator rules; judge budget 4,000 tokens), with `pdf_tool.DEFAULT_TOP_K = 3`. The model may still pass its own top_k. Compare it with the top_k = 5 run on that same prompt, whose results file was later overwritten: q_006 3/3 12,306 tokens, q_012 3/3 12,158, q_014 3/3 10,778, q_017 3/3 41,795, q_025 0/3 57,575; together 12/15, retrieval 15/15, mean 26,922 tokens. Top_k = 3 scored 11/15, retrieval 14/15, mean 27,526 tokens.

5 questions × 3 runs. Passes 11/15 (73%); 3 questions passed every run; 4 were consistent across runs. Routing 15/15, retrieval 14/15.

| id | tier | scoring | required | passes | routing | retrieval | consistent | mean s | mean tokens |
|---|---|---|---|---|---|---|---|---|---|
| q_006 | 1 | llm_judge | pdf | 3/3 | 3/3 | 3/3 | yes | 5.68 | 10,500 |
| q_012 | 2 | llm_judge | sql,pdf | 3/3 | 3/3 | 3/3 | yes | 4.0 | 12,166 |
| q_014 | 2 | llm_judge | sql,pdf | 2/3 | 3/3 | 3/3 | no | 5.99 | 13,102 |
| q_017 | 2 | llm_judge | pdf | 3/3 | 3/3 | 2/3 | yes | 11.01 | 54,203 |
| q_025 | 3 | llm_judge | sql,pdf | 0/3 | 3/3 | 3/3 | yes | 14.33 | 47,659 |

By tier: {'1': '3/3', '2': '8/9', '3': '0/3'}. By scoring mode: {'llm_judge': '11/15'}.
Latency mean 8.2 s, max 14.9 s; tokens mean 27,526 per question, total 412,891; wall clock 235.3 s.

Failed runs:
- q_014 run 1: {"verdict": "fail", "missing": ["GitHub in Intelligent Cloud segment definition"], "contradictions": []}
- q_025 run 1: {"verdict": "fail", "missing": ["recurring revenue from subscriptions"], "contradictions": ["roughly 3x iPhone's growth in each year (FY2024 Services growth 12.9% vs iPhone 0.3% is ~43x, not ~3x)"]}
- q_025 run 2: {"verdict": "fail", "missing": ["recurring revenue from subscriptions", "iCloud"], "contradictions": []}
- q_025 run 3: {"verdict": "fail", "missing": ["recurring revenue from subscriptions", "iCloud (explicitly named as a strategic service)"], "contradictions": []}

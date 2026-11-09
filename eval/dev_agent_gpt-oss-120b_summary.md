# Evaluation: dev_agent_gpt-oss-120b (dev_questions_with_answers.json)

10 questions × 3 runs. Passes 20/30 (67%); 5 questions passed every run; 7 were consistent across runs. Routing 30/30, retrieval 15/15.

| id | tier | scoring | required | passes | routing | retrieval | consistent | mean s | mean tokens |
|---|---|---|---|---|---|---|---|---|---|
| q_001 | 1 | fuzzy_numeric | sql | 3/3 | 3/3 | n/a | yes | 1.22 | 4,762 |
| q_006 | 1 | llm_judge | pdf | 1/3 | 3/3 | 3/3 | no | 7.74 | 13,232 |
| q_008 | 1 | fuzzy_numeric | sql | 3/3 | 3/3 | n/a | yes | 2.77 | 5,100 |
| q_011 | 2 | exact_match_entity | sql | 3/3 | 3/3 | n/a | yes | 3.72 | 5,786 |
| q_012 | 2 | llm_judge | sql,pdf | 3/3 | 3/3 | 3/3 | yes | 6.18 | 16,846 |
| q_014 | 2 | llm_judge | sql,pdf | 2/3 | 3/3 | 3/3 | no | 6.5 | 12,886 |
| q_017 | 2 | llm_judge | pdf | 2/3 | 3/3 | 3/3 | no | 14.95 | 54,102 |
| q_018 | 2 | exact_match_entity | sql | 3/3 | 3/3 | n/a | yes | 2.28 | 5,446 |
| q_022 | 3 | llm_judge | sql | 0/3 | 3/3 | n/a | yes | 11.94 | 21,247 |
| q_025 | 3 | llm_judge | sql,pdf | 0/3 | 3/3 | 3/3 | yes | 25.62 | 71,134 |

By tier: {'1': '7/9', '2': '13/15', '3': '0/6'}. By scoring mode: {'exact_match_entity': '6/6', 'fuzzy_numeric': '6/6', 'llm_judge': '8/18'}.
Latency mean 8.3 s, max 33.11 s; tokens mean 21,054 per question, total 631,625; wall clock 344.3 s.
Runs with terms found in no source: 0.

Failed runs:
- q_006 run 2: {"verdict": "fail", "missing": ["risks from concentration of manufacturing operations in specific regions"], "contradictions": []}
- q_006 run 3: {"verdict": "fail", "missing": ["supply chain disruptions from geopolitical tensions, natural disasters, and health emergencies"], "contradictions": []}
- q_014 run 3: {"verdict": "fail", "missing": ["SQL Server", "Windows Server"], "contradictions": []}
- q_017 run 2: {"verdict": "fail", "missing": [], "contradictions": ["The answer states YouTube advertising revenue increased approximately 11.3%, while the reference says approximately 11.7%."]}
- q_022 run 1: {"verdict": "fail", "missing": ["Microsoft increased by $36.6B", "Apple increased by $25.1B"], "contradictions": []}
- q_022 run 2: {"verdict": "fail", "missing": ["Microsoft increased by $36.6B", "Apple increased by $25.1B"], "contradictions": []}
- q_022 run 3: {"verdict": "fail", "missing": ["Microsoft increased by $36.6B", "Apple increased by $25.1B"], "contradictions": []}
- q_025 run 1: {"verdict": "fail", "missing": ["10-K highlights Services as a key growth driver", "higher margins for Services", "recurring revenue from subscriptions", "Apple Music", "iCloud", "advertising as part of Services strategic importance"], "contradictions": ["The answer says the 10-K does not contain an explicit statement that Services are a strategic priority and that no language directly describes Services as strategically important, whereas the reference says the 10-K highlights Services as a key growth driver with higher margins and recurring revenue."]}
- q_025 run 2: {"verdict": "fail", "missing": ["10-K highlights Services as a key growth driver with higher margins and recurring revenue from subscriptions, App Store, Apple Music, iCloud, and advertising"], "contradictions": ["Answer states iPhone FY2023->FY2024 growth was 0.0%, while reference says 0.3%", "Answer states the 10-K does not contain an explicit statement that Services are a strategic priority or core growth driver, while reference says the 10-K highlights Services as a key growth driver"]}
- q_025 run 3: {"verdict": "fail", "missing": ["10-K highlights Services as a key growth driver", "recurring revenue from subscriptions", "Apple Music", "iCloud", "advertising as part of Services strategic importance"], "contradictions": ["Answer states the 10-K does not contain an explicit statement that Services are a strategic priority and no language directly describes Services as strategically important, whereas the reference says the 10-K highlights Services as a key growth driver with higher margins and recurring revenue."]}

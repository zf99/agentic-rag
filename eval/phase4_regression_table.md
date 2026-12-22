| round | set | passes, original judge | passes, judge gpt-6-luna | routing | retrieval | mean s | mean tokens per question | cost per question run |
|---|---|---|---|---|---|---|---|---|
| Fireworks qwen3p8-max (baseline) | dev | 29/30 | 26/30 | 30/30 | 15/15 | 6.0 | 15,929 | USD 0.0362 |
| Fireworks qwen3p8-max (baseline) | extra | 30/33 | 30/33 | 33/33 | 15/15 | 4.6 | 14,128 | USD 0.0311 |
| Phase 1: deepseek-flash, thinking high | dev | n/a | 25/30 | 30/30 | 15/15 | 3.8 | 15,473 | CNY 0.0083 |
| Phase 1: deepseek-flash, thinking high | extra | n/a | 30/33 | 33/33 | 15/15 | 3.0 | 14,127 | CNY 0.0076 |
| Phase 4: the same configuration, run again | dev | n/a | 25/30 | 30/30 | 15/15 | 4.0 | 15,265 | CNY 0.0085 |
| Phase 4: the same configuration, run again | extra | n/a | 31/33 | 33/33 | 15/15 | 3.0 | 13,364 | CNY 0.0070 |

### dev: passes per question under gpt-6-luna

| id | Fireworks qwen3p8-max (baseline) | Phase 1: deepseek-flash, thinking high | Phase 4: the same configuration, run again |
|---|---|---|---|
| q_001 | 3/3 | 3/3 | 3/3 |
| q_006 | 3/3 | 3/3 | 3/3 |
| q_008 | 3/3 | 3/3 | 3/3 |
| q_011 | 3/3 | 3/3 | 3/3 |
| q_012 | 3/3 | 3/3 | 3/3 |
| q_014 | 3/3 | 2/3 | 1/3 |
| q_017 | 3/3 | 3/3 | 3/3 |
| q_018 | 3/3 | 3/3 | 3/3 |
| q_022 | 2/3 | 2/3 | 3/3 |
| q_025 | 0/3 | 0/3 | 0/3 |

### extra: passes per question under gpt-6-luna

| id | Fireworks qwen3p8-max (baseline) | Phase 1: deepseek-flash, thinking high | Phase 4: the same configuration, run again |
|---|---|---|---|
| x_001 | 3/3 | 3/3 | 3/3 |
| x_002 | 3/3 | 3/3 | 3/3 |
| x_003 | 3/3 | 3/3 | 3/3 |
| x_004 | 3/3 | 3/3 | 3/3 |
| x_005 | 3/3 | 3/3 | 3/3 |
| x_006 | 3/3 | 3/3 | 3/3 |
| x_007 | 3/3 | 3/3 | 3/3 |
| x_008 | 3/3 | 3/3 | 3/3 |
| x_009 | 3/3 | 3/3 | 3/3 |
| x_010 | 0/3 | 0/3 | 1/3 |
| x_011 | 3/3 | 3/3 | 3/3 |

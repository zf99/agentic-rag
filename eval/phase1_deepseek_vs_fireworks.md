# Phase 1: the question-answering agent on DeepSeek, against the Fireworks baseline

Written 2026-12-22. Tables are produced by `python scripts/compare_evals.py`
from the result files in this directory. Three runs per question in every
round. The agent loop, the prompts, the tools and the chunks are the same in
all rounds (the v1 system prompt and tool descriptions are byte-identical to
the tagged take-home, and `chunks.jsonl` has the same SHA-256); what changed is
the chat model, the embedding model (`qwen3-embedding-8b` to
`text-embedding-3-small`, with the query instruction prefix removed) and the
judge.

## Result

| round | set | passes, original judge | passes, judge gpt-6-luna | routing | retrieval | mean s | mean tokens per question | cost per question run |
|---|---|---|---|---|---|---|---|---|
| Fireworks qwen3p8-max (baseline) | dev | 29/30 | 26/30 | 30/30 | 15/15 | 6.0 | 15,929 | USD 0.0362 |
| Fireworks qwen3p8-max (baseline) | extra | 30/33 | 30/33 | 33/33 | 15/15 | 4.6 | 14,128 | USD 0.0311 |
| DeepSeek deepseek-flash, thinking off | dev | n/a | 23/30 | 30/30 | 15/15 | 2.9 | 14,495 | CNY 0.0064 |
| DeepSeek deepseek-flash, thinking off | extra | n/a | 30/33 | 33/33 | 15/15 | 2.3 | 12,948 | CNY 0.0059 |
| DeepSeek deepseek-flash, thinking high | dev | n/a | 25/30 | 30/30 | 15/15 | 3.8 | 15,473 | CNY 0.0083 |
| DeepSeek deepseek-flash, thinking high | extra | n/a | 30/33 | 33/33 | 15/15 | 3.0 | 14,127 | CNY 0.0076 |
| DeepSeek deepseek-v4-pro, thinking off | dev | n/a | 21/30 | 30/30 | 15/15 | 6.4 | 11,954 | CNY 0.0210 |

### dev: passes per question under gpt-6-luna

| id | Fireworks qwen3p8-max (baseline) | DeepSeek deepseek-flash, thinking off | DeepSeek deepseek-flash, thinking high | DeepSeek deepseek-v4-pro, thinking off |
|---|---|---|---|---|
| q_001 | 3/3 | 3/3 | 3/3 | 3/3 |
| q_006 | 3/3 | 3/3 | 3/3 | 1/3 |
| q_008 | 3/3 | 3/3 | 3/3 | 3/3 |
| q_011 | 3/3 | 3/3 | 3/3 | 3/3 |
| q_012 | 3/3 | 3/3 | 3/3 | 3/3 |
| q_014 | 3/3 | 0/3 | 2/3 | 0/3 |
| q_017 | 3/3 | 3/3 | 3/3 | 2/3 |
| q_018 | 3/3 | 3/3 | 3/3 | 3/3 |
| q_022 | 2/3 | 2/3 | 2/3 | 3/3 |
| q_025 | 0/3 | 0/3 | 0/3 | 0/3 |

### extra: passes per question under gpt-6-luna

| id | Fireworks qwen3p8-max (baseline) | DeepSeek deepseek-flash, thinking off | DeepSeek deepseek-flash, thinking high |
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
| x_010 | 0/3 | 0/3 | 0/3 |
| x_011 | 3/3 | 3/3 | 3/3 |


## Reading the table

- **The judge changed, so pass rates are compared under one judge.** The
  Fireworks judges are unavailable (HTTP 412) and a DeepSeek judge may not
  grade DeepSeek answers, so the judge is now OpenAI's `gpt-6-luna`. It passed
  every reference answer and failed every corrupted one (6/6 and 6/6 on dev,
  3/3 and 3/3 on extra, in every round). It is stricter than the old judge:
  the stored Fireworks answers, scored again by `scripts/rejudge.py`, drop from
  29/30 to 26/30 on dev (q_025 from 2/3 to 0/3, q_022 from 3/3 to 2/3) and stay
  at 30/33 on extra. The fair baseline is therefore 26/30 and 30/33.
- **DeepSeek `deepseek-flash` with thinking on (the new default): 25/30 and
  30/33.** One run short of the baseline on dev, equal on extra. Routing and
  retrieval are unchanged at 30/30, 33/33 and 15/15, so the new embeddings
  retrieve every expected page.
- **The whole difference is q_014.** The reference lists GitHub among the
  parts of Intelligent Cloud. The filing names it inside a longer list ("Azure
  and other cloud services, comprising ... GitHub cloud services, Nuance
  Healthcare cloud services ..."); `deepseek-flash` often shortens that to
  "Azure and other cloud services" and the judge marks GitHub as missing. Ten
  more runs of q_014 alone gave 4/10 with thinking off and 6/10 with thinking
  on (`q014x10_ds_flash_*`). This is a real loss of completeness, not a judge
  artefact.
- **q_025 and x_010 fail for every model.** q_025's reference says the 10-K
  "highlights Services as a key growth driver" with "recurring revenue"; the
  filing does not say so, the agent reports that, and the stricter judge counts
  it as a contradiction. x_010's reference quotes a phrase from the segment
  note that no model's answer includes. Both were known limits of the gold set.
- **`deepseek-v4-pro` is not better: 21/30 on dev at 3.3 times the cost and
  twice the latency.** It fails q_014 in all three runs too, and q_006 twice.
  `deepseek-flash` stays the default model.
- **Thinking on is the default.** It gains two runs on dev (q_014) for
  0.9 s and CNY 0.002 per question; nothing else moves.
- **Latency and cost.** 3.8 s per question against 6.0 s. A question costs
  about CNY 0.008 at DeepSeek's off-peak list price (about two thirds of the
  prompt tokens are cache hits, billed at 2% of the input price) against
  USD 0.036 at Fireworks' list price for `qwen3p8-max`: roughly thirty times
  cheaper at 7 CNY to the dollar, the rate assumed here. Peak hours double
  the DeepSeek price.

## Files

| Round | Results | Summary |
|---|---|---|
| Fireworks baseline | `dev_results.json`, `extra_results.json` | `dev_summary.md`, `extra_summary.md` |
| Baseline answers under the new judge | `dev_rejudged_gpt-6-luna.json`, `extra_rejudged_gpt-6-luna.json` | |
| DeepSeek flash, thinking off | `dev_deepseek_results.json`, `extra_deepseek_results.json` | `*_summary.md` |
| DeepSeek flash, thinking high | `dev_deepseek_think_high_results.json`, `extra_deepseek_think_high_results.json` | `*_summary.md` |
| DeepSeek v4-pro, thinking off | `dev_deepseek_v4pro_results.json` | `dev_deepseek_v4pro_summary.md` |
| One-run development passes | `dev_ds_flash_none_r1`, `dev_ds_flash_high_r1`, `extra_ds_flash_none_r1`, `extra_ds_flash_high_r1` | |
| q_014, ten runs each | `q014x10_ds_flash_none`, `q014x10_ds_flash_high` | |

The "judge spend" and "balance" lines inside the eight summaries written
before 00:45 on 2026-12-22 overstate each run: the rounds ran four at a time
and each line measured the shared ledger and the shared balance. The totals in
`usage/openai_ledger.json` and `usage/deepseek_runs.jsonl` are correct, and the
script now counts per process.

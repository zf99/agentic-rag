# Progress log: DeepSeek migration and the Deep Agent

Branch `deep-agent`, local commits only. Times are US Eastern (the machine's
clock). The Chinese version is `docs/zh/progress.md`.

## Summary (read this first)

_Work in progress. This section is rewritten at the end of every phase._

- Done so far: Step 0 (keys), Phase 0 (plan), Phase 1 (the question-answering
  agent runs on DeepSeek with OpenAI embeddings).
- Phase 1 result: `deepseek-flash` with thinking on passes **25/30** dev runs
  and **30/33** extra runs; the Fireworks answers score 26/30 and 30/33 under
  the same (new, stricter) judge. Routing and retrieval are unchanged
  (30/30, 33/33, 15/15). 3.8 s and about CNY 0.008 per question.
- Fireworks is unavailable (HTTP 412, the same error as the November
  suspension), so the judge is OpenAI's `gpt-6-luna`.
- Spend so far: DeepSeek CNY 2.25 of 40.05 (balance **CNY 37.80**); OpenAI
  USD 0.044 of the USD 3 cap.

---

## Step 0: keys and the FY2023 filings (2026-12-21, 23:50)

What was done
- `.env` variable names checked (names only): `FIREWORKS_API_KEY`,
  `DEEPSEEK_API_KEY`, `OPENAI_API_KEY`, `SEC_USER_AGENT` are all set.
- `scripts/check_keys.py` written. One minimal call per provider; it prints
  pass or fail, the error type and the DeepSeek balance, never a key or a
  response body.
- The three FY2023 filings moved with `mv` from `data/pdfs/` to
  `data/v2/pdfs/` (the Microsoft file already had the right name). `data/pdfs/`
  is back to the original six files.
- Tag `fireworks-takehome-final` on `main` (1df9120); branch `deep-agent`.

Key numbers
- DeepSeek: OK (`deepseek-flash`, 1.8 s). Balance CNY 40.05, all topped up.
- OpenAI: OK (`text-embedding-3-small`, 1,536 dimensions).
- Fireworks: FAIL, HTTP 412 PRECONDITION_FAILED on chat and on the model list.

Spend: under CNY 0.01. DeepSeek balance after: CNY 40.05.

## Phase 0: reading and baseline (2026-12-22, 00:10)

What was done
- Read the README, the assignment, `docs/decisions.md` (D1 to D17), `app/`,
  `scripts/` and the summaries under `eval/`.
- New virtualenv in the worktree (`.venv`, Python 3.13) with the pinned
  `pymupdf==2.1` of the original environment, so that text extraction matches
  the committed index.
- Offline suite on the untouched code: **206 passed, 2 skipped** (126 s).
- Read the current DeepSeek and OpenAI documentation and the installed
  `deepagents` 0.7.54 and `langchain-deepseek` 1.2.1 sources, then probed the
  DeepSeek API directly (findings in `docs/deep_agent_debug_log.md`).
- Wrote `docs/deep_agent_plan.md`.
- Started the v2 data work (Phase 3 A and B) in parallel, because it does not
  depend on the migration.

Files to open: `docs/deep_agent_plan.md`.

Spend: about CNY 0.01 on probes. DeepSeek balance: CNY 40.05.

## Phase 1: DeepSeek for chat, OpenAI for embeddings (2026-12-22, 00:50)

What was done
- `app/config.py`, `app/llm.py` (a chat client and an embedding client),
  `app/budget.py` (OpenAI spend ledger with a hard USD 3 cap, DeepSeek cost
  from usage, balance reader), `app/coverage.py` (the data range as a
  parameter). The agent's adapter is now `openai_compat_chat_fn`: thinking
  switch and effort for DeepSeek, `reasoning_content` passed back, cache-hit
  and cache-miss tokens and cost per call.
- The filings index was rebuilt with `text-embedding-3-small` by the build
  command (639 chunks, 530,468 tokens, USD 0.0106). A search never builds;
  batches are by tokens; query vectors are cached on disk. The old index is
  kept as `data/index_fireworks_qwen3/`.
- The judge moved to OpenAI `gpt-6-luna` because Fireworks returns 412. The
  stored Fireworks answers were scored again with it, so the comparison uses
  one judge.
- Smoke test for both DeepSeek models (tool call, two-step loop with
  thinking, the 400 rule, forced tool choice) and the embedding call: all OK.
- The v1 system prompt and tool descriptions are byte-identical to the
  tagged take-home.

Key numbers (three runs per question, judge `gpt-6-luna`)

| configuration | dev | extra | routing | retrieval | mean s | tokens per question | cost per question |
|---|---|---|---|---|---|---|---|
| Fireworks `qwen3p8-max` (baseline, old judge 29/30 and 30/33) | 26/30 | 30/33 | 30/30, 33/33 | 15/15, 15/15 | 6.0, 4.6 | 15,929 | USD 0.036 |
| `deepseek-flash`, thinking off | 23/30 | 30/33 | 30/30, 33/33 | 15/15, 15/15 | 2.9, 2.3 | 14,495 | CNY 0.0064 |
| **`deepseek-flash`, thinking high (default)** | **25/30** | **30/33** | 30/30, 33/33 | 15/15, 15/15 | 3.8, 3.0 | 15,473 | CNY 0.0083 |
| `deepseek-v4-pro`, thinking off | 21/30 | not run | 30/30 | 15/15 | 6.4 | 11,954 | CNY 0.0210 |

- The whole gap to the baseline is q_014 (the model shortens the list of what
  Intelligent Cloud contains and drops GitHub): 2/3 with thinking, 0/3
  without; ten more runs gave 6/10 and 4/10. q_025 and x_010 fail for every
  model, as before.
- `deepseek-v4-pro` was tried once because of q_014 and did worse at three
  times the cost, so `deepseek-flash` stays.
- Offline tests: **263 passed, 2 skipped**.
- Cost model check: the eleven evaluation rounds sum to CNY 1.9594 in
  `usage/deepseek_runs.jsonl`; the balance went from 39.76 to 37.80.

Files to open
- `eval/phase1_deepseek_vs_fireworks.md` (comparison and per-question table)
- `docs/decisions.md`, D18 to D23
- `docs/deep_agent_debug_log.md`, DL-01 to DL-09
- `eval/model_smoke_test_deepseek.txt`

Spend in this phase: DeepSeek CNY 2.25 (probes 0.29, evaluations 1.96);
OpenAI USD 0.044 (index 0.0106, judge 0.0331, queries 0.00002).
DeepSeek balance after: **CNY 37.80**. All runs were off-peak.

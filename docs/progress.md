# Progress log: DeepSeek migration and the Deep Agent

Branch `deep-agent`, local commits only. Times are US Eastern (the machine's
clock). The Chinese version is `docs/zh/progress.md`.

## Summary (read this first)

_Work in progress. This section is rewritten at the end of every phase._

- Done so far: Step 0 (keys), Phase 0 (plan), Phase 1 (the question-answering
  agent runs on DeepSeek with OpenAI embeddings), Phase 2 (the Deep Agent and
  the first three-company report).
- **First report: `runs/dev02-v1/report.md`** (Apple, Microsoft, Alphabet on
  the take-home data). 3.2 million tokens, 100 model calls, 6.6 minutes,
  CNY 3.42 at peak prices. All 707 figures are found in the SQL result they
  cite and all 75 quotations are verbatim on the page they cite.
- Phase 1 result: `deepseek-flash` with thinking on passes **25/30** dev runs
  and **30/33** extra runs; the Fireworks answers score 26/30 and 30/33 under
  the same (new, stricter) judge. Routing and retrieval are unchanged
  (30/30, 33/33, 15/15). 3.8 s and about CNY 0.008 per question.
- Fireworks is unavailable (HTTP 412, the same error as the November
  suspension), so the judge is OpenAI's `gpt-6-luna`.
- The extended data set (v2) is built: 11 filings (FY2023 to FY2026; Alphabet
  to FY2025), statements from FY2019, cash flows, a free-cash-flow view. Its
  report is the next step.
- Spend so far: DeepSeek CNY 8.07 of 40.05 (balance **CNY 31.98**); OpenAI
  USD 0.063 of the USD 3 cap.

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

## Phase 2: the Deep Agent and the first report (2026-12-22, 01:50)

What was done
- New package `app/deep/` on `deepagents` 0.7.54 (`create_deep_agent`), with
  DeepSeek through a small subclass of LangChain's `ChatDeepSeek`.
- The reasoning check the task asked for: the stock LangChain class does not
  send `reasoning_content` back (0 of N assistant messages; HTTP 400 when
  thinking is switched on after a tool step). The subclass sends it, so
  thinking stays on (D24, `eval/langchain_reasoning_check.txt`).
- Tools: `run_sql` and `search_filings` wrapped unchanged, plus
  `verify_quote`. The wrapper numbers every call in
  `runs/<run_id>/evidence.jsonl`; the report cites `[E###]` after every
  figure and every quotation.
- Structure: a lead with no data tools (it plans with `write_todos`,
  delegates with `task`, writes and corrects the report) and three
  subagents with isolated contexts: `financial_analyst` (SQL only),
  `filing_reader` (one filing per call), `fact_checker`.
- File tools are confined to `runs/<run_id>/`; no shell, no delete; the
  evidence log can be neither written nor read by an agent.
- Budgets in one middleware: 6,000,000 tokens, 45 minutes, 40 subagent
  calls, model calls per agent; when one runs out the agent must answer
  from what it has and the report is marked INCOMPLETE.
- Deterministic checks (`app/deep/checks.py`): every figure against the
  evidence it cites, every quotation verbatim on its page, cited SQL run
  again, headings, advice wording. The agents can call them (`check_report`)
  and they run after every write of the draft.
- MLflow tracing with a local SQLite store.

Key numbers

| run | scope | tokens | model calls | time | cost | checks |
|---|---|---|---|---|---|---|
| `dev01-v1-aapl` (first design) | Apple | 5,562,167 | 97 | 5.9 min | CNY 1.95 | 255/259 figures, 30/30 quotations |
| **`dev02-v1`** (after the context work) | Apple, Microsoft, Alphabet | **3,213,315** | 100 | 6.6 min | **CNY 3.42** | **707/707 figures, 75/75 quotations** |

- Both runs were at peak prices (01:00 to 05:00 Eastern, twice the normal
  price); the same run off-peak costs about CNY 1.7.
- The first design spent 5.6 million tokens on one company. Two agents kept
  re-sending a growing context: the readers their old search excerpts, the
  fact checker the evidence log it was paging through. After the changes
  (D29) a reader uses about 165,000 tokens instead of 950,000 and the fact
  checker 150,000 to 510,000 instead of 3.2 million.
- `dev02-v1` by agent: lead 1,204,164 tokens (22 calls), six readers
  1,006,959 (40 calls), four analyst tasks 491,735 (30 calls), fact checker
  510,457 (8 calls).
- In `dev02-v1` the first draft had 5 problems for the program (4 figures
  with the wrong evidence id, 1 quotation not verbatim); after the lead's
  corrections it was clean. The fact checker then found 4 more that no
  program finds (a quotation used out of context, a limitation that
  contradicted a quoted figure, a reference to a table column that does not
  exist, a spliced quotation); all four were corrected.
- After this run the lead's corrections were changed to one call
  (`revise_report`); the next run is the first live use of it.
- Offline tests: **361 passed, 2 skipped** (62 of them for `app/deep/`).

Files to open
- `runs/dev02-v1/report.md`: the report (44 KB)
- `runs/dev02-v1/usage.json`: tokens, time and cost per agent and per
  subagent call; `todos.json`: the plan and how it moved; `checks.json`: the
  check results; `notes/`: what each subagent wrote; `transcripts/`: every
  agent's messages in compact form
- The trace: `mlflow ui --backend-store-uri sqlite:///mlflow.db`, then
  Experiments > `deep_agent_reports` > Traces. One trace per run, 1,119 spans
  for `dev02-v1`: the lead, each `task` call, the subagent under it, its
  model and tool calls. (`mlflow.db` is local and not committed.)
- `docs/decisions.md`, D24 to D31; `docs/deep_agent_debug_log.md`, DL-10 to
  DL-18

Spend in this phase: DeepSeek CNY 5.82 (trial run 1.95, two single-agent
probes 0.43, the full run 3.42, small checks 0.03), all at peak prices.
OpenAI USD 0.019 for the v2 index (958,812 tokens) and under USD 0.001 for
query embeddings. DeepSeek balance after: **CNY 31.98**.

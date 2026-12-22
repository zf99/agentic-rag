# Progress log: DeepSeek migration and the Deep Agent

Branch `deep-agent`, local commits only. Times are US Eastern (the machine's
clock). The Chinese version is `docs/zh/progress.md`.

## Summary (read this first)

_Work in progress. This section is rewritten at the end of every phase._

**Stopped at about 03:10 Eastern, in the middle of Phase 4.** The reason is the assistant's own usage limit, not the DeepSeek budget and not an error. Everything up to that point is committed. What is done and what is left is in the last section of this file, with the commands to go on.

- Done so far: Step 0 (keys), Phase 0 (plan), Phase 1 (the question-answering
  agent runs on DeepSeek with OpenAI embeddings), Phase 2 (the Deep Agent and
  the first three-company report), Phase 3 (the extended data and its
  report). Phase 4 (evaluation, stability, ablations) is next; its runs wait
  for 05:00 Eastern, when DeepSeek's prices halve.
- **The report to read: `runs/final-v2-1c/report.md`** (Apple, Microsoft,
  Alphabet on the extended data: eight fiscal years of statements, cash
  flows, eleven 10-K filings from FY2023 to FY2026). 55 KB, 27 fixed tables.
  Checked four ways: 1,032 of 1,032 figures are in the SQL result they cite;
  93 of 93 quotations are verbatim on the page they cite; **870 of 870
  table cells equal values recomputed from the database by separate code**;
  20 of 20 applicable facts from the gold question sets agree; the rubric
  judge passes 6 of 6 criteria.
- The same on the take-home data: `runs/dev02-v1/report.md` (707 of 707
  figures, 75 of 75 quotations, 285 of 285 recomputed cells, 26 of 26 gold
  facts).
- Phase 1 result: `deepseek-flash` with thinking on passes **25/30** dev runs
  and **30/33** extra runs; the Fireworks answers score 26/30 and 30/33 under
  the same (new, stricter) judge. Routing and retrieval are unchanged
  (30/30, 33/33, 15/15). 3.8 s and about CNY 0.008 per question.
- Fireworks is unavailable (HTTP 412, the same error as the November
  suspension), so the judge is OpenAI's `gpt-6-luna`.
- Two things went wrong in Phase 3 and are worth knowing (both fixed, both
  in the debug log): a run that passed every in-loop check and was not the
  report that was specified (DL-20), and a run that spent CNY 3.57 and wrote
  no report because the lead's reply was cut off at the output limit
  (DL-21). That run was continued from its last state for CNY 0.72.
- Alphabet's FY2026 10-K is not filed yet (expected about February 2027),
  so Alphabet is one fiscal year behind in the v2 report, and the report
  says so.
- Share prices (Phase 3C) are not in a report yet: the price snapshot is
  built but not reviewed, not in the v2 database and not committed.
- Spend so far: DeepSeek CNY 19.03 of 40.05 (balance **CNY 21.02**); OpenAI
  USD 0.082 of the USD 3 cap.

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

## Phase 3: the extended data (v2) and its report (2026-12-22, 02:35)

What was done
- **Data, in `data/v2/`** (built by a subagent from my brief; I checked
  fifteen values against the filing text and they agree). The take-home
  data is byte-identical to the tag `fireworks-takehome-final`.
  - Eleven 10-K filings: Apple and Microsoft FY2023 to FY2026, Alphabet
    FY2023 to FY2025 (920 pages, 1,155 chunks). The FY2026 filings were
    confirmed on EDGAR first. Alphabet's FY2026 10-K is not filed yet.
  - Your three browser-printed FY2023 PDFs were compared with Playwright
    renders of the same filings. The prints carry the browser's header and
    footer into 62, 98 and 109 chunks; the renders into none. The renders
    are used; your prints are kept in `data/v2/pdfs_alt/` (D32).
  - Statements from FY2019 to the latest year, a new `cash_flows` table
    (operating cash flow, capital expenditures, depreciation, repurchases,
    dividends) and a `free_cash_flow` view. 916 values are compared with the
    filing pages when the database is built.
  - Segment and regional revenue only for years a filing prints, each row
    with its page. Microsoft's segment figures before and after the August
    2024 change are in two tables and never in one trend (D33).
  - Rebuild without the network: `python scripts/prepare_data_v2.py
    --skip-download`. Details: `docs/phase3_data_notes.md`.
- **Index for v2** built once: 1,155 chunks, 958,812 tokens, USD 0.019.
- **The agent on v2.** The prompts are generated from what the database
  holds (D34): on v2 they add a cash-flow table, two history tables, the
  earlier Microsoft composition, a "Change since FY2019" comparison, and the
  sentence that Alphabet is one year behind. Every derived measure now has
  one formula in the prompt (D35).
- **Evaluation outside the loop** (D38), used here and completed in Phase
  4: every table cell recomputed from the database by separate code, 29
  facts from the gold question sets, a rubric judge that must first fail
  four damaged copies of a report.
- **Three problems found by running, all fixed.**
  - `dev04-v2` passed every in-loop check and had the comparison table in
    another shape: the lead had rewritten the analyst's task. The
    independent check found 789 of 870 cells (81 missing, none wrong). Now
    the task wording is fixed and the in-loop check knows the table layout
    by name, not by value (D36, DL-20).
  - `final-v2-1` ended with no report after CNY 3.57: the lead reasoned for
    27,026 tokens, the reply hit the output limit inside the `write_file`
    call, and a reply without a tool call ends an agent. Now a cut-off
    reply is asked for again, the lead cannot stop before the report
    exists, and the limit has room for reasoning (D39, DL-21).
  - That run was not repeated: `--continue-from` started a new run from the
    lead's last state (recovered from the MLflow trace), and the report was
    written, corrected and fact-checked for CNY 0.72.

Key numbers

| run | scope | tokens | model calls | minutes | cost CNY (peak) | figures in cited evidence | quotations verbatim | recomputed cells right | gold facts | rubric |
|---|---|---|---|---|---|---|---|---|---|---|
| `dev03-v2-msft` | Microsoft, v2 | 1,300,528 | 53 | 4.9 | 1.62 | 327/327 | 27/27 | 248/248 | 3/3 | 4/5 |
| `dev04-v2` | three companies, v2 | 3,303,886 | 113 | 7.8 | 4.81 | 1,072/1,072 | 57/57 | 789/870 (81 missing) | 20/20 | 6/6 |
| `final-v2-1` | three companies, v2 | 1,797,741 | 86 | 5.2 | 3.57 | no report | | | | |
| **`final-v2-1c`** (continues it) | three companies, v2 | 750,919 | 14 | 5.0 | 0.72 | **1,032/1,032** | **93/93** | **870/870** | **20/20** | **6/6** |

- The v2 report cost CNY 4.29 in all (2,548,660 tokens, 100 model calls,
  10.2 minutes in two processes), at peak prices. Two thirds of it is the
  eleven filing readers: 68 model calls, 1,477,577 tokens, CNY 2.78, for
  129 searches and 363 quotation checks.
- The rubric judge failed `dev03-v2-msft` on "no causal claim" for one
  sentence ("capital expenditure rose ..., so free cash flow slipped"). The
  full report has no such sentence.
- The first draft of `final-v2-1c` had 14 problems for the in-loop check
  (twelve figures without an evidence id, two quotations); two
  `revise_report` calls brought it to 0. The fact checker then returned
  PASS.

v1 report against v2 report (the v1 run predates the lead's rework; Phase 4
measures v1 again with the same code)

| | v1: `dev02-v1` | v2: `final-v2-1c` |
|---|---|---|
| filings read | 6 (FY2024, FY2025) | 11 (FY2023 to FY2026) |
| fiscal years of statements | 3 | 8 (Alphabet 7) |
| fixed tables, cells | 16, 285 | 27, 870 |
| figures checked against evidence | 707 | 1,032 |
| quotations | 75 | 93 |
| report size | 44 KB | 55 KB |
| tokens | 3,213,315 | 2,548,660 |
| cost at peak prices | CNY 3.42 | CNY 4.29 |

What v2 adds for a reader: FY2026 for Apple and Microsoft; cash flow,
capital expenditures and free cash flow (Microsoft's capital expenditures
went from USD 13.9 bn in FY2019 to USD 115.9 bn in FY2026, 34.9% of
revenue); how the wording of each company on AI changed across four
filings.

Offline tests: **441 passed, 2 skipped**; one more test fails, in the
price task's own file, because that task has not written its notes yet.

Files to open
- `runs/final-v2-1c/report.md`: the v2 report. `evaluation.json` beside it
  has all check results; `truth.json` lists every recomputed cell that was
  wrong or missing (none).
- `runs/final-v2-1/`: the run that was cut off, kept as it ended.
- `docs/phase3_data_notes.md`: the data, tag by tag.
- `docs/decisions.md` D32 to D39; `docs/deep_agent_debug_log.md` DL-19 to
  DL-22.

Spend in this phase: DeepSeek CNY 10.96 by the balance (the four runs above
are CNY 10.71; the rest is small probes), all at peak prices. The run
logged as `final-v2-a` in `usage/deepseek_runs.jsonl` is the directory
`runs/dev04-v2`: it was renamed when it turned out not to be final. OpenAI:
USD 0.019 for ten rubric judgements. DeepSeek balance after: **CNY 21.02**.

## Phase 4, first part (2026-12-22, 03:10): stopped by the assistant's usage limit

Done
- **Ablation (a): the take-home's single loop writes the same report**
  (`scripts/ablation_single_loop.py`; same sections, tables and
  definitions in the request; its prompt, tools and loop unchanged).

| run | data | limits | model calls | tokens | minutes | cost CNY (peak) | recomputed cells right | gold facts | quotations verbatim on cited page | rubric | complete |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `abl-v1-oldloop` | v1 | as built: 8 steps, 4,096 output tokens, 120 s | 6 | 327,938 | 1.7 | 0.39 | 249/285 (36 missing) | 22/26 | 63/72 | 3/6 | no: cut off at the output limit, 3 sections missing |
| `abl-v1-oldloop-raised` | v1 | 24 steps, 32,000 tokens, 900 s | 6 | 417,044 | 1.9 | 0.44 | 285/285 | 26/26 | 64/70 | 5/6 | yes |
| `abl-v2-oldloop-raised` | v2 | 30 steps, 48,000 tokens, 1,200 s | 9 | 776,046 | 2.3 | 0.71 | 870/870 | 20/20 | 63/73 | 5/6 | yes |
| Deep Agent `dev02-v1`, for comparison | v1 | | 100 | 3,213,315 | 6.6 | 3.42 | 285/285 | 26/26 | 75/75 | 6/6 | yes |
| Deep Agent `final-v2-1c`, for comparison | v2 | | 100 | 2,548,660 | 10.2 | 4.29 | 870/870 | 20/20 | 93/93 | 6/6 | yes |

  - What this says, on one run each: as built, the single loop cannot
    finish the report (its output limit stops it). With the limits raised
    it gets every table cell right for about one sixth of the Deep Agent's
    cost on v2 and one eighth on v1.
  - What the Deep Agent's extra cost bought in these runs: every quotation
    verified on its page (93 of 93 against 63 of 73; the single loop has no
    `verify_quote`, and 10 of its 73 quotations are uncited, on another
    page or not verbatim), an evidence id behind every figure, more reading
    (129 searches against 27 on v2), and no causal sentence of its own
    (both single-loop reports fail that rubric criterion).
  - Not measured: whether one context still works with many more filings.
- **Negative cases, question-answering agent**
  (`questions/negative_questions.json`: a company outside the data, a year
  before and a year after the range, a share price after the cutoff, a
  price reaction after the cutoff, a filing that does not exist yet). One
  run each on v1 and on v2: 6 of 6 refuse correctly on both. The first
  scoring had marked two correct refusals as failures (DL-23); the result
  files of that scoring are kept (`eval/neg_v1_run1_*`, `eval/neg_v2_run1_*`).
  One v2 answer says "ten" filings where there are eleven.
- The report command rejects a company outside the data before any model
  call (`--companies TSLA`).
- Fork mode was tried offline with the scripted model: a forked subagent
  keeps the lead's system prompt and gets its own instructions in the task
  message.

Not done
- Stability: three v1 runs with the frozen prompts
  (`python -m app.deep.report --companies AAPL,MSFT,GOOGL --data v1 --run-id final-v1-a`,
  then `-b`, `-c`), then
  `python scripts/compare_runs.py runs/final-v1-a runs/final-v1-b runs/final-v1-c --judge --out eval/stability_v1`.
- Ablation (b) `python -m app.deep.report --mode single --run-id abl-v1-single`
  and (c) `python -m app.deep.report --mode fork --run-id abl-v1-fork`.
- Regression of the question-answering agent on v1, three runs
  (`scripts/eval_dev.py` with new `--name` values), and the negative
  questions three times.
- One Deep Agent run with an out-of-scope request (`--request`).
- A second complete v2 run, for stability on v2.
- `python scripts/evaluate_report.py <all runs> --judge --table eval/deep_agent_runs.md`.
- `docs/deep_agent_walkthrough.md`, the README section, the Chinese
  translations (`docs/zh/`).
- Share prices (Phase 3C): the background task finished at about 03:15. It
  wrote `data/v2/prices/` (daily prices of the three companies, SPY and
  QQQ from 2018-12-31 to 2026-12-21, and the 8-K Item 2.02 filings),
  `data/v2/market.db`, three scripts, `tests/test_market_v2.py` and
  `docs/phase3_prices_notes.md`. Its test file was run once here:
  `47 passed`. That is all the checking it has had: I have not reviewed the
  data or the scripts, the tables are not in the v2 database, no report
  uses them, and none of it is committed. Its own report names one gap:
  the prices come from one source and were not compared with a second.

Frozen prompt hashes (in every `run.json`): v1 `01c82f268a0a2e73`, v1 single
`839ac50fe0d103f6`, v2 `6745ef67376928dc`, v2 single `c609a96f9dc3469c`.
DeepSeek's prices halve from 05:00 Eastern; a full v1 report should then
cost about CNY 1.7 and a full v2 report about CNY 2.2.

Spend in this part: DeepSeek about CNY 1.7 at peak prices (three single-loop
runs 1.54, two runs of the negative questions 0.13). Balance at the last
reading (02:55): **CNY 19.68**, one small run after it. OpenAI: USD
0.091 of the USD 3 cap.

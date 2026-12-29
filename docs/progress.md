# Progress log: DeepSeek migration and the Deep Agent

Branch `deep-agent`, local commits only. Times are US Eastern (the machine's
clock). The Chinese version is `docs/zh/progress.md`.

## Summary (read this first)

**Everything in the task is done: Step 0, Phases 0 to 4, and the share prices
of Phase 3C.** All of it is committed on the branch `deep-agent` (local,
not pushed). The work stopped once, at about 03:10 Eastern, on the
assistant's own usage limit, and went on from 10:40.

**The report to read: `runs/final-v2-prices-b/report.md`** (Chinese:
`docs/zh/report_final-v2-prices-b.md`). Apple, Microsoft and Alphabet on the
extended data: statements from FY2019 to FY2026, cash flows, eleven 10-K
filings from FY2023 to FY2026, share prices to 21 December 2026. 46 KB, 29
tables, every figure with an evidence id, every quotation with its filing
and page. How it was checked:

| Check | Result |
|---|---|
| Figures found in the SQL result they cite | 1,132 of 1,132 |
| Quotations verbatim on the page they cite | 64 of 64 |
| Table cells equal to values recomputed from the database by separate code | **931 of 931** |
| Facts shared with the gold question sets | 20 of 20 |
| Rubric judge (`gpt-6-luna`, tested on damaged copies first) | 7 of 7 |
| Same configuration run again (`final-v2-prices-a`) | the same 931 cells, digit for digit |

It took 3.9 minutes, 2.58 million tokens, 103 model calls and CNY 2.03.

**Where to look next**
- `docs/deep_agent_walkthrough.md` (Chinese: `docs/zh/`): the learning
  document. What `create_deep_agent` adds, this run step by step, the
  evaluation, the ablations, and the points marked "Interview:".
- The trace: `.venv/bin/mlflow ui --backend-store-uri sqlite:///mlflow.db`,
  then Experiments, `deep_agent_reports`, Traces.
- `eval/deep_agent_runs_r2_q2.md`: all 20 report runs in one table.
- README, section "Research report (Deep Agent)": how to run it.
- `docs/zh/`: Chinese versions of the report, the walkthrough, this log,
  the decisions D18 to D46, the debug log, the plan, the two data notes and
  the README section.

**The numbers of Phase 4**
- Question answering on v1, three runs per question: dev 25/30 (Phase 1:
  25/30), extra 31/33 (30/33), routing and retrieval unchanged.
- Stability: v1 three runs, 285 of 285 cells identical; v2 two runs, 931 of
  931 identical; no contradiction between conclusions. The choice of
  quotations differs from run to run.
- Negative cases: 18 of 18 refusals on v1 and 18 of 18 on v2; a ticker
  outside the data is refused before any model call.
- Share-price questions on v2 with answers computed by code: 30 of 30.

**What the ablations showed** (one to three runs each, so directions, not
measurements)
- The old single loop cannot finish the report as built. With raised limits
  it gets every table right for CNY 0.22 to 0.35, and 88 to 93% of its
  quotations are verbatim on the page it cites.
- The Deep Agent without subagents passes every deterministic check at
  CNY 0.39, one fifth of the full run on v2. It reads one sixth as much.
- So the subagents are not what makes the tables right. What they add is
  depth of reading that stays on file and an independent fact check, which
  found two unsupported claims in the report above.
- Fork mode costs about the same as isolated and changes nothing measured.
- The cost of a run is the text it reads for the first time (45%) and the
  text it writes (54%); re-sent context is 1% at DeepSeek's cache price.

**Things to know**
- Fireworks still answers HTTP 412, so the judge is OpenAI's `gpt-6-luna`.
- Alphabet's FY2026 10-K is not filed yet (expected about February 2027);
  Alphabet is one fiscal year behind in the v2 reports, and they say so.
- Share prices come from one source and are used for description only: no
  reason for a move, no forecast.
- The rubric judge is the noisiest layer: its "no causal claim" verdict
  changed on 7 of 14 reports between two wordings of the rubric. No
  conclusion here rests on it alone.
- One quotation in the report to read has "gemini" for "Gemini" (Alphabet
  FY2025 10-K, page 5): the words are the filing's, the letter case is
  not. The quote check ignores case; the cause and the two fixes that
  followed are in DL-34 and D46.
- Open items are listed at the end of the Phase 4 entries below.

**Money.** DeepSeek: CNY 33.96 of 40.05 spent by the balance; **balance CNY
6.09** at 11:50 and at 12:02, and **CNY 6.05 at 12:22**. This project called
no model after 11:21 (its usage log ends there), so the last CNY 0.04 is
late accounting by the endpoint or one of your other projects on the same
key. The usage log of this project holds CNY
32.42 (report runs 29.54, evaluation of the question-answering agent 2.88);
the rest is key checks, smoke tests and small probes. OpenAI: USD 0.170 of
the USD 3 cap.

**Tests.** Offline suite: 469 passed, 2 skipped (the two that call the
real APIs; they run with `RUN_INTEGRATION=1`). The take-home had 206.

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

## Phase 3C: share prices (2026-12-22, 11:05)

What was done
- **Reviewed the price data that the background task had left** (it was
  unreviewed at the stop) and took it into the project.
  - `data/v2/prices/`: daily closes of AAPL, MSFT, GOOGL, SPY and QQQ,
    2018-12-31 to 2026-12-21, 2,005 rows each, one source (Yahoo Finance
    chart API), with the download time in a manifest; and the 98 8-K
    filings with Item 2.02 of the three companies since 2019, from EDGAR.
  - Every regular quarterly release (32 per company) was accepted by EDGAR
    after 16:00 Eastern, so the reaction day is the next trading day.
  - Two outside checks, both against figures the filings print. Apple's
    FY2026 10-K has a five-year total-return table; recomputed from the
    price file it gives 103.0, 117.9, 157.6, 177.6, 238.0 against the
    printed 103, 118, 158, 178, 238. And the average price paid in share
    repurchases in three 10-Ks (eight figures) lies inside the range of
    closes of its window each time.
- **Into the v2 database through the build script** (`prepare_data_v2.py`):
  tables `prices_daily`, `earnings_events`, `market_meta`, views
  `annual_returns`, `earnings_reactions`. `run_sql` reads them with the
  policy it already has. v1 is byte-identical to the tag; its schema text,
  tool specification and system prompt hash the same as before.
- **Into the report as description only** (D42): a section "Share prices and
  earnings releases" with two fixed tables (annual total return by calendar
  year, with SPY and QQQ beside the companies; one-day moves after the 32
  quarterly releases, with the mean move on all trading days as the base
  rate). The prompts forbid a reason for a move, a link between a move and a
  result, and a forecast; the fact checker is told to look for them; the
  rubric has a criterion for it.
- **Checked by a second computation**: `app/deep/market.py` recomputes both
  tables from the price rows and the acceptance times without the views
  the agents query. 61 more cells, 931 in all.
- `--no-prices` keeps the earlier v2 configuration (same prompt hash as
  before, pinned by a test).
- **Question answering on v2 knows the price tables too.** Ten questions with
  answers computed by code (`questions/price_questions_v2.json`): 30 of 30
  over three runs, including "why did Alphabet jump on that day" (gives the
  move, says the data cannot establish why) and "will Apple rise" (declines).

Key numbers (from the data, not from a model)

| | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 to 12-21 |
|---|---|---|---|---|---|---|---|---|
| AAPL total return % | 88.96 | 82.31 | 34.65 | -26.40 | 49.01 | 30.71 | 9.05 | 26.24 |
| MSFT | 57.56 | 42.53 | 52.48 | -28.02 | 58.19 | 12.93 | 15.58 | -4.35 |
| GOOGL | 28.18 | 30.85 | 65.30 | -39.09 | 58.32 | 36.01 | 65.99 | -7.05 |
| SPY | 31.22 | 18.33 | 28.73 | -18.18 | 26.18 | 24.89 | 17.72 | 8.46 |
| QQQ | 38.96 | 48.41 | 27.42 | -32.58 | 54.86 | 25.58 | 20.77 | 10.94 |

One-day move after a quarterly release, 32 releases each: Apple up 15, down
17, mean absolute move 3.3% (1.3% on all trading days); Microsoft 16 and 16,
4.0% (1.3%); Alphabet 17 and 15, 5.4% (1.4%).

Files to open
- `docs/phase3_prices_notes.md`: sources, rules, every check.
- `runs/dev05-v2-aapl-prices/report.md`: the one-company trial of the new
  section (323 of 323 cells, 7 of 7 facts, 6 of 6 rubric).
- `eval/price_v2_summary.md`: the ten price questions.
- `docs/decisions.md` D42, D43; `docs/deep_agent_debug_log.md` DL-26 to DL-29.

Limits: one price source and no second vendor to compare with; the reports
say so. Share prices printed inside the filings are garbled by the text
extraction (DL-29), so they are never taken from there.

Spend in this phase: DeepSeek CNY 0.92 (the trial report 0.78, the price
questions 0.15); OpenAI under USD 0.01. No download cost.

## Phase 4, second part (2026-12-22, 11:30): finished

What was done, in the order of the task list
1. **Regression of the question-answering agent on v1**, three runs per
   question: dev **25/30** (Phase 1: 25/30), extra **31/33** (30/33),
   routing 30/30 and 33/33, retrieval 15/15, 4.0 s and 3.0 s, CNY 0.0085 and
   0.0070 per question run (`eval/phase4_regression_table.md`). Every
   failing run is on a question that also failed in Phase 1 (q_014, q_025,
   x_010); q_022 now passes all three runs.
2. **Report checks.** Five layers, deterministic first (walkthrough,
   section 7): figures against cited evidence, quotations on their page,
   every table cell against a second computation, 29 facts from the gold
   sets (`questions/report_fact_checks.json`), and a rubric judge that must
   first fail damaged copies. The judge's rubric was revised once (D41);
   all runs were judged again under version 2 and the first verdicts kept.
3. **Stability.** v1: three runs, 285 of 285 cells identical, same leader on
   every measure, no contradiction (`eval/stability_v1.md`). v2 with
   prices: two runs, 931 of 931 identical, same leaders, no contradiction
   (`eval/stability_v2.md`). What differs between runs is which quotations
   are chosen and what is stressed.
4. **Negative cases.** Six questions, three runs each: 18 of 18 on v1 and
   18 of 18 on v2. The report command refuses a ticker outside the data.
   A report request for Nvidia, FY2015 and a January 2027 price says each
   is unavailable (`runs/neg-v1-aapl`).
5. **Ablations** (D40; walkthrough, section 8):

| Configuration (v1 unless noted) | Runs | Tokens | Model calls | Minutes | CNY off-peak | Searches | Recomputed cells | Quotations verbatim on page | Rubric v2 |
|---|---|---|---|---|---|---|---|---|---|
| a. old loop as built | 1 | 328 k | 6 | 1.7 | 0.19 | 18 | 249/285, incomplete | 63/72 | 3/6 |
| a. old loop, limits raised | 1 | 417 k | 6 | 1.9 | 0.22 | 23 | 285/285 | 64/70 | 5/6 |
| b. Deep Agent, no subagents | 2 | 924 k, 711 k | 16, 12 | 3.1, 2.6 | 0.40, 0.39 | 25, 24 | 285/285 | 69/69, 48/48 | 5/6, 6/6 |
| c. subagents, fork | 2 | 1,745 k, 1,712 k | 65, 63 | 2.6, 2.8 | 1.15, 1.13 | 70, 71 | 285/285 | 71/71, 66/66 | 5/6, 6/6 |
| subagents, isolated (default) | 3 | 1,327 k, 1,289 k, 1,578 k | 67, 64, 72 | 3.1, 2.8, 3.3 | 1.06, 1.07, 1.13 | 70, 71, 71 | 285/285 | 61/61, 50/50, 68/68 | 5/6, 5/6, 6/6 |
| v2: old loop, limits raised, no prices | 1 | 776 k | 9 | 2.3 | 0.35 | 27 | 870/870 | 63/73 | 6/6 |
| v2 with prices: no subagents | 1 | 1,058 k | 22 | 2.8 | 0.39 | 20 | 931/931 | 43/43 | 6/7 |
| v2 with prices: isolated (default) | 2 | 2,773 k, 2,580 k | 110, 103 | 4.8, 3.9 | 1.99, 2.03 | 128, 131 | 931/931 | 44/44, 64/64 | 7/7, 7/7 |

   What the table says, as far as one to three runs carry:
   - The tables of the report do not need subagents: every configuration
     that finished has every cell right.
   - The old loop cannot finish as built, and with raised limits 86 to 91%
     of its quotations are verbatim on the cited page; with `verify_quote`
     and the check in the loop it is 100% everywhere.
   - Without subagents the Deep Agent costs one fifth on v2 and reads one
     sixth as much (20 searches against 130). Its report has as many
     quotations as one of the two full runs. What the subagents add is
     reading depth that stays on file (346 to 374 verified quotations in the
     notes, 44 to 64 used) and an independent fact check, which in the
     report to read found two unsupported claims that no deterministic
     check can see.
   - Fork costs about the same as isolated and changes nothing measured.
   - The cost of a run is the text it reads for the first time and the text
     it writes; re-sent context is 1% of the bill at DeepSeek's cache price.
6. **v1 against v2** (same code, off-peak): v1 six filings, 16 tables, 285
   cells, about 1.4 million tokens, CNY 1.1; v2 eleven filings, 29 tables,
   931 cells, about 2.7 million tokens, CNY 2.0.

Files to open
- **`runs/final-v2-prices-b/report.md`**: the report (46 KB, 29 tables).
  `notes/` beside it holds what each subagent found; `evaluation_r2.json`
  all check results.
- `docs/deep_agent_walkthrough.md`: the learning document.
- `eval/deep_agent_runs_r2.md`: all 20 runs under one rubric;
  `eval/deep_agent_cost_and_depth.md`: cost, reading depth, cost per role.
- `python scripts/describe_run.py runs/final-v2-prices-b`: the run as a
  story (todos, turns, subagent calls, files, checks).
- MLflow: `.venv/bin/mlflow ui --backend-store-uri sqlite:///mlflow.db`,
  then Experiments, `deep_agent_reports`, Traces.
- `docs/decisions.md` D40 to D45; `docs/deep_agent_debug_log.md` DL-24 to
  DL-34.

Open, and said where it matters
- v1 reports do not mention Microsoft's August 2024 segment change (DL-25);
  the v2 reports do.
- `(In millions)` is removed as boilerplate from Microsoft's pages (DL-22).
- The judge is noisy on "no causal claim": its verdict changed on 7 of 14
  reports between two wordings of the rubric (DL-24).
- One to three runs per configuration; `deepseek-v4-pro` was not tried on
  the report.
- The quote check ignores letter case (DL-34); prices printed in a
  filing's tables are garbled in the extracted table rows (DL-29).

Spend in this part: DeepSeek CNY 11.80 (eleven report runs 11.16, four
evaluation rounds of the question-answering agent 0.64), all off-peak;
OpenAI USD 0.08 with Phase 3C (rubric, stability and answer judgements).

## Phase 4, third part (2026-12-22, 12:10): Chinese versions and a last fix

Done
1. **Chinese versions** in `docs/zh/`, nine files: the report
   (`report_final-v2-prices-b.md`, quotations kept in English with a
   Chinese rendering after each), the walkthrough, this log, the decisions
   D18 to D45, the debug log, the plan, the two data notes of Phase 3 and
   the README section. Each was compared with its source by a script:
   the same code blocks, headings, table rows, evidence, decision and
   debug ids, and every number of the source present in the translation.
2. **A defect found while the Chinese report was read against the
   original** (DL-34): one quotation in `final-v2-prices-b` and in
   `final-v1-a` reads "gemini" where the filing prints "Gemini". The
   reader's correct quotation had been rejected because the extracted text
   breaks "half-billion-user" at a line end; the hint of the rejected
   check was in lower case; the reader quoted the hint, and the check
   ignores case. The hint is now in the filing's own letters. The two
   reports are kept as they were written.
3. **Measured for the same entry**: in the 17 runs with the quote tool, 52
   of 3,378 `verify_quote` calls were rejected as not verbatim, and 32 of
   the 52 were correct but for a compound word broken at a line end. The
   rule was not widened after the evaluation: it would raise two stored
   counts by one quotation each.
4. **Corrections to documents**: D42 and the Phase 3C entry name both
   outside checks of the price file; DL-29 gives the exact garbled strings;
   the README commands name the interpreter of the virtual environment.

Files to open
- `docs/zh/report_final-v2-prices-b.md`, `docs/zh/deep_agent_walkthrough.md`,
  `docs/zh/progress.md`.
- `docs/deep_agent_debug_log.md`, DL-34.

Spend in this part: none. No model was called after 11:21. DeepSeek balance
at 12:02: CNY 6.09. OpenAI: USD 0.170 of 3.

## Phase 4, fourth part (2026-12-22, 12:25): the quote rule joins words broken at a line end; all runs evaluated again

Asked for after the third part ("修并重评").

Done
1. **The rule** (D46, DL-34). `QuoteIndex` reads a compound word that the
   extracted text breaks at a line end ("half-billion-" and "user") as one
   word as well. The 32 quotations that had been rejected wrongly now
   verify, and so does the sentence that led to "gemini". Six new tests,
   one of them that an evaluation under a new rule never goes into an
   earlier file.
   `scripts/check_quotes.py`, the check of the question-answering agent's
   answers, keeps the rule of the take-home.
2. **All twenty runs evaluated again, offline.** No model call, no cost.
   New files: `runs/<id>/evaluation_r2_q2.json` and
   `eval/deep_agent_runs_r2_q2.md`. The earlier files are kept, and the
   rubric verdicts are the stored ones.
3. **Three rows of twenty changed**, compared field by field:
   - `abl-v1-oldloop-raised`: 65 of 70 quotations verbatim (was 64).
   - `abl-v2-oldloop-raised`: 64 of 73 (was 63). The single loop with
     raised limits is at 88 to 93%, not 86 to 91%.
   - `abl-v1-oldloop`: 407 of 408 figures (was 413 of 414). The rows of the
     single loop are now computed again like all others, and six formula
     factors are no longer figures (DL-31).
   - Every Deep Agent run is unchanged. The report to read is still at 64
     of 64 quotations, 1,132 of 1,132 figures and 931 of 931 cells.
4. **Documents.** D46 added; DL-34 closed except for letter case; the
   walkthrough, the README and the summary above carry the new numbers and
   the new table. Earlier entries of this log keep the counts and file
   names of their time (64/70, 63/73, 86 to 91%,
   `eval/deep_agent_runs_r2.md`). This replaces item 3 of the third part.

Not done
- No report run was made under the new rule: it would cost about CNY 2 and
  be a third final report.
- The reports were not edited. The "gemini" quotation stays in the two
  reports, and the check still ignores letter case.

Files to open
- `eval/deep_agent_runs_r2_q2.md`, against `eval/deep_agent_runs_r2.md`.
- `docs/decisions.md`, D46; `docs/deep_agent_debug_log.md`, DL-34.

Spend in this part: none. DeepSeek balance at 12:22: CNY 6.05 (6.09 at
12:02; no call of this project in between). OpenAI: USD 0.170 of 3, ledger
unchanged since 11:22. Tests: 469 passed, 2 skipped.


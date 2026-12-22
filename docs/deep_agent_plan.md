# Plan: DeepSeek migration and a Deep Agent that writes research reports

Written 2026-12-22 at the end of Phase 0, on branch `deep-agent`
(base: `main` at 1df9120, tagged `fireworks-takehome-final`). The Chinese
version is `docs/zh/deep_agent_plan.md`.

## 1. Starting point

- Offline suite on the untouched code: 206 passed, 2 skipped, 126 s
  (new virtualenv, `pymupdf==2.1` as in the original environment).
- Baseline to compare against (Fireworks, `qwen3p8-max`, three runs per
  question): dev 29/30, routing 30/30, retrieval 15/15, 6.0 s and 15.9k tokens
  per question; extra 30/33, 4.6 s, 14.1k tokens.
- Keys, checked with `scripts/check_keys.py`: DeepSeek works (balance
  CNY 40.05), OpenAI embeddings work, **Fireworks returns HTTP 412
  PRECONDITION_FAILED** on chat and on the model list, the same error as the
  account suspension in November. The judge therefore moves to OpenAI.
- Facts read from the providers' current documentation and from the installed
  packages (not from memory):
  - DeepSeek: models `deepseek-flash` and `deepseek-v4-pro`; thinking is on by
    default (`thinking: {"type": "enabled" | "disabled"}`, `reasoning_effort`
    `low | high | max`, `none` switches thinking off); with tools in the
    request every earlier `reasoning_content` must be sent back or the API
    returns 400; `tool_choice: "required"` is rejected in thinking mode; usage
    reports `prompt_cache_hit_tokens` and `prompt_cache_miss_tokens`;
    `GET /user/balance`; 402 means the balance is exhausted.
  - DeepSeek prices per 1M tokens, off-peak / peak (peak is 09:00-12:00 and
    14:00-18:00 Beijing time on working days): flash CNY 0.02 / 0.04 cache
    hit, 1 / 2 cache miss, 4 / 8 output; v4-pro 0.15 / 0.30, 4.5 / 9, 13.5 / 27.
  - OpenAI: `text-embedding-3-small` USD 0.02 per 1M tokens; at most 8,192
    tokens per input, 2,048 inputs and 300,000 tokens per request. Cheapest
    current chat model: `gpt-6-luna` (USD 0.10 in, 0.50 out).
  - `deepagents` 0.7.54 (`create_deep_agent`), `langchain` 1.7.1, `langgraph`
    1.3.5, `langchain-deepseek` 1.2.1, `mlflow` 3.19.0. `write_todos` is opt-in
    (`TodoListMiddleware`), a `general-purpose` subagent is added unless a
    harness profile disables it, subagents take `mode: "isolated" | "fork"`,
    and `ChatDeepSeek` reads `reasoning_content` into
    `additional_kwargs` but does not send it back.

## 2. What changes, phase by phase

### Phase 1: DeepSeek for chat, OpenAI for embeddings (question-answering logic unchanged)

| File | Change |
|---|---|
| `app/config.py` | `DEEPSEEK_API_KEY`, `DEEPSEEK_BASE_URL`, `DEEPSEEK_MODEL`, `OPENAI_API_KEY`, `OPENAI_EMBEDDING_MODEL`; `FIREWORKS_API_KEY` optional; a `Dataset` (v1 or v2: database, PDF directory, index directory) |
| `app/llm.py` | one client becomes two: `ChatLLM` (DeepSeek) and `Embedder` (OpenAI, token-aware batches, spend ledger, query-vector cache) |
| `app/budget.py` | price tables, cost per call split by cache hit and miss and by peak hours, the usage ledger, the OpenAI hard cap of USD 3, the DeepSeek balance |
| `app/agent.py` | `fireworks_chat_fn` becomes a generic OpenAI-compatible adapter; thinking switch and effort in DeepSeek's form; `reasoning_content` passed back by default; cache hit and miss tokens in usage; data bounds in the system prompt come from the dataset |
| `app/tools/pdf_tool.py` | a search never builds or rebuilds the index (it reports the build command instead); batches by tokens; no query instruction prefix; the fiscal years offered come from the corpus |
| `app/eval.py`, `scripts/eval_dev.py` | judge on OpenAI (`gpt-6-luna`), second judge off by default, judge spend counted against the cap, results under new file names |
| `scripts/smoke_test_models.py` | `deepseek-flash` and `deepseek-v4-pro`: one tool call, a two-step tool loop with thinking, the 400 without `reasoning_content`; one OpenAI embedding |
| `scripts/download_*.py` | SEC `User-Agent` from `SEC_USER_AGENT` |
| `data/index/` | the Fireworks index moves to `data/index_fireworks_qwen3/` (`git mv`); the OpenAI index is built once by command and committed |

Acceptance: offline suite green; dev and extra on DeepSeek, one run per
question, next to the Fireworks baseline (pass rate, routing, retrieval,
latency, tokens, cost) in `eval/phase1_deepseek_vs_fireworks.md`.

### Phase 2: Deep Agent v1 on the existing data

New package `app/deep/`:

| Module | Role |
|---|---|
| `model.py` | `ChatDeepSeek` subclass that sends `reasoning_content` back; thinking switch |
| `evidence.py` | numbered evidence log, `runs/<run_id>/evidence.jsonl` |
| `tools.py` | LangChain tools around the existing `run_sql` and `search_filings` (same validation and caps) plus `verify_quote`; every call and result is logged as evidence `E001`, `E002`, ... |
| `quotes.py` | the quotation check shared with `scripts/check_quotes.py` |
| `prompts.py` | orchestrator and subagent prompts, report outline |
| `limits.py` | run budget: tokens (6M), wall clock, model calls, `task` calls; forced wrap-up that marks the report incomplete |
| `usage.py` | tokens, time and cost per agent |
| `agent.py` | `create_deep_agent(...)`: `FilesystemBackend(root_dir=runs/<run_id>, virtual_mode=True)`, no shell backend, `TodoListMiddleware`, three subagents |
| `report.py` | `python -m app.deep.report --companies AAPL,MSFT,GOOGL --data v1` |
| `checks.py` | deterministic checks of a finished report (Phase 4) |

The orchestrator plans with `write_todos`, delegates with `task` and reads
only the summaries that come back. Subagents: `filing_reader` (one filing per
call; `search_filings`, `verify_quote`; writes `notes/`), `financial_analyst`
(`run_sql` only; formulas shown), `fact_checker` (`run_sql`, `verify_quote`;
re-checks every number and quotation of the draft). No `execute` tool, no
LangSmith; tracing with `mlflow.langchain.autolog()` into a local store.
First the two-step tool-call check of the LangChain path in thinking mode.

### Phase 3: more data, under `data/v2/` (v1 untouched)

- Filings: the six originals copied, the three FY2023 filings (browser prints
  compared with a re-render by the original Playwright flow; the cleaner set
  is kept), FY2026 for Microsoft and Apple after confirming them on EDGAR.
  Alphabet's FY2026 10-K is not due until about February 2027.
- Structured data from SEC companyfacts: income statement and balance sheet
  FY2019 to latest; a new `cash_flows` table (operating cash flow, capital
  expenditures, depreciation and amortisation, repurchases, dividends) and a
  `free_cash_flow` view, each tag checked against the cash-flow statement page.
- Segment and geographic revenue curated by hand for the years a filing in the
  corpus prints, each number with file and page. Microsoft's pre-August-2024
  segment basis goes to its own table so the two bases never share a trend.
- Prices (last, if money is left): adjusted daily closes for the three stocks,
  SPY and QQQ from 2019; earnings dates from 8-K Item 2.02; description only.
- The data bounds in prompts and tool descriptions become parameters. The gold
  sets stay v1-only regressions; the refusal questions that v2 can answer get
  new references or are skipped, and the document says which.

### Phase 4: evaluation

1. Regression of the question-answering agent on v1, three runs.
2. Report checks, deterministic first: every tagged number recomputed from
   its evidence; every quotation verbatim on its cited page; the gold sets as
   a checklist (`questions/report_fact_checks.json`); new-data facts computed
   by code; then a rubric judge.
3. Stability: the same configuration two or three times; numbers must agree.
4. Negative cases: a company outside the data, years outside the range,
   prices after the cut-off.
5. Ablations, one run each, in this order: the single-loop agent writes the
   report; the deep agent without subagents; subagents in fork mode.

## 3. Budget

| Item | Estimate |
|---|---|
| Index v1 (639 chunks, about 0.8M tokens) and v2 (about 1.6M) | USD 0.05 |
| Judge calls on OpenAI, all rounds | USD 0.10 to 0.30 |
| Dev + extra, one run (about 320k tokens) | CNY 0.3 to 1.0 depending on thinking and peak hours |
| Dev + extra, three runs, final | CNY 1.5 to 3 |
| One report run (2M to 3M tokens, mostly cache hits) | CNY 1 to 3 |
| Reports: v1, v2, two stability repeats, three ablations, negative cases | CNY 10 to 20 |

Total expected: CNY 15 to 28 of the 40 available, under USD 1 on OpenAI
(hard cap 3). The balance is read before every phase and every report run;
a 402 or `is_available: false` stops all model calls. Peak hours (20:00 to
23:00 and 01:00 to 05:00 US Eastern) double DeepSeek prices, so the three-run
evaluation, the stability repeats and the ablations are scheduled after them
where the order of work allows.

## 4. Risks known at the start

- Thinking mode: the 400 without `reasoning_content`, `required` rejected,
  and reasoning tokens counted inside `max_tokens`. Each gets a test.
- `deepagents` is at 0.7.x and moves fast; fork mode is marked experimental.
  Versions are pinned.
- A cheaper judge may be laxer or stricter than the Fireworks judge; the
  sanity check (references pass, corrupted references fail) decides whether
  it is usable, and the comparison table says the judge changed.
- Browser-printed PDFs may break header removal and section detection.
- A report is long; number and quotation checks must be mechanical, because a
  judge model will not catch a wrong digit.

# 10-K Research Assistant

A local agentic RAG system that answers analyst questions about Apple, Microsoft and
Alphabet from two sources: a SQLite database of annual financials (FY2023–FY2025) and
the six 10-K filings (FY2024 and FY2025) as PDFs. One chat model decides, per question,
whether to query SQL, search the filings, or both, and every figure and quotation in an
answer is traceable to a query or an excerpt that the API and the UI return alongside it.

## The problem

The customer is a research team that reads annual reports by hand: cross-checking
management commentary against the financial tables, then building comparisons across
companies. Their prototype answers simple lookups and breaks on anything that needs
planning, several retrieval steps, or narrative and figures in the same answer. What they
asked for was a local proof of concept a reviewer can run and talk to: an assistant over a
SQLite database of annual financials and the six 10-K filings that decides per question
which source to use, gathers the evidence, and handles questions from direct lookup to
multi-step synthesis without leaving the material it was given. The interface was fixed in
advance: run on the reviewer's machine, support interactive use, and expose
`POST http://localhost:8000/api/chat` taking `{"question": "..."}` and returning a
top-level `answer`, as JSON or as an SSE stream.

Everything else was open, and that is where the work is. How the agent decides to route a
question. How the filings are split and searched so a citation names a real page. How an
answer stays traceable to a query or an excerpt. And how to tell whether any of it works:
the development set came with an answer key but no scorer, so the evaluation here is the
project's own. `docs/report.md` makes the case for these choices and shows where the
system still fails; `docs/decisions.md` logs each one with what it cost.

## Run it

Prerequisites: Python 3.11 or newer (developed and tested with 3.13), [uv](https://github.com/astral-sh/uv),
a DeepSeek API key (chat) and an OpenAI API key (query embeddings), macOS or Linux. The
project was first built on Fireworks; that version is the tag `fireworks-takehome-final`.

```bash
./setup.sh                                             # creates .venv, installs the starter deps, checks the data
uv pip install --python .venv/bin/python -r requirements.txt   # the project's own dependencies
cp .env.example .env                                   # then fill in DEEPSEEK_API_KEY= and OPENAI_API_KEY=
.venv/bin/python scripts/check_keys.py                 # one minimal call per provider, prints the DeepSeek balance
.venv/bin/python -m pytest -q                          # offline tests, about 2 minutes (PDF extraction)
.venv/bin/python -m uvicorn app.server:app --host 127.0.0.1 --port 8000
```

Then open <http://localhost:8000/> for the UI, or call the API:

```bash
curl -s -X POST http://localhost:8000/api/chat -H 'Content-Type: application/json' \
  -d '{"question": "What was Apple'\''s total net revenue in fiscal year 2025?"}'
```

The JSON response has a top-level `answer`, plus `evidence` (`sql`: every query with its
rows; `filings`: every search with its excerpts, each excerpt marking page starts as
`[p. N]`), `steps` (every model call and tool call), `usage`, `elapsed`, `stop_reason`,
`error` and `truncated`. The answer field is present even when the agent failed; `error`
then says why.

For server-sent events, send `Accept: text/event-stream` or `"stream": true`:

```bash
curl -s -N -X POST http://localhost:8000/api/chat -H 'Content-Type: application/json' \
  -H 'Accept: text/event-stream' -d '{"question": "How did Apple'\''s Greater China revenue change between fiscal year 2024 and fiscal year 2025, and does the 10-K filing explain why?"}'
```

Events: `status` per model or tool call as it happens, `answer` with `{"content": "..."}`,
`result` with the full JSON above, `done`. `GET /api/health` reports the models and the
index size (503 without an API key). A command-line entry point prints the same JSON:

```bash
.venv/bin/python -m app.agent "Which company has the highest current ratio in its most recent fiscal year?"
```

### Environment variables

Read from `.env` (loaded by `app/config.py`) or the environment.

| Variable | Default | Purpose |
|---|---|---|
| `DEEPSEEK_API_KEY` | required | DeepSeek API key, all chat calls |
| `OPENAI_API_KEY` | required | OpenAI API key, embeddings (and the evaluation judge) only |
| `DEEPSEEK_MODEL` | `deepseek-flash` | chat model for the agent |
| `DEEPSEEK_BASE_URL` | `https://api.deepseek.com` | chat endpoint |
| `OPENAI_EMBEDDING_MODEL` | `text-embedding-3-small` | embedding model for the filings index |
| `REASONING_EFFORT` | `high` | `none` switches thinking off; `low`, `high`, `max` set the effort |
| `DATASET` | `v1` | `v1` is the take-home data; `v2` is the extended data under `data/v2/` |
| `FINANCIALS_DB`, `PDF_DIR`, `INDEX_DIR` | from the dataset | data locations |
| `FIREWORKS_API_KEY` | optional | only for a Fireworks-hosted judge (`scripts/eval_dev.py --judge-provider fireworks`) |
| `SEC_USER_AGENT` | optional | contact string for the SEC download scripts |

Spending is bounded in code (`app/budget.py`). OpenAI spend is accumulated in
`usage/openai_ledger.json` and every OpenAI call is refused once it reaches USD 3. Query
embeddings are cached on disk, so repeated evaluations do not pay twice. Every evaluation
and report run appends its tokens (cache hits and misses apart) and its cost to
`usage/deepseek_runs.jsonl`, and stops when DeepSeek reports an insufficient balance.

### The filings index

`data/index/` ships with the repository (639 chunks, 1536-dim float16 embeddings from
`text-embedding-3-small`), so a fresh checkout answers its first question without building
anything. The index is used only when the embedding model, the chunking parameters and every
PDF's SHA-256 match and its own files pass their checksums. When they do not, a search
returns an error that names the build command; it never rebuilds on its own, because a
rebuild costs money. The build logs the estimated tokens and cost before its first request
and batches by tokens (at most 250,000 per request, under OpenAI's limit of 300,000).

```bash
.venv/bin/python -m app.tools.pdf_tool --build            # v1: about USD 0.011; add --force to rebuild
.venv/bin/python -m app.tools.pdf_tool --build --data v2  # the extended corpus
.venv/bin/python -m app.tools.pdf_tool "YouTube ads revenues" --company GOOGL --fiscal-year 2025
```

The index of the Fireworks version (`qwen3-embedding-8b`, 4096 dimensions) is kept as
`data/index_fireworks_qwen3/`; its chunk file is byte-identical to the new one.

## How it works

```
question ──> agent loop (app/agent.py) ──> run_sql (app/tools/sql_tool.py) ──> data/financials.db
                 │   deepseek-flash, tool_choice auto,
                 │   up to 8 tool-calling steps      ──> search_filings (app/tools/pdf_tool.py) ──> data/index
                 └──> answer + evidence ──> app/server.py (JSON or SSE) ──> app/static/index.html
```

- **Agent** (`app/agent.py`): a single tool-calling loop. The prompt fixes the data bounds
  (fiscal years, which years the filings cover), routes numbers and arithmetic to SQL and
  narrative to the filings, forbids any figure or fact that does not come from a tool result,
  and asks for citations by table or by filing and page. A reply with no tool call is asked
  again with tools required; identical calls are not executed twice; when the step or time
  budget runs out, one last call must answer from the evidence gathered.
- **SQL tool**: the model writes one read-only SELECT; a lexical validator, a read-only
  connection with an authorizer, a timeout and a row cap enforce the policy. The tool
  description carries the live schema and dataset notes (fiscal-year alignment, units,
  reconciliation items). It also serves as the calculator for figures taken from a filing.
- **PDF tool**: pymupdf extraction with section boundaries from bold `Item N` headers,
  running-header removal by repetition, tables re-rendered as `label | value | value`
  rows, ~800-token chunks that never cross a section and record where each page begins.
  Retrieval filters by company, fiscal year and section before scoring, then fuses BM25 and
  cosine ranks (reciprocal rank fusion, 2:1).
- **Server and UI**: FastAPI; a dependency-free page that streams progress, renders the answer
  and shows every query and excerpt behind it.

## Research report (Deep Agent)

A second entry point writes an equity research report on Apple, Microsoft and Alphabet with
a Deep Agent (LangChain `deepagents` on LangGraph): a lead agent that plans and delegates,
and three kinds of subagent (a SQL analyst, a filing reader, a fact checker). The
question-answering agent, the API and the UI above are unchanged. The learning document is
`docs/deep_agent_walkthrough.md`.

```bash
.venv/bin/python -m app.deep.report --companies AAPL,MSFT,GOOGL --data v2      # about 4 minutes, about CNY 2
.venv/bin/python -m app.deep.report --companies AAPL,MSFT,GOOGL --data v1      # the take-home data: about CNY 1.1
.venv/bin/python -m app.deep.report --companies MSFT --data v2 --run-id my-msft
```

| Option | Meaning |
|---|---|
| `--data v1` or `v2` | v1: the take-home data (FY2023 to FY2025, six filings). v2: FY2019 to FY2026, eleven filings, cash flows, share prices to 2026-12-21 |
| `--mode isolated` (default), `fork`, `single` | subagents with their own context; subagents that inherit the lead's conversation; no subagents (about one fifth of the cost, far less reading, no independent fact check) |
| `--no-prices` | v2 without the share-price section (the configuration of the earlier v2 reports) |
| `--request "..."` | an additional request passed to the lead |
| `--continue-from runs/<id>` | go on from the state in which another run of the same scope ended |
| `--max-tokens`, `--max-minutes`, `--max-task-calls` | budgets; when one runs out the report is finished from the evidence gathered and marked INCOMPLETE |

It needs `DEEPSEEK_API_KEY` and `OPENAI_API_KEY` (query embeddings, a few cents in total).
A ticker outside the data is refused before any model call. Agents have read-only data
tools, can write only inside `runs/<run_id>/`, have no shell and never go online.

**Where to look**

| What | Where |
|---|---|
| The report | `runs/<run_id>/report.md`. The one to read: `runs/final-v2-prices-b/report.md` (Chinese: `docs/zh/report_final-v2-prices-b.md`) |
| Evidence behind every figure and quotation | `runs/<run_id>/evidence.jsonl`: the ids `[E012]` cited in the report |
| What each subagent found | `runs/<run_id>/notes/` |
| Tokens, time and cost per agent and per subagent call | `runs/<run_id>/usage.json`; `.venv/bin/python scripts/describe_run.py runs/<run_id>` tells the run as a story |
| The trace | `.venv/bin/mlflow ui --backend-store-uri sqlite:///mlflow.db`, then Experiments, `deep_agent_reports`, Traces (the store is local and not in the repository) |
| Evaluation of one run | `.venv/bin/python scripts/evaluate_report.py runs/<run_id> --judge` |
| All runs in one table | `eval/deep_agent_runs_r2_q2.md`, `eval/deep_agent_cost_and_depth.md` |
| Stability | `eval/stability_v1.md` (three runs), `eval/stability_v2.md` (two runs) |
| Regression of the question-answering agent, negative cases, share-price questions | `eval/phase4_regression_table.md`, `eval/neg_v1_final_summary.md`, `eval/neg_v2_final_summary.md`, `eval/price_v2_summary.md` |
| Progress, decisions, problems | `docs/progress.md`, `docs/decisions.md` (D18 to D46), `docs/deep_agent_debug_log.md` |
| Chinese versions of these documents and of the report | `docs/zh/` |

**Results** (details in section 7 of the walkthrough). Final v2 reports, two runs: every one
of 1,176 and 1,132 figures is in the query result it cites; 44 of 44 and 64 of 64
quotations are verbatim on the cited page; 931 of 931 table cells equal values recomputed
from the database by separate code, in both runs and identical between them; 20 of 20
facts from the gold question sets agree; the rubric judge passes 7 of 7 criteria. The
share-price section describes only: it gives no reason for a move and no forecast.

## Evaluation

The assignment provides questions and reference answers but no scorer; `app/eval.py` and
`scripts/eval_dev.py` are ours. Each question runs three times. Scoring follows the key's
`evaluation` field: numeric answers by tolerance on the number of the reference's kind,
entity answers by the first company named plus the number, and the rest by a judge model
from a different family than the answering model (now OpenAI's `gpt-6-luna`; on Fireworks
it was `deepseek-v4p1-flash` with `kimi-k3` as a second judge). The judge is checked on the
key itself (must pass) and on a corrupted key (must fail). Routing, retrieval of
hand-labelled target pages, latency, tokens, cost and names that appear in no source are
recorded per run.

```bash
.venv/bin/python scripts/eval_dev.py --name dev_myrun --runs 3                  # eval/dev_myrun_summary.md
.venv/bin/python scripts/eval_dev.py --name extra_myrun --runs 3 --questions questions/extra_questions.json
.venv/bin/python scripts/compare_evals.py                                       # the comparison table
```

`--name` is required and an existing result is never overwritten.

**On DeepSeek** (`eval/phase1_deepseek_vs_fireworks.md`): `deepseek-flash` with thinking on
passes 25/30 dev runs and 30/33 extra runs, against 26/30 and 30/33 for the Fireworks
answers scored by the same judge; routing 30/30 and 33/33, retrieval 15/15, mean 3.8 s and
about CNY 0.008 per question.

**On Fireworks**, the original submission (details in `eval/`): dev set 29/30 runs, 9 of 10 questions
passing every run, routing 30/30, retrieval 15/15, judge agreement 94%, mean 6.0 s and
about 16k tokens per question. Eleven self-written questions covering refusals,
FY2023-only figures, FY2024 filings and cross-company comparisons: 30/33. The one dev
failure is a judge verdict that asks for reference wording the filing does not use; the
one extra question that fails on every run misses a definition that sits only in a
financial-statement note. `dev_answers.json` is the first run of the final dev evaluation,
kept as produced; a manual audit of its ten answers against the database and the PDFs
found every number, quotation and page citation consistent and one counting slip
(q_025 says "six offerings" and lists five).

## Layout

```
app/            config, chat and embedding clients (llm), budget, coverage, agent loop, server, static UI,
                tools/ (sql_tool, pdf_tool), eval, deep/ (the Deep Agent: agent, prompts, limits, evidence,
                checks, truth, facts, rubric, market, report)
data/           financials.db, pdfs/ (six 10-Ks), index/ (prebuilt filings index), v2/ (extended data)
usage/          OpenAI spend ledger and the DeepSeek usage log
questions/      dev questions, public answer key, our extra questions
eval/           evaluation results and summaries, ablations
scripts/        data download and build scripts (from the assignment), eval_dev.py, model smoke test,
                report evaluation (evaluate_report, compare_runs, describe_run, summarise_runs), v2 data builders
runs/           one directory per report run: report.md, evidence.jsonl, notes/, usage.json, evaluation files
tests/          offline tests; real-API tests run with RUN_INTEGRATION=1
docs/           decision log, progress log, debug log, Deep Agent walkthrough and plan, data notes,
                figures, report; zh/ (Chinese versions)
```

## Assumptions and limitations

- The PDFs are the six renders shipped under `data/pdfs/`; section and table tests pin page
  numbers read off those files, and the index is keyed to their content hashes.
- Fiscal years follow each company's own calendar (Apple September, Microsoft June, Alphabet
  December); comparisons use `fiscal_year`, never calendar dates.
- The judge compares answers with the reference only; it does not read the filings, so it
  enforces the reference's wording and cannot see errors the reference does not cover. The
  extra questions were written after the dev set and revised after a first run; they are a
  regression set, not a held-out set.
- Single-turn questions only; no conversation memory. No request rate limiting.
- The implementation was developed with AI assistance (Claude Code); the report says how.

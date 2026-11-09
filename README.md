# 10-K Research Assistant

A local agentic RAG system that answers analyst questions about Apple, Microsoft and
Alphabet from two sources: a SQLite database of annual financials (FY2023–FY2025) and
the six 10-K filings (FY2024 and FY2025) as PDFs. One chat model decides, per question,
whether to query SQL, search the filings, or both, and every figure and quotation in an
answer is traceable to a query or an excerpt that the API and the UI return alongside it.

The original assignment text is in [ASSIGNMENT.md](ASSIGNMENT.md). The report is in
`docs/`.

## Run it

Prerequisites: Python 3.11 or newer (developed and tested with 3.13), [uv](https://github.com/astral-sh/uv),
a Fireworks API key, macOS or Linux.

```bash
./setup.sh                                             # creates .venv, installs the starter deps, checks the data
uv pip install --python .venv/bin/python -r requirements.txt   # the project's own dependencies
cp .env.example .env                                   # then put your key in FIREWORKS_API_KEY=
.venv/bin/python -m pytest -q                          # 206 offline tests, about 2 minutes (PDF extraction)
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
| `FIREWORKS_API_KEY` | required | Fireworks API key |
| `FIREWORKS_MODEL` | `accounts/fireworks/models/qwen3p8-max` | chat model for the agent |
| `FIREWORKS_EMBEDDING_MODEL` | `accounts/fireworks/models/qwen3-embedding-8b` | embedding model for the filings index |
| `REASONING_EFFORT` | model default | `none` switches the chat model's thinking off |
| `FINANCIALS_DB`, `PDF_DIR`, `INDEX_DIR` | `data/financials.db`, `data/pdfs`, `data/index` | data locations |

### The filings index

`data/index/` ships with the repository (639 chunks, 4096-dim float16 embeddings, 7 MB), so
a fresh checkout answers its first question without embedding anything. The index is reused
only when the embedding model, the chunking parameters and every PDF's SHA-256 match and its
own files pass their checksums; otherwise the first search rebuilds it (about two minutes of
PDF extraction plus three embedding requests) and logs why. To build or verify it explicitly:

```bash
.venv/bin/python -m app.tools.pdf_tool --build            # add --force to rebuild
.venv/bin/python -m app.tools.pdf_tool "YouTube ads revenues" --company GOOGL --fiscal-year 2025
```

## How it works

```
question ──> agent loop (app/agent.py) ──> run_sql (app/tools/sql_tool.py) ──> data/financials.db
                 │   qwen3p8-max, tool_choice auto,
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

## Evaluation

The assignment provides questions and reference answers but no scorer; `app/eval.py` and
`scripts/eval_dev.py` are ours. Each question runs three times. Scoring follows the key's
`evaluation` field: numeric answers by tolerance on the number of the reference's kind,
entity answers by the first company named plus the number, and the rest by a judge model
from a different family (`deepseek-v4p1-flash`, with `kimi-k3` as a second judge for
agreement). The judge is checked on the key itself (must pass) and on a corrupted key (must
fail). Routing, retrieval of hand-labelled target pages, latency, tokens and names that
appear in no source are recorded per run.

```bash
.venv/bin/python scripts/eval_dev.py --runs 3                                   # eval/dev_summary.md
.venv/bin/python scripts/eval_dev.py --runs 3 --questions questions/extra_questions.json --name extra
.venv/bin/python scripts/eval_dev.py --runs 1 --write-answers dev_answers.json  # regenerate the submission file
```

Results on the final code (details in `eval/`): dev set 29/30 runs, 9 of 10 questions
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
app/            config, Fireworks client, agent loop, server, static UI, tools/ (sql_tool, pdf_tool), eval
data/           financials.db, pdfs/ (six 10-Ks), index/ (prebuilt filings index)
questions/      dev questions, public answer key, our extra questions
eval/           evaluation results and summaries, ablations
scripts/        data download and build scripts (from the assignment), eval_dev.py, model smoke test
tests/          206 offline tests; two real-API tests run with RUN_INTEGRATION=1
docs/           decision log, figures, report
ASSIGNMENT.md   the original assignment text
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

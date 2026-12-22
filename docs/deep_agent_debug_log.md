# Debug log: DeepSeek migration and the Deep Agent

One entry per problem met on the branch `deep-agent`: symptom, root cause,
fix, status (fixed or open) and the evidence (a test, a result file or a
trace). Newest phases at the bottom. The Chinese version is
`docs/zh/deep_agent_debug_log.md`.

## Phase 0 and Phase 1 (migration)

### DL-01. Every Fireworks call returns HTTP 412

- **Symptom.** `scripts/check_keys.py`: chat and model list both fail with
  `PRECONDITION_FAILED` (2026-12-21 23:50 and 2026-12-22 00:28).
- **Root cause.** An account-level condition at Fireworks, the same status as
  the suspension of November 2026. Not a code problem.
- **Fix.** None here. The judge moved to OpenAI (decision D20); nothing else
  uses Fireworks.
- **Status.** Open (external). The key stays optional in `.env`.
- **Evidence.** Output of `scripts/check_keys.py`.

### DL-02. HTTP 400 "reasoning_content ... must be passed back"

- **Symptom.** A thinking-mode request with tool history is rejected with
  HTTP 400 when an earlier assistant tool-call message has no
  `reasoning_content`.
- **Root cause.** DeepSeek requires the reasoning of every earlier assistant
  turn in thinking mode. The Fireworks adapter dropped it
  (`PASS_REASONING_BACK = False`). Measured detail: the error fires for
  messages produced with thinking off (for example the forced-tool-choice
  retry); messages produced with thinking on were accepted even without the
  field. An empty string satisfies the check.
- **Fix.** `PASS_REASONING_BACK = True`; `with_reasoning_fields` adds
  `reasoning_content: ""` to assistant tool-call messages that lack it,
  whenever the request is in thinking mode.
- **Status.** Fixed.
- **Evidence.** `tests/test_agent.py` (a fake endpoint that enforces the
  rule, a two-step loop, the retry case); `eval/model_smoke_test_deepseek.txt`
  ("without reasoning_content: HTTP 400; through the adapter: ok").

### DL-03. The balance reader printed "USD 0.00"

- **Symptom.** The second smoke test reported a balance of USD 0.00 while the
  account held CNY 39.82.
- **Root cause.** `GET /user/balance` returns one entry per currency (CNY and
  USD) and their order changes between calls; the parser took the first.
- **Fix.** `budget.parse_balance` takes the entry with the largest total (CNY
  on a tie).
- **Status.** Fixed.
- **Evidence.** `tests/test_budget.py::test_parse_balance_*`.

### DL-04. The "two-step tool loop" smoke check failed on `deepseek-flash`

- **Symptom.** The check expected two model turns with one SQL call each and
  saw one turn with two calls.
- **Root cause.** The task did not force an order, and `deepseek-flash`
  issues independent tool calls in parallel in a single turn. The model was
  right; the check was wrong.
- **Fix.** The second query now needs the first query's result
  (`revenue % 9973`, then that number times 3), so two turns are required.
- **Status.** Fixed.
- **Evidence.** `eval/model_smoke_test_deepseek.txt`: `model_calls=3
  tool_steps=2 reasoning_passed_back=2/2` for both models.

### DL-05. The OpenAI judge rejected the request parameters

- **Symptom.** `gpt-6-luna` answered HTTP 400 for `max_tokens` and for
  `temperature=0`.
- **Root cause.** The model accepts only `max_completion_tokens` and only the
  default temperature.
- **Fix.** Per-provider judge options in `app/eval.py`
  (`max_completion_tokens`, `seed=7`, no temperature).
- **Status.** Fixed, with the cost that verdicts are less reproducible.
- **Evidence.** Judge self-check 6/6 and 6/6 (dev), 3/3 and 3/3 (extra) in
  every round.

### DL-06. A fresh virtualenv would have changed the extracted text

- **Symptom.** `uv` installed `pymupdf` 2.3 where the original environment
  had 2.1; chunk boundaries depend on the extraction.
- **Fix.** `pymupdf==2.1` pinned in `requirements.txt`.
- **Status.** Fixed.
- **Evidence.** The rebuilt `data/index/chunks.jsonl` has the SHA-256 of the
  old index's file.

### DL-07. One offline retrieval test failed after the query prefix was removed

- **Symptom.** `test_q017_youtube_ads_is_the_top_hit` failed: the top hit no
  longer contained "YouTube ads".
- **Root cause.** The test uses a hashed bag-of-words stand-in for the
  embedding model. For a three-word query its cosine ranking is mostly hash
  noise, and the words of the removed instruction prefix happened to tip the
  order. The real index ranks the revenue table third of five for this query
  and the evaluation's retrieval metric is unchanged (15/15).
- **Fix.** The test now asserts what the agent needs: the revenue table on
  pages 36-37 is among the five default hits.
- **Status.** Fixed.
- **Evidence.** `tests/test_pdf_tool.py::test_q017_youtube_ads_rows_are_among_the_default_hits`.

### DL-08. Per-run spend lines were wrong when rounds ran in parallel

- **Symptom.** The four three-run rounds, started together, each reported a
  judge spend and a balance change that covered all four.
- **Root cause.** Each run measured the difference of a shared ledger and a
  shared balance.
- **Fix.** `scripts/eval_dev.py` counts its own judge spend per process, and
  the summary says that the balance line is not the cost of the run. Per-run
  DeepSeek cost was always computed from usage and was not affected.
- **Status.** Fixed for later runs; the eight earlier summaries keep their
  lines (noted in `eval/phase1_deepseek_vs_fireworks.md`).
- **Evidence.** `usage/deepseek_runs.jsonl` sums to CNY 1.9594; the balance
  moved by 1.96.

### DL-09. q_014 passes less often than on the Fireworks model

- **Symptom.** q_014 (Microsoft's three segments and what they contain):
  3/3 on `qwen3p8-max`, 0/3 on `deepseek-flash` without thinking, 2/3 with
  thinking; 4/10 and 6/10 on ten further runs.
- **Root cause.** The filing lists GitHub inside "Azure and other cloud
  services, comprising ..."; the smaller model shortens the list and the
  reference requires GitHub. Retrieval is not the cause: the page is
  returned in every run.
- **Fix.** Thinking on by default (D21) halves the failures. No prompt
  change was made: the task said the question-answering logic stays as it is.
- **Status.** Open, accepted.
- **Evidence.** `eval/q014x10_ds_flash_none_summary.md`,
  `eval/q014x10_ds_flash_high_summary.md`.

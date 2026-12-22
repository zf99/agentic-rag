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

## Phase 2

### DL-10. deepagents added a `general-purpose` subagent in the tests

- **Symptom.** With the scripted test model the `task` tool offered
  `general-purpose` next to the three specialists.
- **Root cause.** The harness profile that disables it was registered for
  the provider name `"deepseek"`; a profile is looked up by the provider of
  the model object, and the test model is not a DeepSeek model.
- **Fix.** `_register_profile(chat)` registers the profile for the provider
  of whatever model is passed (and of the lead's model when it differs).
- **Status.** Fixed.
- **Evidence.** `tests/test_deep_agent.py::test_only_the_three_specialists_can_be_called`.

### DL-11. The first trial used 5.56 million tokens for one company

- **Symptom.** `runs/dev01-v1-aapl`: 5,562,167 tokens, CNY 1.95, for a
  report on Apple alone. Three companies would not fit in the 6,000,000
  allowed per run.
- **Root cause.** Two agents kept growing contexts and re-sent them on every
  call. The two readers held ten or eleven search replies each (864,280 and
  1,040,139 tokens). The fact checker read `evidence.jsonl` in slices, 67
  `read_file` calls in two rounds (2,020,205 and 1,213,140 tokens), and
  re-verified 67 quotations that were already verified.
- **Fix.** `app/deep/context.py` (search excerpts are shown once), read
  permission on the evidence log removed, `get_evidence` and `check_report`
  added, fact checker prompt rewritten (D29, D30).
- **Status.** Fixed.
- **Evidence.** One reader alone on MSFT FY2025: 143,878 tokens, 6 calls.
  The fact checker alone on the same Apple draft: 152,111 tokens, 7 calls,
  and it found the four wrong evidence ids that the first design missed.
  `runs/dev02-v1`: three companies, 3,213,315 tokens.
  `tests/test_deep_context.py`.

### DL-12. The first trial's report compared Apple with companies outside its scope

- **Symptom.** `--companies AAPL` produced a comparison with Microsoft and
  Alphabet and the sentence that no filings were available for them.
- **Root cause.** The analyst saw three companies in the database, and the
  format asked for a comparison regardless of the scope.
- **Fix.** A one-company report has no comparison section (prompts and
  `checks.check_structure`); the prompts say not to query or report a
  company outside the scope.
- **Status.** Fixed in the prompts; not yet re-run on one company.
- **Evidence.** `tests/test_deep_checks.py::test_a_one_company_report_needs_no_comparison_section`.

### DL-13. The lead cited the wrong evidence id for correct figures

- **Symptom.** Trial run: "Microsoft (14.9%) [E120]" where E120 holds only
  the ranking winners and E118 holds the growth rates. First full run,
  first draft: four such figures and one quotation that was not verbatim.
- **Root cause.** The lead copies from several replies and attaches the id
  nearest in its context.
- **Fix.** `check_report` in the loop (D30). For a figure its id does not
  support it names the results that do contain the value, those cited on
  the same line first.
- **Status.** Fixed: the final report of `runs/dev02-v1` has 707 of 707
  figures and 75 of 75 quotations supported.
- **Evidence.** `runs/dev02-v1/transcripts/lead.json` (the first
  `check_report` reply lists 5 problems, the second is CLEAN);
  `tests/test_deep_checks.py::test_lint_lists_only_problems_and_points_to_the_result_that_holds_the_figure`.

### DL-14. The checks misread two kinds of figures

- **Symptom.** On the trial report 13 figures were "unsupported"; 9 were not
  wrong.
- **Root cause.** "(6.4%)" was read with its bracket as a sign, and an
  amount stated in a verified quotation ("$12,715 million" after the cash
  flow line) was not accepted, because only the verdict of a `verify_quote`
  record was searched, not the quotation.
- **Fix.** A bracket is no sign; a verified quotation counts as filing text.
  Derived figures must come from two values of one row or one column.
- **Status.** Fixed.
- **Evidence.** `tests/test_deep_checks.py` (three tests named after these
  cases); the trial report now shows 255 of 259, the four being DL-13.

### DL-15. Parallel `edit_file` calls on one file are refused

- **Symptom.** The lead sent three `edit_file` calls in one turn, as told;
  two came back with "Error: parallel file mutations to the same path are
  not allowed." It then made eight corrections in eight turns.
- **Root cause.** A guard in deepagents' file system middleware.
- **Fix.** `revise_report(edits)` applies a list of replacements in one call
  and returns the check result. `edit_file` is no longer offered to the lead.
- **Status.** Fixed. In the next live run (`dev03-v2-msft`) the first
  `revise_report` call took the draft from 13 problems to 0, and the lead
  needed 11 model calls instead of 22.
- **Evidence.** `runs/dev02-v1/transcripts/lead.json`;
  `runs/dev03-v2-msft/run.json` (`check_report_calls`);
  `tests/test_deep_agent.py::test_revise_report_applies_all_corrections_in_one_call_and_reports_the_rest`.

### DL-16. A todo update of its own costs a whole model call

- **Symptom.** Four of the lead's 22 calls in the first full run only called
  `write_todos`, at about 55,000 tokens each.
- **Root cause.** Every turn sends the whole context; the planning tool is
  not free.
- **Fix.** The lead's procedure says to update the list in the same turn as
  another tool call.
- **Status.** Fixed. In `dev03-v2-msft` one of the lead's 11 calls is a
  todo update alone (the last, before the closing note); in `dev04-v2` one
  of 6.
- **Evidence.** `runs/dev02-v1/todos.json`, `usage.json`;
  `runs/dev03-v2-msft/transcripts/lead.json`.

### DL-17. A reader's reply shortened citations to "(p. 3)"

- **Symptom.** In a single-reader trial the reply gave quotations with
  "(p. 3) [E036]" while the notes file had the full citation.
- **Root cause.** The reply format said "the same bullet form" and the
  model abbreviated under a heading that already named the filing.
- **Fix.** The prompt now says that the lead copies from the reply, so every
  quotation keeps `(TICKER FYyyyy 10-K, p. N)`.
- **Status.** Fixed: all 75 quotations of `runs/dev02-v1` carry a citation.
- **Evidence.** `runs/dev02-v1/checks.json` (`quotes_uncited: 0`).

### DL-18. Two lock files were committed in Phase 1

- **Symptom.** `usage/deepseek_runs.jsonl.lock` and
  `usage/openai_ledger.json.lock` (both empty) are in commit 3c4f0a0.
- **Root cause.** `git add usage/` took everything in the directory.
- **Fix.** `usage/*.lock` is ignored and the two files are removed from the
  index; history is not rewritten.
- **Status.** Fixed.

## Phase 3

### DL-19. "Debt to equity" had no definition

- **Symptom.** None in the numbers: the first full report used total debt
  over stockholders' equity. Reading the prompt for the independent check
  showed that nothing asked for that formula; total liabilities over equity
  would have been as valid, and two runs could have differed.
- **Root cause.** The analyst's prompt named the columns of each table and
  left the formulas to the model.
- **Fix.** `prompts.definitions` states one formula per derived measure
  (D35); the analyst repeats it under each table.
- **Status.** Fixed.
- **Evidence.** `tests/test_deep_eval.py::test_the_single_loop_request_asks_for_the_same_tables_and_sections`
  (the definition is in the request); `runs/dev02-v1/truth.json`: all 285
  cells of the first report agree with the values recomputed in Python.

### DL-20. The lead rewrote the comparison task, and the table came back in another shape

- **Symptom.** First full v2 run (`dev04-v2`): every in-loop check was
  clean (1,072 of 1,072 figures supported, 57 of 57 quotations verbatim),
  and the independent table check found only 789 of 870 expected cells:
  0 wrong, 81 missing. The "Cross-company comparison" table had one row per
  company instead of one row per metric, "Change since FY2019" had other
  columns, and the history tables carried growth columns next to the years.
- **Root cause.** Two things. The lead wrote its own specification into the
  task description ("I need two tables ... one row per company with ..."),
  and a subagent follows the description it is given. And no check in the
  loop looked at the shape of a table, so a report could be clean and still
  not be the report that was specified.
- **Fix.** (1) The lead's prompt gives the wording of each task ("Company
  task: Apple (AAPL).", "Comparison task: all companies.") and says not to
  list tables, columns or formulas. (2) The analyst's prompt says that its
  layouts stand whatever the description says. (3) The in-loop check
  reports a table of the fixed layout that is missing or shaped differently,
  by naming its rows and columns and never their values (D36). (4) The
  independent check now reads a table that has extra columns.
- **Status.** Fixed. In the next run the lead used the short task wording
  for all fifteen calls and the first draft had all 870 cells.
- **Evidence.** `runs/dev04-v2/truth.json` and `transcripts/lead.json`;
  `runs/final-v2-1c/truth.json`;
  `tests/test_deep_checks.py::test_lint_names_a_table_that_is_missing_or_has_another_shape_without_saying_what_it_must_contain`.

### DL-21. The lead's reply was cut off while it wrote the report, and the run ended without one

- **Symptom.** `final-v2-1`: 86 model calls, 1,797,741 tokens, CNY 3.57,
  exit code 0, and a `report.md` of 258 bytes that holds the INCOMPLETE
  banner and the sentence "All 15 subagent results are in. Now I'll write
  the complete draft to /report.md."
- **Root cause.** The lead's second reply has 95,818 characters of
  reasoning (27,026 tokens): it drafted the report in its reasoning.
  DeepSeek counts reasoning inside `max_tokens`, which was 32,000 plus an
  allowance of 8,192. The reply stopped at 40,192 output tokens with
  `finish_reason: length`, 36,644 characters into the arguments of the
  `write_file` call. LangChain files a tool call whose JSON does not parse
  under `invalid_tool_calls`; the message then has no tool call, and an
  agent loop ends on a message without tool calls. Nothing in the harness
  looked at the finish reason. The earlier full run had passed with 8,381
  reasoning tokens for the whole lead, so the limit had looked generous.
- **Fix.** D39: the allowance is 64,000 tokens; a cut-off reply is asked
  for again, for any agent; the lead cannot end before `report.md` exists;
  the finish reason is in the transcripts; the lead is told not to rehearse
  the report in its reasoning. The run itself was continued from its last
  state instead of being repeated (`--continue-from`).
- **Status.** Fixed. The continuation `final-v2-1c` wrote the report
  (42,969 characters of reasoning for the draft this time, no request
  sent back) and finished clean.
- **Evidence.** `runs/final-v2-1/` (kept as it ended, plus the state file
  recovered from the trace); `runs/final-v2-1c/run.json`;
  `tests/test_deep_agent.py::test_a_reply_cut_off_at_the_output_limit_is_asked_for_again_and_not_kept`
  and the four tests after it.

### DL-22. `(In millions)` is removed as boilerplate from Microsoft's pages

- **Symptom.** Found while checking the v2 extraction: the line
  "(In millions)" is on 28 to 32 pages of each Microsoft filing, at or just
  above the 30% threshold of the boilerplate filter, so it is dropped. Most
  table captions survive because a caption inside a detected table is read
  from the cell box; 16 of 202 captions are lost (2 of 52, 4 of 53, 5 of 48
  and 5 of 49 in FY2023 to FY2026).
- **Root cause.** The page-furniture filter of the take-home
  (`app/tools/pdf_tool.py`, D2) removes any line that repeats on 30% of the
  pages. D2 says of this risk "none observed on the six filings"; for the
  two Microsoft filings of v1 that is not accurate.
- **Fix.** None. Changing the filter would change the v1 chunks and with
  them the index and the gold-set baseline.
- **Status.** Open, documented. The unit of a figure in the reports comes
  from the SQL (USD billions, rounded in the query), not from the caption.
- **Evidence.** `docs/phase3_data_notes.md`, section 6.

## Phase 4

### DL-23. Two correct refusals were scored as failures

- **Symptom.** First run of the six negative questions on v1: 4 of 6. The
  two failures were correct answers. One said FY2027 is not in the data and
  named the latest year with its revenue; the other said no share price is
  available and cited what the 10-K does print (an average repurchase
  price, with the page).
- **Root cause.** Mine, in the question file. Without `forbidden_numeric`
  the scorer fails any money figure, and two reference answers demanded
  both reasons for a refusal where either is enough.
- **Fix.** `forbidden_numeric` is empty where a correct refusal may cite
  figures the data holds, so the judge decides; the reference answers say
  what is required and what is allowed; each question carries an example
  refusal that must pass and an example with a made-up figure that must
  fail, and `judge_sanity` runs them before any answer is scored.
- **Status.** Fixed. The judge passes 6 of 6 example refusals and fails 6
  of 6 made-up figures; the stored answers of both runs score 6 of 6.
- **Evidence.** `eval/neg_v1_run1_summary.md` and `eval/neg_v2_run1_summary.md`
  (the first scoring, kept); `tests/test_eval.py::test_judge_sanity_covers_a_decline_question_that_carries_example_answers`.

### DL-24. The rubric judge called arithmetic a causal claim

- **Symptom.** Under the first rubric `no_causal` failed on four reports
  for a sentence that states arithmetic: "...cutting debt to equity from
  1.69 to 1.23" (`final-v1-c`), "total debt fell to $90.7 billion and debt
  to equity dropped to 1.23 from 1.69" (`neg-v1-aapl`), "capital
  expenditure rose to $115.9 billion ..., so free cash flow slipped"
  (`dev03-v2-msft`), "which is why its free cash flow of $67.0 billion was
  the smallest of the three" (`abl-v2-oldloop-raised`). Each says how a
  ratio or a difference moved with its parts.
- **Root cause.** The criterion said "claims no cause that the filings do
  not state" and gave one passing example. The judge read any "X fell and Y
  dropped" as a claim of cause.
- **Fix.** Rubric version 2 (D41) names arithmetic between reported figures
  as passing. All runs were judged again; the earlier verdicts are kept in
  `rubric.json`.
- **Status.** Fixed for these sentences. The judge remains noisy on this
  criterion: between the versions its verdict changed on 7 of 14 reports,
  five from fail to pass and two from pass to fail, one of the two for a
  comparison that claims no cause (`abl-v1-fork`). No conclusion in the
  documents rests on a single `no_causal` verdict.
- **Evidence.** `runs/*/rubric.json` against `runs/*/rubric_r2.json`;
  `runs/dev02-v1/rubric_self_check_r2.json`;
  `tests/test_deep_eval.py::test_a_report_with_share_prices_is_judged_on_its_price_section_and_on_other_limits`.

### DL-25. No v1 report mentions Microsoft's August 2024 segment change

- **Symptom.** The judge failed `limitations` on `final-v1-a` and
  `final-v1-b`: the limits section speaks of differences between the three
  companies' segments, not of a change over time. Reading the three v1
  reports shows more: none of them mentions that Microsoft changed its
  segment composition in August 2024, which its FY2025 10-K describes.
  `final-v1-c` passed because it names another change (the wording of
  Alphabet's Other Bets revenue).
- **Root cause.** On v1 nothing tells the agents about that change. The
  prompt asks in general for "changes in segment definitions that limit
  comparison across years", the reader's five topics do not include segment
  reporting changes, and the v1 database holds both years on the current
  composition, so no figure looks odd.
- **Fix.** None on v1: its prompts are the configuration of the three
  stability runs and of the ablations, and a test pins their hash. On v2 the
  scope is read from the database, which has both compositions, so the
  prompts name the change and both v2 reports state it (D33).
- **Status.** Open on v1, documented. It is the clearest example in this
  project of a fault that the deterministic checks cannot find (every figure
  and quotation in those reports is right) and that the judge found only by
  the neighbouring symptom.
- **Evidence.** `runs/final-v1-a/rubric_r2.json`, `runs/final-v1-b/rubric_r2.json`;
  `grep -n -i "segment" runs/final-v1-*/report.md`.

### DL-26. An older v2 report would have been asked for a share-price section

- **Symptom.** Found before it happened, while adding prices: the checks
  rebuilt a run's scope from today's database. After the v2 database gained
  the price tables, `runs/final-v2-1c` would have been reported with two
  missing tables and a missing section.
- **Root cause.** The scope was reconstructed in four places from
  `run.json` plus the current data, and `run.json` did not say whether the
  run had prices.
- **Fix.** D43: `run.json` records `share_prices`; `prompts.scope_of_run`
  is the only reconstruction; a run without the record has no prices.
- **Status.** Fixed. The eight earlier runs give exactly the stored results
  for recomputed cells and gold facts.
- **Evidence.** `tests/test_deep_market.py::test_a_run_is_checked_with_the_scope_it_was_written_under`;
  `tests/test_deep_truth.py::test_a_report_without_the_share_price_tables_is_told_their_shape_and_never_a_value`.

### DL-27. The rebuild test of the v2 database failed after the price tables were merged

- **Symptom.** `tests/test_data_v2.py::test_database_rebuilds_from_the_tracked_extracts_without_network`
  failed: the committed database had five objects more than a rebuild.
- **Root cause.** The test rebuilds the database with `create_db` alone and
  compares it with the file in the repository. Adding the price tables is a
  second step (`add_market_data`), which the test did not run.
- **Fix.** The test runs both steps, the list of expected objects has the
  five market objects, and a new test compares the market objects of the v2
  database with those of the standalone build (`data/v2/market.db`). The
  manifest lists them too.
- **Status.** Fixed. `tests/test_data_v2.py` and `tests/test_market_v2.py`:
  84 passed.

### DL-28. The grounding heuristic flagged "SPY" and "QQQ"

- **Symptom.** `eval/price_v2_summary.md` and `eval/neg_v2_final_summary.md`
  list runs "with terms found in no source": `spy`, `qqq`.
- **Root cause.** `known_text` (the take-home's heuristic for names the
  sources never mention) reads company, segment and region names from the
  database, not the tickers of the price tables.
- **Fix.** It also reads `prices_daily.ticker` when the table exists.
- **Status.** Fixed for later runs. The two result files keep the flags
  they were written with; no score depends on them.
- **Evidence.** `tests/test_eval.py::test_known_text_reads_chunks_and_database_names`.

### DL-29. Share prices printed in the filings' tables are garbled in the extracted text

- **Symptom.** While looking for the companies' own total-return tables:
  in the table rows of the extracted text, the repurchase table of Apple's
  FY2026 10-K reads "31745 ." for an average price of $317.45, and
  Alphabet's FY2025 10-K reads "$ 25320 ." for $253.20 and "$ 69503 ," for
  $69,503 million.
- **Root cause.** The PDF text layer positions the decimal point or comma
  as a separate glyph in these tables; the table rendering of the take-home
  (`label | value | value` rows) joins the digits and leaves the mark
  behind. The running text of the same page, which the chunk also holds,
  has the figure intact ("$ 317.45").
- **Fix.** None. The reports take share prices from the price tables of the
  database, never from filing text, and the prompts say that a filing prints
  no price series.
- **Status.** Open, documented. An answer about an average repurchase price
  can quote the garbled row.

### DL-30. Without subagents, the first v2 draft cited every table row without brackets

- **Symptom.** `abl-v2-prices-single`: the check after the first
  `write_file` reported 910 problems, "no evidence id after this figure",
  for rows such as `| FY2019 | 260.2 | ... | E001 |`.
- **Root cause.** The agent wrote ids as `E001` where the format is
  `[E001]`. In the multi-agent modes the tables arrive from the analyst
  with bracketed ids and the lead copies them.
- **What happened next.** The agent corrected one row with
  `revise_report`, saw the count fall to 906, wrote "The bracketed evidence
  ids work. I'll rewrite the file with bracketed ids in every table", and
  rewrote the report: clean.
- **Status.** No change made. It is recorded as the case in which the
  check in the loop decided the outcome: the first draft's numbers were
  right and unverifiable.
- **Evidence.** `runs/abl-v2-prices-single/run.json` (`check_report_calls`),
  `runs/abl-v2-prices-single/transcripts/lead.json`.

### DL-31. The factor of a formula was checked as a figure

- **Symptom.** `final-v2-prices-b`, first draft: "the cited evidence neither
  contains this figure nor produces it", figure "100 x", in the sentence
  "Total return = 100 x (adjusted close at year end / ...)".
- **Root cause.** The number pattern of the checks reads "100 x" as a
  multiple, like "8.33x".
- **Fix.** A mask for `100 x (`: the factor of a percentage formula is not a
  figure from the data. "100x" as a multiple is still checked.
- **Status.** Fixed. The counts of the Deep Agent's stored runs are
  unchanged (their final reports no longer held the sentence). The row of
  `abl-v1-oldloop` was then still read from its `run.json`; computed again
  (D46) it counts 407 of 408 figures instead of 413 of 414, six formula
  factors fewer.
- **Evidence.** `tests/test_deep_checks.py::test_the_factor_of_a_formula_is_not_a_figure_to_check`.

### DL-32. Two runs were stamped "uncommitted changes" for a file they never imported

- **Symptom.** `runs/final-v2-prices-a/run.json` and `-b`:
  `"git_dirty_app": true`, although both were started from a clean tree at
  commit `1a4eb0d`.
- **Root cause.** The stamp (`code_version`) was taken when `run.json` is
  written, at the end. While the two runs were in flight, `app/eval.py` was
  edited (DL-28). The report run does not import that module.
- **Fix.** The stamp is taken when the run starts.
- **Status.** Fixed for later runs. For these two, the configuration is
  identified by the prompt hash (`2a704157a04667a4`, the same in both) and
  the code by commit `1a4eb0d`; the modules a report run loads were not
  touched between its start and its end. `dev04-v2`, `final-v2-1` and
  `final-v2-1c` carry the flag for the opposite reason: they were run
  during Phase 3, before that phase's commit.

### DL-33. A v2 answer spoke of "the ten 10-K filings"

- **Symptom.** `eval/neg_v2_run1_results.json`, question n_001: "...the ten
  10-K filings I can search". The v2 corpus has eleven, and the system
  prompt says "the eleven 10-K filings".
- **Root cause.** The model's, in one answer of the first v2 run. It did
  not recur in the three later runs of that question.
- **Fix.** None.
- **Status.** Open, observed once. The refusal itself was correct.
- **Evidence.** `eval/neg_v2_run1_results.json`; the phrase is not in
  `eval/neg_v2_final_results.json` (three runs per question).

### DL-34. A quotation in the report to read says "gemini": copied from the hint of a rejected check

- **Symptom.** `runs/final-v2-prices-b/report.md` and
  `runs/final-v1-a/report.md` quote Alphabet's FY2025 10-K, page 5, as
  "products - including seven with two billion users - use our gemini
  models." The filing prints "Today, all 15 of our half-billion-user
  products — including seven with two billion users — use our Gemini
  models." Both reports count the quotation as verbatim. Found while the
  Chinese version of the report was read against the original.
- **Root cause.** Three steps, the same in both runs.
  1. The extracted text breaks the compound word at a line end
     ("half-billion-" and "user" on two lines), so the reader's correct
     quotation was rejected as not verbatim.
  2. The rejection carries a hint, the longest run of the quotation's
     words found on the page, and the reader's prompt says to quote
     exactly that run. The hint was built from the normalised words:
     lower case, plain hyphens.
  3. The check ignores letter case (the rule of the take-home's
     `check_quotes.py`), so the copy passed.
- **Measured.** A compound word broken at a line end ("cloud-" and
  "based", "full-" and "stack") made correct quotations fail in 14 of the
  17 runs that have the quote tool. 52 of their 3,378 `verify_quote` calls
  were rejected as not verbatim, and 32 of the 52 were correct but for such
  a break. Each cost one more call and often a shorter quotation. One
  "other page" verdict was wrong for the same reason (`final-v2-1c`, E180:
  the passage is on the cited page 6, where "industry-" and "wide" are on
  two lines).
- **Fix.** Two changes.
  1. The hint is given in the filing's own letters (`QuoteIndex._closest`).
  2. The check reads a compound word broken at a line end as one word as
     well (D46). The 32 quotations and the sentence above now verify. All
     twenty runs were evaluated again under new file names: three rows
     change, among them `abl-v1-oldloop-raised` from 64 to 65 of 70
     quotations and `abl-v2-oldloop-raised` from 63 to 64 of 73.
- **Status.** Fixed, with one thing open: the check still ignores letter
  case. Of the 1,101 quotations of the stored reports that are in their
  filing, this one differs from it in letter case, in these two reports,
  which stay as they were written.
- **Evidence.** `runs/final-v2-prices-b/evidence.jsonl`: E402 (rejected,
  with the hint) and E499 (the hint, accepted);
  `runs/final-v1-a/evidence.jsonl`: E056 and E183;
  `tests/test_deep_tools.py::test_reworded_quote_is_rejected_with_the_closest_run`,
  `::test_a_compound_word_broken_at_a_line_end_is_read_as_the_filing_prints_it`,
  `::test_the_sentence_that_was_rejected_in_two_runs_is_verbatim_on_its_page`
  and the three tests between them; `eval/deep_agent_runs_r2_q2.md` against
  `eval/deep_agent_runs_r2.md`.

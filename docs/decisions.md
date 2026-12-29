# Decision log

Working notes that feed the report's "trade-offs" and "future improvements"
sections. One entry per decision: what was chosen, what was rejected, why, what
it costs, and the evidence a reviewer can check. The "report sentence" is a
draft of the one or two sentences the 1–2 page report will carry.

Reconciled with the shipped code (tag `v1.0-submission`, commit 49d3a11) on
2026-11-09; tag `v1.1-submission` adds this log, the report and the
comparison results without touching the code. Numbers come from `data/index/`, `eval/dev_results.json`,
`eval/extra_results.json` and the two ablation files unless an entry says
otherwise. The report, `docs/report.md`, was written from this log the same
day. The agent-model comparison in D16 and the quotation check in D15 were run
after the code freeze and are the only results here that postdate the tag.

Framing for the trade-off section: where no hard constraint exists, pick the
simplest approximation that can be calibrated, and spend the complexity budget
where the constraints are hard. In this project the hard constraints are the
read-only SQL policy, the rule that a chunk never crosses a 10-K section, and
the rule that every fact in an answer comes from a tool result. The token
count of a chunk is not one.

Future-improvement items are held to a different bar: each must name an
observed result from evaluation, the change, and the metric it should move.
Design niceties without an observed failure belong here, not there.

How the report uses these entries (about 1,000 words and two tables):
structure from D8, D9 and D12; SQL from D17; filings retrieval in pipeline
order, extract (D2, D3, D4), chunk (D1), index (D5, D7), search (D6);
evaluation from D14, with D10 and D15 as the observed-failure stories.
Trade-off rows: D15, D16, D13, D6; D8, D17 and D5 are told in the text or
left to this log for want of space. "Two things I got wrong" comes from D16
and D1. Improvements: only the items under "Improvement candidates". Test
names are for our own traceability, not for the report.

## D1. Chunk length by an assumed character ratio, not a tokenizer

- **Chosen.** Chunk sizes are stated in tokens (target 800, overlap 100) but
  enforced in characters through one constant, `CHARS_PER_TOKEN = 5.7`, in
  `app/tools/pdf_tool.py`. The chunker loads no tokenizer. The ratio is part of
  the index signature in `meta.json`, so changing it invalidates and rebuilds
  the index.
- **Rejected.** Exact token counting with the embedding model's tokenizer
  (a Hugging Face download at runtime, or counting through API usage fields)
  plus a budget-aware cut search.
- **Why.** Nothing hard is near the limit. Every chunk is at most 4,560
  characters (the built index's longest is 4,558), far below the embedding
  model's context window. Chunk size here is a retrieval-quality and cost
  knob, not a limit.
- **Cost, and what the logs showed.** The ratio is too high for this
  tokenizer. Logged prompt tokens of the final evaluation imply about 1,270
  tokens per excerpt of risk-factor prose (q_006: 12.5k to 12.7k tokens for
  ten excerpts) and about 1,750 per excerpt of financial-statement pages
  (x_011: 8.7k for five), against the nominal 800. That is roughly 3.4 and
  2.5 characters per token as serialised in the tool message, not 5.7.
  Nothing breaks, but a five-excerpt search costs 6k to 9k prompt tokens, and
  prompt tokens are 93% of all tokens in the dev round (445k of 478k). There
  is also no drop-in seam for a real tokenizer: the cut search works on
  character offsets.
- **Evidence.** `eval/dev_results.json` and `eval/extra_results.json`: prompt
  tokens of two-call runs minus two base prompts of about 2.8k tokens each.
  The figure includes JSON escaping and each hit's metadata, so it is the cost
  the agent pays, not a pure tokenizer ratio. A probe against the embeddings
  endpoint on 2026-11-06 gave 2.3 characters per token for a table row plus
  one sentence. The code comment "measured on 10-K text with the Qwen3
  tokenizer" has no recorded measurement behind it. Decided on 2026-11-09:
  the code and the README keep the label, and the report states this estimate
  and how it was made.
- **Report sentence (draft).** Chunks are capped at 4,560 characters and cut
  at paragraph boundaries inside one section. The code sizes them with an
  assumed characters-per-token ratio instead of a tokenizer; the evaluation
  logs show the assumption was optimistic (an excerpt costs about 1,300
  tokens of prose or 1,750 of table text, not the nominal 800). No limit is
  near, so nothing breaks, but excerpt size turns out to be the main cost
  lever.

## D2. Boilerplate removal by repetition, with a letters-only guard

- **Chosen.** A line is boilerplate when its key (the line with a trailing page
  number or item code stripped) appears on at least 30% of a filing's pages
  and on at least two pages, and the key contains a letter. Keys without
  letters never qualify. A bold `Item N` header is recognised before the
  boilerplate test runs, so a running header can never swallow a real section
  header.
- **Rejected.** Per-filer header and footer patterns (a regex per company),
  and position-based removal (anything in the top or bottom margin).
- **Why.** One rule covers all three filers without per-filer code: it removes
  `Apple Inc. | 2025 Form 10-K |`, `Alphabet Inc.`, `Table of Contents`, and
  Microsoft's `PART I` / `PART II` / `Item 7` running headers (the item code is
  stripped, so every `Item N` running header shares the key `Item`).
- **Cost.** The first version also deleted the year headers of every financial
  table: `2025` and `2024` repeat on about a third of the pages, as often as
  the footers. Without them no table says which column is which year. The
  letters-only guard fixed it. Residual risk: a recurring letter-bearing line
  that is not boilerplate (a repeated table caption) would be removed; none
  observed on the six filings.
- **Evidence.** Tests pin the Apple segment table on page 24 of the FY2025
  filing and the Alphabet revenue table on page 36 keeping their `2025` /
  `2024` lines, the Microsoft running headers being detected, no four-digit
  line ever being boilerplate, and no chunk containing the Apple footer or
  `Table of Contents` (`test_boilerplate_lines_are_the_running_headers_and_footers`,
  `test_table_year_headers_survive_boilerplate_removal`,
  `test_chunks_contain_no_boilerplate`).
- **Report sentence (draft).** Running headers and footers are detected by
  repetition (a line on at least 30% of a filing's pages, page numbers and
  item codes stripped) rather than by per-filer patterns. The first version
  also deleted the year headers of every financial table, which repeat just as
  often; lines without letters are now exempt, and tests pin the year rows of
  the Apple segment table and the Alphabet revenue table.

## D3. Tables re-rendered as `label | value | value` rows

- **Chosen.** Each page's tables are re-extracted with pymupdf `find_tables`
  and appended to the page as one `label | value | value` line per row. Cells
  with letters (row labels, column headers) are re-read from their cell box
  using the page's word coordinates, because the extractor squashes spaces
  (`YouTubeads`). Numbers with displaced separators or newlines are
  normalised (`36147 ,` to `36,147`, `(11596) ,` to `(11,596)`); plain
  integers such as year headers are left alone; a lone `%` cell is glued to
  the number before it; `$` cells are dropped. The narrative text, including
  the header row, stays on the page so the model can read the column order.
- **Rejected.** Narrative text only (the text layer separates a row's label
  from its numbers, so BM25 cannot match "YouTube ads 40,367"); a dedicated
  table-extraction model or service; skipping tables because the database has
  the numbers (it does not have all of them).
- **Why.** Some figures exist only in the filings. YouTube advertising revenue
  (q_017) is not in `financials.db`; the row `YouTube ads | 36,147 | 40,367`
  on page 36 of Alphabet's FY2025 filing is the evidence, and it is matchable
  only when label and numbers sit on one line.
- **Cost.** `find_tables` is the slow step of extraction (about two minutes for the six filings; the test suite caches
  extracted pages per session, which cut its run from 4:52 to 2:57). Year order differs by
  filer (Alphabet oldest first, Apple and Microsoft newest first), so the
  model must read the header row rather than assume an order. A naive number
  cleaner turns the column header `2025` into `2,025`; the test on Microsoft's
  page 37 exists because that happened. Table detection depends on pymupdf's
  heuristics and is verified only on the pages the tests name.
- **Evidence.** Rows asserted on the real filings: `YouTube ads | 36,147 |
  40,367` and `Google subscriptions, platforms, and devices |` (Alphabet
  FY2025 page 36), `Other Americas (1) |` (page 37), `Greater China | 64,377
  | (4)% | 66,952` and `Wearables, Home and Accessories |` (Apple FY2025 page
  24), `| 2025 | 2024 | Percentage Change` with no `2,025` (Microsoft FY2025
  page 37); eleven cell-cleaning cases; the YouTube query returning that row
  as the top hit with the offline fake embedder and, opt-in, with real
  embeddings (`test_tables_are_rendered_as_rows_with_labels_and_numbers`,
  `test_clean_cell_fixes_displaced_commas_but_leaves_years`,
  `test_q017_youtube_ads_is_the_top_hit`,
  `test_integration_q017_with_real_embeddings`). 247 of the 639 chunks
  contain table rows.
- **Report sentence (draft).** Tables are re-extracted with pymupdf and
  appended as `label | value | value` rows, because the text layer separates
  labels from numbers. The extractor squashes label spaces and displaces
  thousands separators, so labels are re-read from their cell boxes and
  numbers reformatted, with plain integers left alone so a column header 2025
  never becomes "2,025". The row `YouTube ads | 36,147 | 40,367` is what lets
  lexical search answer the YouTube question, a figure the database does not
  hold.

## D4. Section boundaries from bold `Item N` headers only

- **Chosen.** A line matching `Item <code>` whose first non-empty span is bold
  starts a section. The same bold test drives contents-page detection (a page
  with five or more non-bold `Item` lines), section starts and extraction. A
  contents page keeps only the text from its first bold header onward. Chunks
  never cross a section. The search filter exposes Items 1, 1A, 7, 7A and 8;
  other codes keep their own label so nothing is lost.
- **Rejected.** Skipping contents pages entirely (Apple's and Microsoft's
  FY2024 filings print the bold Item 1 header at the foot of the contents
  page, so that text would be lost); matching `Item N` without font
  information (contents entries, running headers and cross-references all
  match); relying on PDF bookmarks (not used; the PDFs are rendered by the
  provided scripts).
- **Why.** Filtering before scoring needs a reliable section label. The two
  fiscal years' filings read nearly identically, and the same keywords occur
  in Risk Factors (1A) and MD&A (7); the section is what tells "what could go
  wrong" from "what changed and why".
- **Cost.** The rule depends on font flags in these rendered PDFs; a filer
  whose headers are not bold would collapse into `other`. Verified on three
  filers and two years only. Items outside the filter enum are indexed but not
  filterable: Item 15 (exhibit index) contributes 44 chunks and `other` 13.
- **Evidence.** Start pages of Items 1, 1A, 1B, 7, 7A and 8 are asserted for
  all six filings, 36 boundaries read off the PDFs by hand: Apple FY2025 4 /
  7 / 19 / 22 / 28 / 29, Apple FY2024 3 / 7 / 19 / 23 / 29 / 29, Alphabet
  FY2025 4 / 9 / 26 / 29 / 44 / 46, Alphabet FY2024 5 / 12 / 28 / 32 / 48 /
  51, Microsoft FY2025 3 / 16 / 29 / 33 / 47 / 47, Microsoft FY2024 3 / 20 /
  35 / 39 / 54 / 55. Also: the contents page is never a section start;
  Microsoft FY2025 page 47 carries both the 7A and 8 headers and yields two
  segments; chunks open with the header line of their section
  (`test_section_starts_come_from_bold_headers_only`,
  `test_toc_pages_are_recognised`,
  `test_toc_page_keeps_text_after_its_first_bold_header`,
  `test_section_header_opens_a_new_segment`,
  `test_chunks_start_at_section_headers`, `test_section_filter_is_exact`).
- **Report sentence (draft).** Section boundaries come from bold "Item N"
  headers only; contents entries, running headers and cross-references are
  never bold in any of the three filers. Start pages of Items 1, 1A, 1B, 7, 7A
  and 8 are asserted for all six filings (36 boundaries), including the two
  FY2024 filings whose Item 1 starts at the foot of the contents page. Chunks
  never cross a section, so the section filter is exact.

## D5. Prebuilt index shipped, validated by content hash and checksums

- **Chosen.** `data/index/` ships with the submission: `chunks.jsonl` (2.5
  MB), `embeddings.npy` (5.2 MB, 639 × 4096 float16) and `meta.json` (index
  version 3). The index is reused only when the embedding model, the chunk
  parameters, and every PDF's size and SHA-256 match, and when the index
  files pass their own checksums. Anything else is rebuilt automatically and
  the reason is logged (INFO when absent or stale, WARNING when damaged). A
  build writes to a temporary directory and publishes metadata last. A
  rebuild whose chunk texts and model are unchanged reuses the stored
  embeddings. `python -m app.tools.pdf_tool --build` builds or verifies it.
- **Rejected.** Rebuilding on the reviewer's machine (about two minutes of
  PDF extraction plus three embedding requests before the first question, and
  a different index from the one the dev answers came from); staleness by
  file mtime (a git checkout or an unzip gives every PDF a new mtime, so the
  shipped index would always miss); no validation (a damaged or mismatched
  index would silently return wrong chunks).
- **Why.** The reviewer searches exactly the index the development answers
  were produced with, with no first-run delay and no API spend. A corrupt or
  stale copy fails loudly into a rebuild rather than quietly into bad results.
- **Cost.** About 7.7 MB in the repository. Every change to the chunk
  parameters or the model invalidates the index, which must then be rebuilt
  and re-committed. Validation hashes about 7 MB of PDFs at process start
  (cached per process by path, size and mtime).
- **Evidence.** Touching a PDF's mtime keeps the cache hit; appending one
  byte, changing the model name, or corrupting `embeddings.npy` forces a
  rebuild; a process embeds documents once and then one query per search
  (`test_load_index_roundtrip_and_meta_validation`,
  `test_small_index_rejects_corrupt_cache_and_rebuilds`,
  `test_index_files_dtype_and_normalisation`,
  `test_run_search_loads_builds_and_reuses_memory_cache`). The page-marker
  change (index version 3) rebuilt the index without one embedding request.
  The submission zip was checked from a clean extraction on 2026-11-09:
  setup, 206 offline tests, server start, one JSON and one SSE question, with
  the shipped index reused.
- **Report sentence (draft).** The index (639 chunks, 5.2 MB of float16
  embeddings) ships with the submission. It is reused only when the embedding
  model, the chunk parameters and the PDFs' content hashes match and its own
  files pass their checksums, so an unzipped copy answers its first question
  without embedding anything, while a stale or damaged index is rebuilt
  automatically with the reason logged.

## D6. Hybrid retrieval: filters first, reciprocal rank fusion, five excerpts, no reranker

- **Chosen.** Candidates are the chunks matching every given filter (company,
  fiscal year, section). Cosine similarity uses qwen3-embedding-8b vectors,
  with the query embedded behind an instruction prefix and documents embedded
  bare. BM25 (rank_bm25, lowercase alphanumeric tokens, digits kept) runs over
  the same candidates. The top 20 from each list are fused by reciprocal rank
  fusion, 2/(60 + rank) for the vector list and 1/(60 + rank) for the lexical
  list. A chunk whose BM25 score is zero gets no lexical rank credit. Five
  excerpts are returned by default (the model may ask for up to ten), each
  with `[p. N]` page markers. A reranker hook exists and is off. Bad
  arguments return `rejected: ...`; any other failure returns `search failed:
  ...`; the tool never raises.
- **Rejected.** Vector only (misses exact labels and numbers); BM25 only
  (misses paraphrase, such as "supply chain risk" against "single-source
  suppliers"); score-level fusion (cosine and BM25 scales are not comparable);
  filtering after retrieval (the other fiscal year's near-identical text takes
  the slots); a cross-encoder reranker (one more model call per search, no
  observed need on the dev set); three excerpts per search (ablation below).
- **Why.** Numbers and segment names are lexical, narrative questions are
  semantic, and rank fusion needs no score calibration. The weights 2:1,
  k = 60 and 20 candidates per list are defaults; no tuning run exists.
- **Cost.** One embedding request per search, and 6k to 9k prompt tokens for
  the five excerpts (D1). BM25 scores every candidate, so without the
  zero-score exclusion a query with no term overlap would hand lexical credit
  to arbitrary chunks in index order; with it, such a query is vector-only.
- **Evidence.** Final evaluation: a filing hit on the hand-labelled pages in
  15 of 15 dev runs and 15 of 15 extra runs. A group of expected pages counts
  as hit when any of its alternatives is reached, so the metric does not prove
  that every needed passage was read: x_010 passes retrieval and fails the
  answer. Ablation with a default of three excerpts, on an earlier prompt,
  five filing questions × 3 runs: 11/15 against 12/15, retrieval 14/15
  against 15/15, mean tokens 27,526 against 26,922. Fewer excerpts saved no
  tokens, because the model searched again, and lost a fact (GitHub in the
  Intelligent Cloud definition). Unit tests: with no query term present, hits
  are ordered by cosine alone and score exactly 2/61, 2/62, 2/63; filters
  hold before ranking; the section filter is exact; the reranker is off by
  default and honoured when given.
- **Report sentence (draft).** Retrieval filters by company, fiscal year and
  section before scoring, then fuses cosine and BM25 ranks with reciprocal
  rank fusion (weights 2:1, k = 60, untuned); chunks with a BM25 score of
  zero earn no lexical credit. Five excerpts per search is the default: with
  three, the model searched again, tokens per question did not fall (27.5k
  against 26.9k) and one definition lost a fact.

## D7. Numbers from the shipped index (version 3)

- 639 chunks: Apple FY2024 78, FY2025 80; Alphabet FY2024 119, FY2025 123;
  Microsoft FY2024 126, FY2025 113.
- By section: Item 8 200, Item 1A 132, Item 7 72, Item 1 57, Item 15 44,
  `other` 13, Items 1C and 7A 10 each, Items 5 and 9A 8 each, Item 3 7, and
  6 each (one stub per filing) for Items 1B, 2, 4, 6, 9, 9B, 9C, 10 to 14
  and 16.
- Chunk length in characters: minimum 18, median 4,192, 95th percentile 4,545,
  maximum 4,558, mean 3,578; 2.29 million characters in all. 247 chunks
  contain table rows; 504 span a page boundary.
- As the chat model counts them, an excerpt costs about 1,270 tokens (prose)
  to 1,750 tokens (financial-statement pages); see D1.
- Files: `chunks.jsonl` 2.5 MB, `embeddings.npy` 5.2 MB (4096-dim float16),
  `meta.json` 1.4 KB. Building takes about two minutes of extraction and
  three embedding requests (256 inputs per request).
- **Report sentence (draft).** The six filings yield 639 chunks of at most
  4,560 characters; Item 8 holds 200 of them and Item 1A 132, which is why
  the section filter exists.

## D8. Agent loop: one tool-calling loop, `tool_choice="auto"`, eight model calls, forced finish

- **Chosen.** (`app/agent.py`) A single loop over chat completions with both
  tools offered and `tool_choice="auto"`, at most eight model calls. Past the
  cap or the 120-second budget, one more call with `tool_choice="none"` and a
  note makes the model answer from the evidence it has and state what could
  not be determined. A reply with no tool call before any tool has run is
  asked again once with `tool_choice="required"`. An empty reply is asked
  again once. Several tool calls in one message are executed in order and
  answered one by one under their `tool_call_id`. Text that accompanies tool
  calls is a progress note, never the answer. The loop never raises: every
  failure ends in a result with `stop_reason` "error" and a one-line answer.
- **Rejected.** A planner/executor split or a fixed router: both add a model
  call or a classifier to maintain, and the mixed questions need re-planning
  after the SQL result anyway. `required` as the default: in the probes it
  made the model run an extra filings search to "confirm" a number the
  database had already returned.
- **Why.** The simplest shape that handles one to N steps; evidence
  accumulates in the message history; the cap plus the forced finish bound
  latency and guarantee an answer with a stated gap instead of a timeout.
- **Cost.** Latency grows with model calls. The zero-call retry forces a tool
  call on a question that needs none. Routing quality is prompt quality (D9).
- **Evidence.** Final evaluation, 63 runs (dev 30, extra 33): every run ended
  with `stop_reason` "answer"; no forced finish, no error, no truncated
  answer. Dev mean 2.4 model calls and 2.2 tool calls per question. SQL-only
  questions take two model calls, about 2 s and 6k tokens; the heaviest
  (q_025) takes two to four calls, 12.6 to 15.9 s and 20k to 45k tokens.
  Routing covered the key's required sources in 30 of 30 and 33 of 33 runs.
  The forced finish did fire once outside the final runs: with thinking off,
  one q_025 run made nine model calls and 163k prompt tokens before the cap
  ended it (D13). `tests/test_agent.py` drives the loop with a scripted model
  and never touches the network.
- **Report sentence (draft).** The agent is one tool-calling loop over the
  Fireworks chat API with both tools offered and `tool_choice` auto, capped
  at eight model calls and 120 seconds; past either limit a final tool-free
  call answers from the evidence gathered and states what is missing. In the
  final evaluation all 63 runs finished on their own, in 2.4 model calls on
  average. Forcing a tool call on every turn was tried and dropped: it made
  the model re-check database figures in the filings.

## D9. Prompt-driven routing: six rules; schema and section guide stay in the tool descriptions

- **Chosen.** The system prompt states the data boundary (three companies;
  FY2023 to FY2025 in SQLite; FY2024 and FY2025 filings; fiscal years ending
  in September, June and December) and six rules: (1) every number, name,
  product, quotation and explanation must come from a tool result in the
  conversation; (2) amounts, ratios, growth rates, rankings and breakdowns go
  through SQL, including arithmetic on figures taken from a filing through a
  SELECT over literals, while explanations, risks, strategy, definitions and
  figures the database lacks go through the filings; (3) stop when the
  evidence answers the question, with no cross-checking and no unasked
  context; (4) say plainly what the data cannot answer; (5) one thing per
  call, never repeat a call; (6) for theme questions, gather what the filing
  states in Items 1 and 7 before reporting that it lacks a statement. Answer
  format: billions with one decimal plus the fiscal year, percentages with
  one decimal, ratios with two, a formula for anything computed, a citation
  by table or by filing and page. The schema document with the dataset notes
  stays inside `run_sql`'s description and the section guide inside
  `search_filings`'s.
- **Rejected.** A separate routing classifier; moving the schema into the
  system prompt (same tokens, but tool-scoped text is read when the tool is
  considered and keeps the system prompt about behaviour); few-shot
  trajectories (long, and a risk of echoing dev answers).
- **Why.** "Decide when to query SQLite versus the filings" is an explicit
  assignment criterion; a prompt rule is inspectable and cheap to change.
- **Cost.** Every model call carries the system prompt and both tool
  descriptions, about 2.8k prompt tokens (an upper bound read off two-call
  SQL runs). Rule wording is empirical (D10, D15). Rule 6 names Items 1 and
  7 only, which is where x_010 falls short: its definition sits in an Item 8
  note.
- **Evidence.** Routing 30/30 (dev) and 33/33 (extra) against the key's
  `required_modalities`; a figure found only in a filing plus arithmetic on
  it (x_007) 3/3; out-of-scope and out-of-range questions (x_001 to x_003)
  9/9.
- **Report sentence (draft).** Routing is prompt-driven: the system prompt
  fixes the data boundary and six rules, chiefly that every figure and fact
  must come from a tool result, that numbers and arithmetic go through SQL
  (including arithmetic on figures read from a filing) and narrative through
  the filings, and that the search stops when the evidence suffices. Table
  semantics live in the SQL tool's description and the section guide in the
  search tool's. The tools used covered the answer key's required sources in
  all 63 final runs.

## D10. Stop and length rules against over-eager behaviour

- **Chosen.** Rule 3 ("stop as soon as the evidence answers the question; do
  not verify a database figure against the filing; do not add context, trends
  or commentary the question did not ask for") and a format rule ("direct
  questions: one to three sentences; multi-part or comparison questions: a
  short list or table, no headings and no closing summary").
- **Rejected.** A step cap alone (bounds cost, not verbosity);
  post-processing that trims answers (hides the behaviour instead of fixing
  it).
- **Why.** Under the first prompt the model, given a SQL result, went on to
  confirm it in the filings and to compute an unasked year-over-year change.
  Unasked work costs steps and invites errors unrelated to the question; the
  assignment prefers concise, well-supported answers.
- **Cost.** A stop rule can be over-applied, with the model skipping a step
  it needed. The two-tool dev questions show no sign of it (q_012 and q_014
  pass 6 of 6 runs; q_025's one failure is a reference-wording issue, D15).
- **Evidence.** Lookups comply: q_001, q_008, q_011 and q_018 answer in two
  model calls and 22 to 45 words. Narrative and synthesis answers do not:
  q_006 runs 579 to 641 words for a reference of under 50; q_014 347 to 406,
  q_017 274 to 353, q_025 328 to 440. q_014, q_017, q_022 and q_025 open
  blocks with bold sub-headings although the rule says "no headings". q_012,
  q_017 and q_025 still add context nobody asked for (the only declining
  segment; YouTube's share of Services; combined two-year growth). The step
  count of q_001 under the first prompt was not recorded, so there is no
  before-and-after number for the stop rule. Length is not specific to the
  shipped model: glm-5p3-flash wrote 557 to 666 words on q_006 (D16).
- **Report sentence (draft).** The first prompt produced over-eager
  trajectories: after a SQL result the model re-confirmed it in the filings
  and computed unasked growth rates. A stop rule fixed the trajectories
  (lookups now take two model calls and 22 to 45 words). Length on narrative
  questions is still the weakest point: the supply-chain answer runs about
  600 words where the reference has under 50, and synthesis answers keep
  bold sub-headings the format rule forbids.

## D11. Guards and budgets: duplicate-call guard, errors as messages, retries, time and token limits

- **Chosen.** A tool call identical to an earlier executed one (same tool,
  same arguments, ignoring `purpose`) is not executed; the model gets
  "duplicate call: identical arguments already ran at step N; reuse that
  result". Tools never raise. Arguments that are not a JSON object, or an
  unknown tool name, go back as a tool message. The Fireworks adapter retries
  429, 5xx, connection and timeout errors twice with exponential backoff
  (2 s, then 4 s), with SDK retries off and a 60-second timeout per request.
  A question has a 120-second budget. `max_tokens` is 4,096 per completion
  (q_025's final answer used 1,460); a final answer cut at the limit is
  returned with `truncated` set.
- **Rejected.** Executing duplicates (a wasted step and query); raising on
  tool errors (ends the question on a recoverable mistake); no time budget
  (an ad hoc question must come back).
- **Why.** Observed in a probe on q_022: step 3 re-sent step 2's SQL
  verbatim. The guard costs nothing and turns a wasted step into a nudge.
- **Cost.** The guard also blocks an identical retry after a transient tool
  error, so the model must rephrase. The time budget can cut a tier-3
  question short, in which case the forced finish answers from partial
  evidence.
- **Evidence.** Final evaluation: 0 errors, 0 truncated answers and 0 forced
  finishes in 63 runs; mean latency 6.0 s (dev) and 4.6 s (extra), maximum
  15.9 s, so the 120-second budget is loose by a factor of seven. Offline
  tests cover backoff, duplicates among parallel calls, bad JSON, unknown
  tools, both budgets and the truncation flag.
- **Report sentence (draft).** Guards keep a question bounded: an identical
  call is not executed twice, tool and argument errors return to the model as
  messages, transport errors are retried twice with backoff, and each
  question has a 120-second budget. None of the limits was reached in the 63
  final runs (maximum 15.9 s).

## D12. Result structure: answer with grouped evidence, steps, usage, elapsed, stop reason

- **Chosen.** `AgentResult` carries question, answer, evidence (sql: purpose,
  statement, columns, rows, truncated, error; filings: purpose, query,
  filters, hits with company, fiscal year, section, pages, text with `[p. N]`
  markers, score), steps (every model call and tool call with timing, finish
  reason and usage), usage (prompt, completion, reasoning and cached tokens,
  model calls), elapsed, stop_reason, error and truncated. `POST /api/chat`
  returns it unchanged as JSON with a top-level `answer`, or as a
  server-sent event stream (`status` per step, `answer` with `{"content"}`,
  `result`, `done`). The answer field is present even when the agent failed.
  The single-page UI streams progress and lists every query with its rows
  and every excerpt.
- **Rejected.** An answer-only API (fails "easy to inspect evidence");
  evidence embedded in the answer text (not parseable).
- **Why.** The assignment asks for grounded answers whose evidence is easy to
  inspect; the same structure feeds the harness (routing from the evidence
  groups, retrieval from the filings hits).
- **Cost.** Response size, since filings hits carry full chunk text.
  Single-turn only: no conversation memory. No request rate limiting.
- **Evidence.** `tests/test_server.py` against a fake agent: JSON fields,
  validation (422), failures still answered, SSE event order, keep-alive,
  health states. The README documents the contract with curl examples; the
  clean-extraction check ran one JSON and one SSE question.
- **Report sentence (draft).** Every answer returns with its evidence: each
  SQL call's purpose, statement, columns and rows; each filings search's
  query, filters and excerpts with page markers; plus the step list, token
  usage, elapsed time and stop reason. The API returns this structure
  unchanged, as JSON or as a server-sent event stream, and the UI renders
  steps as progress and evidence as panels.

## D13. Thinking mode on by default, reasoning not echoed, switchable

- **Chosen.** The chat model's thinking stays on (model default);
  `REASONING_EFFORT=none` switches it off. Reasoning content is logged in the
  step list but not passed back in the history (qwen3p8-max accepts tool
  history without it).
- **Rejected.** Off by default; always on with no switch.
- **Evidence.** Ablation on the prompt of commit 0416bb8, dev set × 3 runs.
  Thinking on: 28/30, mean 5.4 s and 15.4k tokens per question. Off: 27/30,
  3.9 s and 17.7k tokens. Off was not cheaper in tokens, because one q_025
  run without thinking made nine model calls and 163k prompt tokens until the
  step cap stopped it; q_025 went 0/3. On the final runs reasoning is about
  300 tokens per question, 2% of all tokens.
- **Caveat.** One pair of rounds on an earlier prompt. Near-identical prompts
  scored 28 to 30 out of 30 across rounds, so a one-run gap in the pass count
  is inside the noise. The latency gap and the runaway run are the solid
  part. The thinking-on results file for that commit was later overwritten;
  its numbers survive in `eval/dev_no_reasoning_summary.md`.
- **Report sentence (draft).** Thinking mode stays on. On the same prompt it
  cost about 1.5 s per question (5.4 s against 3.9 s) and scored 28/30
  against 27/30; without it one synthesis run looped through nine model calls
  and 163k prompt tokens until the step cap ended it, so thinking-off was not
  cheaper in tokens either (17.7k against 15.4k per question). The pass-count
  gap is within run-to-run noise; the latency gap and the runaway run are
  not.

## D14. Evaluation: three runs, deterministic scorers where the key allows, a cross-family judge that is itself checked

- **Chosen.** `app/eval.py` and `scripts/eval_dev.py`. Each question runs
  three times, because temperature 0 does not make the API deterministic.
  Scoring follows the key's `evaluation` field: `fuzzy_numeric` by a number
  of the reference's kind (percent, money or ratio) within 0.5% or 0.05;
  `exact_match_entity` by the first company named plus the number;
  `llm_judge` by a judge from another model family (`deepseek-v4p1-flash`)
  returning pass or fail with missing facts and contradictions; `declines`
  (extra set) by "no figure for what was asked" plus the judge confirming the
  statement of absence. The judge is checked on the key itself (must pass)
  and on a corrupted copy (directions flipped, numbers doubled, half the
  clauses dropped; must fail). A second judge (`kimi-k3`) measures agreement.
  Every run also records routing against `required_modalities`, retrieval
  against hand-labelled pages, latency, tokens, finish reasons, and
  capitalised terms of the answer found in neither the question nor any
  source.
- **Rejected.** Judge-only scoring (numbers deserve exact checks); a judge
  from the answering model's family (shared blind spots); one run per
  question (a 1-in-3 failure would be invisible); a phrase list for refusals
  (it failed in both directions on real answers).
- **Why.** The assignment ships references and no scorer, and says deciding
  how to measure is part of the task. A reviewer can rerun one command and
  read per-question evidence.
- **Cost.** A dev round is about 480k answering tokens and 450 s, plus judge
  calls; evaluation dominated API spend (about 3.7M answering tokens in the
  heaviest round, part of it reruns caused by wrong references of our own).
  The judge reads the reference, not the filings, so it enforces the
  reference's wording and cannot see errors the reference does not cover.
  The extra questions were written after seeing the dev set and revised after
  a first run: a regression set, not a held-out set. Judge agreement drops
  from 94% on the dev set to 78% on the extra set.
- **Evidence.** Final code, dev: 29/30 runs, 9 of 10 questions passing every
  run; numeric 6/6, entity 6/6, judge 17/18; tiers 9/9, 15/15, 5/6; judge
  sanity 6/6 and 6/6. Extra: 30/33; declines 9/9, numeric 12/12, entity 3/3,
  judge 6/9; sanity 3/3 and 3/3. Across four rounds on near-identical prompts
  the dev score was 29, 29, 30 and 28. The evaluation corrected us twice: one
  extra question expected a refusal for Apple's FY2022 revenue, but the
  FY2024 10-K carries it as a comparative column and the agent was right; the
  same false claim ("FY2023 figures exist only in SQL") sat in the search
  tool's description and was removed.
- **Report sentence (draft).** Each question runs three times and is scored
  by the key's own mode: numbers by tolerance on a value of the right kind,
  entity answers by the first company named plus the number, and the rest by
  a judge from a different model family, which must pass the reference itself
  and fail a corrupted copy before its verdicts count (6/6 and 6/6). A second
  judge agreed on 94% of verdicts. On the final code the dev set scores 29/30
  with routing 30/30 and retrieval 15/15; across four rounds on
  near-identical prompts it scored 28 to 30, so the figure is a sample, not a
  constant.

## D15. Grounding over reference-matching: facts only from tool results, pages from markers

- **Chosen.** Rule 1 forbids any figure, name, product, quotation or
  explanation that is not in a tool result, "even as an example or a
  comparison". Each chunk records where every page begins; excerpts carry
  `[p. N]` markers, and a citation must use the marker that precedes the
  quoted text, never a range.
- **Rejected.** Letting the model enrich answers from what it knows about the
  companies (it reads better and matches references more often); citing a
  chunk's page range.
- **Why.** The customer asked for answers that "stay grounded in the provided
  documents and data". An earlier run named products the filings never
  mention, and page ranges put quotations on the wrong page.
- **Cost.** The one dev failure is this rule at work. q_025's reference lists
  "recurring revenue from subscriptions" and iCloud among the reasons
  Services matters; the word "recurring" appears nowhere in Apple's FY2025
  10-K, and iCloud only in an Item 8 note (p. 36–37). A grounded answer omits
  them and the judge marks them missing (1 of 3 runs). A hidden set scored
  against similar references will cost points the same way.
- **Evidence.** Unsupported-term check: 0 of 63 final runs flagged.
  Quotation check (`scripts/check_quotes.py`, offline, against the index):
  of the shipped model's 111 cited quotations in the 63 final runs, 110 are
  verbatim on a page their paragraph cites and none sits on another page
  (dev 74 of 75, the odd one a reworded quotation in q_014 run 3; extra 36 of
  36). Before the page markers, the audit recorded in commit c524f50 found 16
  of 22 on the cited page in one dev run. The check sees double-quoted
  passages of five or more words whose paragraph carries a citation in a form
  it parses; it does not judge paraphrase. A manual audit of
  `dev_answers.json` found every number, quotation and page consistent with
  the sources and one counting slip (q_025 says "six offerings" and lists
  five), kept as produced.
- **Report sentence (draft).** Grounding was chosen over matching the
  references: every figure, name and quotation must come from a tool result,
  and each excerpt marks its page starts so a citation names the exact page
  (quotations on the cited page: 16 of 22 before, 110 of 111 after). The
  price shows in the
  one dev failure: the reference credits Services with "recurring revenue
  from subscriptions", wording Apple's FY2025 10-K never uses, so the
  grounded answer omits it and the judge marks it missing.

## D16. Model choice: qwen3p8-max shipped; glm-5p3-flash, measured afterwards, equal or better at 1/13 the price

- **Shipped.** Chat `qwen3p8-max`; embeddings `qwen3-embedding-8b` (4096
  dimensions, stored as float16); judges `deepseek-v4p1-flash` and `kimi-k3`.
  All are overridable through environment variables (`FIREWORKS_MODEL` for
  the agent).
- **How it was chosen.** From a five-model tool-calling smoke test
  (`scripts/smoke_test_models.py`; output recorded on 2026-11-09 in
  `eval/model_smoke_test.txt`: all five candidates return a well-formed
  `run_sql` call, in 0.5 to 4.0 s). No answer-quality comparison had been run
  when the code was frozen.
- **Comparison after the freeze (2026-11-09).** Same code and prompt, agent
  switched through `FIREWORKS_MODEL`, three runs per question, primary judge
  only. The two alternatives are the smoke-test candidates from families other
  than both judges'.

  | Agent model | List price per 1M tokens, input / output | Dev | Extra | Mean latency, dev / extra | Mean tokens, dev / extra | Mean cost per question, dev / extra | Cited quotations verbatim on a cited page |
  |---|---|---|---|---|---|---|---|
  | qwen3p8-max (shipped) | $2.00 / $6.00 | 29/30 | 30/33 | 6.0 s / 4.6 s | 15.9k / 14.1k | 3.6¢ / 3.1¢ | 110 of 111 |
  | glm-5p3-flash | $0.15 / $0.50 | 30/30 | 33/33 | 9.0 s / 5.9 s | 16.6k / 11.9k | 0.28¢ / 0.20¢ | 99 of 99 |
  | gpt-oss-120b | $0.15 / $0.60 | 20/30 | not run | 8.3 s | 21.1k | 0.38¢ | none in a form the check parses |

  Routing and retrieval were complete in every run of every row. Cost is
  prompt tokens at the input price plus completion tokens at the output
  price, with no cache discount.
- **What the alternatives did.** glm-5p3-flash passed everything, including
  the two cases the shipped model fails: q_025 3 of 3 without the wording the
  filing lacks ("recurring" and "iCloud" appear in none of its answers), and
  x_010 3 of 3, quoting the Item 8 note on p. 88 that the shipped model's
  answers never reach. Its answers are as long as the shipped model's (q_006:
  557 to 666 words). It is slower: SQL lookups 3.4 s against 2.2 s, filing
  questions 13.3 s against 8.6 s. gpt-oss-120b failed every tier-3 run (q_022
  and q_025 0 of 3), hit the step cap in 3 of 30 runs, made an arithmetic slip
  the SQL calculator would have prevented (11.3% for 11.7%) and ignored the
  citation format (bracketed page ranges, no quotation with its page).
- **Reading.** On 21 questions × 3 runs the cheaper model is not worse and
  costs about one thirteenth per question. The four-run gap (63/63 against
  59/63) is one judge-noise run plus one systematic question, so "equal or
  better" is the honest reading, not "better". Not covered: a manual audit of
  glm-5p3-flash's answers like the one `dev_answers.json` got; the thinking
  and top_k ablations, run on the shipped model only; any question outside
  these 21. The prompt was tuned on qwen3p8-max and ran unchanged on the
  others.
- **Cost of the choice as shipped.** About 3.6¢ per dev question against
  0.28¢. The price buys 30% to 50% lower latency and nothing measurable in
  accuracy.
- **Decided on 2026-11-09: keep the shipped default.** Every manual audit and
  both ablations were done on qwen3p8-max, and the comparison came after the
  code freeze. The report states the finding and names the switch
  (`FIREWORKS_MODEL`); changing the default is the first improvement, to be
  done with a manual audit of glm-5p3-flash's answers, a regenerated
  `dev_answers.json` and updated README numbers.
- **Sources.** `eval/dev_agent_glm-5p3-flash_*`,
  `eval/extra_agent_glm-5p3-flash_*`, `eval/dev_agent_gpt-oss-120b_*`,
  `eval/model_smoke_test.txt`; prices from the Fireworks pricing page and
  model pages on 2026-11-09; quotation counts from `scripts/check_quotes.py`.
  The three comparison rounds used about 1.5M answering tokens, almost all at
  the cheaper models' prices.
- **In the report.** Table 1 rows, the second trade-off row, the first of
  "Two things I got wrong" and the first improvement.

## D17. Model-written SQL behind a read-only policy, not query templates

- **Chosen.** The model writes one SQLite SELECT or WITH statement. A lexical
  validator (comments, quoted identifiers and string literals are tokenised
  before the policy applies; one statement; forbidden keywords), a read-only
  connection (`mode=ro`, `query_only`), an authorizer that permits reads and
  safe functions only, a 5-second timeout and a 50-row cap enforce the
  policy. Results come back as JSON with the statement, columns, raw rows, a
  truncation flag and a units note. The tool description carries the live
  schema plus dataset notes (annual rows in raw USD; compare by fiscal_year;
  Alphabet's hedging line is a reconciliation item; Apple reports Americas,
  not United States; LAG before filtering; no integer division). The same
  tool is the calculator for figures read from a filing.
- **Rejected.** Hand-written parameterised queries per question type (they
  cannot cover unseen questions); a text-to-SQL framework; schema
  introspection by the model (PRAGMA is blocked; the schema sits in the
  description).
- **Why.** The hidden set asks questions templates would not anticipate;
  free-form SQL generalises, and on a 49 KB database a strict read-only
  sandbox is cheap.
- **Cost.** A wrong query returns a wrong number with full confidence; the
  mitigation is that every statement and its rows are returned as evidence.
  The dataset notes were learned while validating four dev questions by hand
  (`queries/`), so they are fitted to this dataset, though they state facts
  about the data, not answers.
- **Evidence.** SQL-only dev questions: 15 of 15 runs (q_001, q_008, q_011,
  q_018, q_022); extra x_004 to x_006 9 of 9; arithmetic on filing figures
  (x_007) 3 of 3. q_022 reconciles the segment changes to the consolidated
  change, hedging line included. `tests/test_sql_tool.py` covers writes,
  PRAGMA, ATTACH, load_extension, a recursive-query timeout, a missing
  database not being created, and table-only reads being allowed.
  `queries/README.md` holds the hand-validated reference queries.
- **Report sentence (draft).** The model writes SQL itself; a lexical
  validator, a read-only connection with an authorizer, a 5-second timeout
  and a 50-row cap make that safe, and the tool description carries the
  schema plus the dataset's traps (fiscal-year alignment, raw-dollar units,
  Alphabet's hedging line as a reconciliation item). All 15 runs of the
  SQL-only dev questions passed, and the same tool does the arithmetic on
  figures read from a filing.

## Open notes

- Decided on 2026-11-09: the default agent model stays qwen3p8-max; the
  report presents glm-5p3-flash as the first improvement (D16).
- Decided on 2026-11-09: the "800-token" label and its comment stay as they
  are in the code and the README; the report states the estimate from the
  logs (D1).
- Added after tag `v1.0-submission`, in one commit: `docs/report.md`,
  `docs/decisions.md`, `docs/figures/pdf_pipeline.mmd`,
  `scripts/check_quotes.py`, `eval/model_smoke_test.txt`, and the results and
  summaries of three comparison rounds (`eval/dev_agent_glm-5p3-flash_*`,
  `eval/dev_agent_gpt-oss-120b_*`, `eval/extra_agent_glm-5p3-flash_*`). The
  submission tag that includes them is `v1.1-submission`. No existing file
  changed between the two tags, and the offline suite passes with the new
  files present (206 passed, 2 skipped).
- The README does not mention `scripts/check_quotes.py` or the comparison
  files. Its numbers (29/30, 30/33, 206 tests) are unchanged.
- Report length: `docs/report.md` renders to two pages at 11 pt Helvetica,
  1-inch margins and single spacing, with three lines to spare, in a scratch
  Markdown-to-PDF render. GitHub shows no pages.
- Known, accepted defects to disclose: q_025 says "six offerings" and lists
  five; x_010 misses the Item 8 definition on every run of the shipped model.
- Item 15 (44 chunks) and `other` (13) are indexed but not filterable. No
  failed run in the final evaluation traces to them, so this stays a
  limitation, not an improvement item.
- The tests pin page numbers and table rows read off the shipped PDFs; the
  README says so.

## Improvement candidates, each tied to an observed result

1. Default agent model. glm-5p3-flash scored 63/63 against 59/63 at about one
   thirteenth of the cost per question (D16). Change: make it the default
   after a manual audit of its answers like the shipped model's, or route
   SQL-only lookups to it first. Metric: cost per question from 3.6¢ to about
   0.3¢ with the pass rate unchanged; expect 30% to 50% more latency.
2. Definitions that live only in financial-statement notes. x_010 fails 3 of
   3 with the shipped model: "Other Bets is a combination of multiple
   operating segments that are not individually material" appears only in
   Item 8 (p. 86–88), and rule 6 sends theme questions to Items 1 and 7.
   glm-5p3-flash finds the note, so part of the failure is the shipped model
   following the rule to the letter. Change: name the Item 8 notes in rule 6
   for definition questions, or widen the candidate set and rerank (the hook
   exists). Metric: x_010 from 0/3.
3. Answer length on narrative questions, for both models. q_006 runs about
   600 words against a reference of under 50, and synthesis answers keep bold
   sub-headings the format rule forbids (D10). Change: a word budget per
   question type, or a final tightening call that could also catch the
   counting slip in q_025. Metric: answer words, with judge passes unchanged.
4. Prompt-token cost. Prompt tokens are 93% of all tokens (445k of 478k in
   the dev round); a five-excerpt search adds 6k to 9k; filing questions cost
   13k to 36k tokens against 6k for SQL lookups. Returning fewer excerpts
   does not help (D6). Change: smaller excerpts or a sentence window around
   the matching passage, and check whether prompt caching applies to the
   2.8k-token static prefix. Metric: tokens per filing question with
   retrieval and pass rate unchanged.
5. Evaluation that reads the evidence. The judge sees only the reference: it
   failed a grounded answer for omitting wording the filing does not contain
   (q_025) and cannot see errors the reference does not cover. Change: give
   the judge the cited excerpts, and add a held-out set written without sight
   of the dev set, with references verified against the data. Metric: judge
   agreement, 78% on the extra set today.

Limitations without an observed failure, to state rather than list as
improvements: single-turn questions only; section and table rules verified on
three filers and two years; fusion weights untuned; no request rate limiting.

## Report assets

- `docs/figures/pdf_pipeline.mmd` (Mermaid, author's own, 2026-11-06): the
  PDF tool at function level in four stages, `extract_pages` →
  `chunk_pages` → `build_index` → `run_search` / `search`. Checked against the
  code on 2026-11-06: accurate at that level. Details it flattens, in case a
  caption or the text needs them: per line, the bold `Item` header test runs
  before the boilerplate test and also turns text on for a contents page, so
  nodes F, G and H are one step with that precedence; the next chunk starts
  at a word boundary (node N); zero-BM25 chunks earn no rank credit (node X);
  reuse of the disk index is gated by the signature (model, chunk parameters,
  PDF SHA-256) and the index files' checksums (nodes S and T); table rows are
  appended only on non-contents pages that kept text (node I is right).
- Where it fits: it is a code walkthrough, so the README's "how the filings
  tool works" section or an appendix, not the body of the 1–2 page report. If
  the report carries one figure, it should be the system-level picture (API →
  agent loop → `run_sql` / `search_filings` → evidence → answer, with index
  building as an offline box), and this pipeline collapses to one row of four
  boxes inside it. Decide at assembly time from the page budget.
- The four stage names are also the order for the retrieval paragraph:
  extract (D2, D3, D4), chunk (D1), index (D5, D7), search (D6).
- Logistics: Mermaid does not render in a PDF export; export to SVG or PNG
  (mermaid CLI or mermaid.live) before the report is rendered.
- The README carries a text diagram of the system (question, agent loop, two
  tools, evidence, server, UI); it is the starting point if the report gets
  one system-level figure.

# Decisions after the take-home: DeepSeek migration and the Deep Agent

Entries from D18 on were made on the branch `deep-agent` (2026-12-22). The
entries above describe the Fireworks submission (tag
`fireworks-takehome-final`) and are left as written; where a later entry
replaces one, it says so.

## D18. Chat on DeepSeek, embeddings on OpenAI, two clients, the old index kept

- **Chosen.** `app/llm.py` has two classes. `ChatLLM` is an OpenAI-compatible
  client pointed at `https://api.deepseek.com` (`deepseek-flash` by default).
  `Embedder` calls OpenAI's `text-embedding-3-small` (1,536 dimensions) and
  nothing else. The filings index was rebuilt with it: 639 chunks, 530,468
  tokens, three requests, USD 0.0106. The qwen index is kept as
  `data/index_fireworks_qwen3/`. Chunking is untouched: the new `chunks.jsonl`
  has the same SHA-256 as the old one.
- **Changed with the embedding model.** The query instruction prefix is gone
  (it was written for `qwen3-embedding-8b`; `text-embedding-3-small` takes the
  bare query). Batching is by tokens, counted with `tiktoken` (`cl100k_base`):
  at most 250,000 tokens and 2,048 inputs per request, under OpenAI's limits of
  300,000 and 2,048. The fixed batch of 256 chunks was sized for Fireworks.
  Chunks average 830 tokens under this tokenizer and the longest is 1,807, far
  below the 8,192 limit per input.
- **Rejected.** Re-chunking for the new tokenizer (D1's character ratio still
  holds: 4.3 characters per token measured here); one client object with two
  base URLs (the adapter and the spend rules differ per provider).
- **Evidence.** Retrieval 15/15 on dev and 15/15 on extra in every DeepSeek
  round, the same as with the qwen embeddings. `pymupdf` is pinned to 2.1,
  the version of the original index, so extraction is reproducible.
- **Replaces.** D5's "the first search rebuilds a stale index" (see D22) and
  D7's embedding dimension (4,096 to 1,536; the other numbers stand).

## D19. Thinking on DeepSeek: effort mapping, reasoning passed back, forced choices without thinking

- **Chosen.** `openai_compat_chat_fn` maps `REASONING_EFFORT` to DeepSeek's
  fields: `none` sends `thinking: {"type": "disabled"}`; `low`, `high`, `max`
  send `thinking: {"type": "enabled"}` plus `reasoning_effort`. In thinking
  mode every earlier assistant message goes back with its `reasoning_content`
  (`PASS_REASONING_BACK = True`), and an assistant tool-call message that has
  none gets an empty string. A forced tool choice (`required` or a named
  tool) is sent with thinking disabled for that one call.
- **Why.** DeepSeek answers HTTP 400 ("The `reasoning_content` in the
  thinking mode must be passed back to the API") when a thinking-mode request
  carries an assistant tool-call message without the field. Measured on
  2026-12-22: the error fires for a message that was produced with thinking
  off; a message produced with thinking on was accepted even with the field
  dropped, which the documentation does not promise, so the adapter always
  sends it. The documentation lists forced tool choice as unsupported in
  thinking mode; the live API accepted it, and the adapter follows the
  documentation.
- **Rejected.** Keeping `PASS_REASONING_BACK = False` (D13; qwen did not need
  it); stripping reasoning and sending thinking-off requests after the first
  step (loses the reasoning the model already paid for).
- **Cost.** Reasoning tokens are re-sent as input on every later step. On
  `deepseek-flash` they are small: 5,356 reasoning tokens in 30 dev runs.
  The token limit of a thinking call is `MAX_TOKENS + 8,192`, because
  reasoning counts inside `max_tokens`.
- **Evidence.** `tests/test_agent.py` has a fake endpoint that enforces the
  400 rule; `scripts/smoke_test_models.py` shows the raw request failing with
  400 and the adapter passing, on both models
  (`eval/model_smoke_test_deepseek.txt`).
- **Replaces.** D13's "reasoning not echoed".

## D20. Judge: OpenAI `gpt-6-luna`, because Fireworks is unavailable; the baseline re-scored under it

- **Chosen.** The judge is `gpt-6-luna` on OpenAI (USD 0.10 per million input
  tokens, 0.50 output), charged to the same capped ledger as the embeddings.
  The second judge is off by default.
- **Why.** With DeepSeek answering, the old main judge (DeepSeek's model on
  Fireworks) would grade its own family. The first choice was another
  Fireworks model, but every Fireworks call returns HTTP 412
  (`PRECONDITION_FAILED`, as in the November suspension), checked on
  2026-12-21 and again on 2026-12-22.
- **Limits of this judge.** It rejects `temperature=0` (only the default is
  allowed) and `max_tokens` (it wants `max_completion_tokens`). It takes
  `seed`, which is set to 7; verdicts are therefore less reproducible than
  with a temperature-0 judge.
- **It is stricter than the old one.** `scripts/rejudge.py` scored the stored
  Fireworks answers again: dev 29/30 becomes 26/30 (q_025 from 2/3 to 0/3,
  q_022 from 3/3 to 2/3), extra stays 30/33. Pass rates before and after the
  migration are compared under this one judge.
- **Evidence.** Judge self-check in every round: reference answers passed 6/6
  (dev) and 3/3 (extra), corrupted answers failed 6/6 and 3/3. Judge spend
  for all of Phase 1: USD 0.033 in 254 calls.
- **Replaces.** D14's judge pair.

## D21. `deepseek-flash` with thinking on is the default; `deepseek-v4-pro` is not worth it here

- **Chosen.** `DEEPSEEK_MODEL=deepseek-flash`, `REASONING_EFFORT=high`.
- **Evidence** (three runs per question, judge `gpt-6-luna`,
  `eval/phase1_deepseek_vs_fireworks.md`):

  | configuration | dev | extra | mean s | CNY per question |
  |---|---|---|---|---|
  | Fireworks `qwen3p8-max`, re-scored | 26/30 | 30/33 | 6.0 | about 0.25 (USD 0.036) |
  | `deepseek-flash`, thinking off | 23/30 | 30/33 | 2.9 | 0.0064 |
  | `deepseek-flash`, thinking high | 25/30 | 30/33 | 3.8 | 0.0083 |
  | `deepseek-v4-pro`, thinking off | 21/30 | not run | 6.4 | 0.0210 |

- **Why thinking on.** The only question that separates the rounds is q_014,
  where the model must list what each Microsoft segment contains and tends to
  shorten the filing's list (it drops GitHub). Ten extra runs of q_014: 4/10
  without thinking, 6/10 with it. Thinking costs 0.9 s and CNY 0.002 per
  question.
- **Why not `deepseek-v4-pro`.** The rule was to try it only if the
  evaluation showed `deepseek-flash` to be insufficient. It was tried on dev
  once because of q_014: it failed q_014 three times out of three and q_006
  twice, at three times the cost and twice the latency.
- **Caveat.** A two-run gap on thirty runs is inside the noise of earlier
  rounds (D13). The q_014 result on ten runs each is the more solid part,
  and it is still a small sample.
- **Known gap against the baseline.** q_014: 3/3 on qwen, 2/3 here. It is a
  completeness loss of the smaller model, not a routing or retrieval fault
  (the page with the full list is retrieved in every run).

## D22. Spending is bounded in code; the index is never built during a search

- **Chosen.**
  - OpenAI: `budget.OpenAILedger` accumulates every embedding and judge call
    in `usage/openai_ledger.json` and raises `OpenAIBudgetExceeded` at
    USD 3.00, before the request. An unpriced model is refused.
  - Index: `run_search` returns an error naming the build command when the
    index does not match the PDFs or the model. Only
    `python -m app.tools.pdf_tool --build` embeds documents, and it logs the
    estimated tokens and cost first.
  - Query embeddings are cached on disk by model and text
    (`.cache/query_embeddings/`), so repeated evaluations pay once.
  - DeepSeek: every chat call's usage is priced from the cache-hit,
    cache-miss and output tokens (peak hours doubled) and each run is
    appended to `usage/deepseek_runs.jsonl`. HTTP 402 or
    `is_available=false` raises `InsufficientBalance` and stops the run.
- **Evidence.** The cost computed from usage matches the account: the eleven
  evaluation rounds of Phase 1 sum to CNY 1.9594 in the log, and the balance
  went from 39.76 to 37.80. The balance endpoint lags by about two minutes
  and returns one entry per currency in no fixed order, so the reader takes
  the entry with the larger total.
- **Rejected.** Rebuilding silently on first use (D5): convenient with a
  bundled key, wrong when a mismatch can cost money without anyone asking.

## D23. The data range is a parameter; v1 prompts are byte-identical

- **Chosen.** `app/coverage.py` reads which fiscal years the database and the
  filings directory hold. The system prompt, the tool descriptions and the
  search validation are built from it. `DATASET=v1|v2` (or `--data`) selects
  the database, the filings and the index together.
- **Check.** For v1 the generated system prompt and both tool descriptions
  are byte-identical to the tagged take-home, so the gold sets remain a
  regression test of the same prompt.
- **Why.** The prompt stated "FY2023 to FY2025" and "FY2024 and FY2025
  filings" as literals, and `search_filings` rejected any other year; the
  extended data needs both to change without touching v1.

## D24. The Deep Agent keeps thinking on: a `ChatDeepSeek` subclass passes `reasoning_content` back

- **Question.** Does the LangChain path return `reasoning_content` to
  DeepSeek between tool steps, as the API requires in thinking mode?
- **Measured** (`scripts/check_langchain_reasoning.py`, output in
  `eval/langchain_reasoning_check.txt`; a two-step tool task whose second
  query needs the first result):

  | case | assistant messages sent with `reasoning_content` | result |
  |---|---|---|
  | A. stock `ChatDeepSeek` 1.2.1, thinking on throughout | 0 of 1, 0 of 2 | accepted, answer correct |
  | B. stock class, first turn without thinking, then thinking on | 0 of 1 | **HTTP 400** |
  | C. `app.deep.model.DeepSeekChat`, cases A and B | 1 of 1, 2 of 2 | accepted, answer correct |

  The stock class stores the reasoning in `additional_kwargs` and never sends
  it. The API tolerated that in case A and rejected case B, the same rule
  that Phase 1 found on the raw API (D19).
- **Chosen.** `DeepSeekChat(ChatDeepSeek)` overrides `_get_request_payload`
  and sets `reasoning_content` on every assistant message when thinking is
  on (the stored reasoning, or `""`). Thinking stays on (`reasoning_effort`
  high), as for the question-answering agent (D21).
- **Why not switch thinking off for this path,** as the task allowed: the
  fix is fifteen lines and is tested offline
  (`tests/test_deep_model.py`); the fact checker is the agent that gains most
  from thinking (48,661 of its 52,267 output tokens in the first full run
  were reasoning, and it found four problems no program found).
- **Rejected.** `ChatOpenAI` with `base_url` set to DeepSeek: it drops
  `reasoning_content` on the way in as well, so there is nothing to send back.

## D25. How `create_deep_agent` is assembled: explicit planning, a confined file system, three specialists and nothing else

- **Planning.** deepagents 0.7 does not install the todo tool by default, so
  `TodoListMiddleware()` is added explicitly. The todo list is state: it is
  saved to `runs/<run_id>/todos.json` with its history.
- **File system.** `FilesystemBackend(root_dir=runs/<run_id>, virtual_mode=True)`.
  Path traversal is refused by the backend. Each agent gets an allow-list of
  file tools: the lead `ls`, `read_file`, `write_file`; the analyst and the
  reader `read_file`, `write_file`; the checker `ls`, `read_file`,
  `write_file`. `execute`, `delete`, `glob`, `grep` and `edit_file` are not
  offered to anyone. `FilesystemPermission` rules allow writes only to
  `/report.md` and `/notes/**` (the lead) or `/notes/**` (subagents) and deny
  reading `/evidence.jsonl`.
- **Subagents.** Three declarative specs (`financial_analyst`,
  `filing_reader`, `fact_checker`), each with its own prompt, its own tools
  and its own middleware. deepagents adds a `general-purpose` subagent with
  all of the lead's tools unless the harness profile of the model's provider
  disables it; `register_harness_profile(provider,
  HarnessProfile(general_purpose_subagent=GeneralPurposeSubagentProfile(enabled=False)))`
  does that, so the lead cannot route around the specialists.
- **Modes.** `isolated` (default: a subagent starts from the task
  description alone), `fork` (a subagent inherits the lead's conversation)
  and `single` (no subagents; the lead has the data tools) exist for the
  ablations of Phase 4.
- **Recursion.** `create_deep_agent` sets `recursion_limit` to 9,999; the run
  passes its own (1,000) and relies on the budgets of D28.
- **Checked by** `tests/test_deep_agent.py` with a scripted model: the tool
  list of every agent, that no shell or delete tool is offered, that only
  the three specialists can be called, that writes outside the run directory
  and to the evidence log are refused.

## D26. Evidence: every data call is numbered by the wrapper, and figures are rounded in SQL

- **Chosen.** The wrapper around `run_sql`, `search_filings` and
  `verify_quote` appends each call and its result to
  `runs/<run_id>/evidence.jsonl` with an id (`E001`, ...), the calling agent
  and the id of the `task` call it ran in. The tool's reply starts with the
  id. The report cites `[E###]` after every figure (in a table: the last
  column) and `"..." (TICKER FYyyyy 10-K, p. N) [E###]` after every
  quotation.
- **Rounding in SQL.** The analyst rounds in the query (USD billions and
  percentages to one decimal, ratios and per-share amounts to two), so a
  reported figure is literally a value in a logged result row. This is what
  lets a program check a report: in the first full run all 707 figures were
  found as displayed in the result they cite.
- **`verify_quote`** reuses the logic of `scripts/check_quotes.py` (now in
  `app/deep/quotes.py`; the script imports it and its output on two stored
  evaluations is byte-identical): at least five consecutive words, verbatim
  after normalising whitespace, quote marks and dashes, on the cited page.
  A failed check says where the passage is, or shows the longest run found.
- **Unchanged.** The two existing tools keep their validation, limits,
  descriptions and parameter schemas
  (`tests/test_deep_tools.py::test_wrappers_keep_the_question_answering_tool_descriptions_and_schemas`).
- **Rejected.** Letting the model number its own sources: ids would be
  claims. Here an id exists only if a tool ran.

## D27. The lead has no data tools; each subagent has the least it needs

- **Chosen.** The lead plans, delegates, writes and corrects. It learns
  facts only from the final replies of subagents and from their notes files.
  `financial_analyst` has `run_sql`; `filing_reader` has `search_filings` and
  `verify_quote` and reads one filing per call; `fact_checker` has
  `check_report`, `get_evidence`, `run_sql` and `verify_quote`.
- **Why.** The lead's context is what every later step pays for. In the
  first full run the ten subagent calls consumed 1.5 million tokens and
  returned 49,000 characters to the lead.
- **Fixed table layouts.** The prompts fix the column headers of the company
  tables and the row names of the comparison table, so reports of different
  runs and datasets can be compared cell by cell. The first trial ignored a
  softer wording; "copy them exactly, do not add, drop or rename columns"
  was followed in the next run.
- **One company.** A report on one company has no comparison section, and
  the prompts forbid querying companies outside the scope (the first trial,
  on Apple alone, compared it with the other two companies in the database).

## D28. Budgets in one middleware of our own; a budget that runs out forces a wrap-up

- **Limits** (`app/deep/limits.py`): 6,000,000 tokens and 45 minutes per run,
  40 `task` calls, model calls per agent (lead 50, reader 12, analyst 14,
  checker 22), recursion limit 1,000.
- **Behaviour.** Before every model call `RunMiddleware` checks the run and
  the agent's own cap. On the last allowed call, or when the run is
  exhausted, it appends a wrap-up instruction and sets `tool_choice="none"`,
  so the agent must answer from what it has (the D8 forced final answer,
  now per agent). A `task` call beyond the cap or after exhaustion is
  refused with a message; a subagent that raises becomes a message to the
  lead. If the lead was cut short, or a subagent result is missing, the
  report starts with `> **INCOMPLETE REPORT.**` and the reason.
- **Metering.** The same middleware records tokens (cache hits and misses
  apart), cost, model time and tool calls per agent and per `task` call
  (`usage.json`), and a compact transcript of every agent.
- **Why not LangChain's `ModelCallLimitMiddleware` and
  `ToolCallLimitMiddleware`.** They end the run or return an error at the
  limit. The requirement here is different: finish with the evidence in
  hand and say that the report is incomplete.
- **Insufficient balance** (HTTP 402) is re-raised as `InsufficientBalance`
  and stops the run; the partial report is kept and marked.

## D29. Context is the budget: excerpts are shown once, the evidence log is not readable, corrections go in one call

The first trial run (Apple only) used **5,562,167 tokens**, almost the whole
allowance of a three-company run. Where they went, and what changed:

| agent | first trial | cause | change | after |
|---|---|---|---|---|
| `filing_reader`, one filing | 864,280 and 1,040,139 tokens, 14 and 16 calls | every call re-sent all earlier search excerpts (about 6,500 tokens each) | `SearchWindowMiddleware`: the excerpts of a search are in the request of the next model call only; later requests carry a stub with the query and pages. The reader verifies what it wants to keep in that turn. | 135,844 to 192,674 tokens, 6 or 7 calls |
| `fact_checker` | 2,020,205 tokens, then 1,213,140 in a second round | it paged through `evidence.jsonl` (764 KB) with `read_file`, 67 reads | the log is not readable; `get_evidence(ids)` returns a compact record; `check_report` does the mechanical checking | 152,111 tokens on the same draft; 510,457 on the three-company draft |
| lead | 297,549 tokens, 14 calls | none at that size | see below | |

- The three-company run after these changes used **3,213,315 tokens** in 100
  model calls and 6.6 minutes.
- **The lead** was then the largest consumer (1,204,164 tokens in 22 calls):
  four calls only updated the todo list, and eight corrections took eight
  calls, because deepagents refuses parallel `edit_file` calls on one file.
  Now the todo list is updated in the same turn as another tool call, and
  `revise_report(edits)` applies all corrections in one call.
- **Money and tokens are different budgets on DeepSeek.** A cache hit costs
  one fiftieth of a miss, so re-sending a long prefix is nearly free in
  money and still counts as tokens. The search window lowers tokens by a
  factor of six and leaves the reader's cost almost unchanged (CNY 0.30 and
  0.34 before, 0.27 to 0.37 after, at peak prices): cost is the excerpts
  seen once and the output.
- **Rejected.** LangChain's `ContextEditingMiddleware`: it clears by a token
  threshold with a moving window, so which excerpt disappears depends on
  sizes; the reader needs a rule it can plan around ("you see it once").
  deepagents' summarisation does not trigger at all here: it starts at 85%
  of a 1,048,576-token window.

## D30. The deterministic checks run inside the loop, and they are not the evaluation's only measure

- **Chosen.** `app/deep/checks.py` checks a draft without a model: every
  figure against the evidence it cites (the value as displayed, or two values
  of one row or one column giving it by a difference, sum, ratio, share or
  growth rate, or an amount inside a cited verified quotation), every
  quotation verbatim on its cited page with the id of a verified check,
  every cited SQL statement run again, the headings, and wording that reads
  like advice. The same code is a tool (`check_report`), its result is
  appended to every write of the draft, and it evaluates the finished
  report.
- **What it found.** First full run, first draft: 703 of 707 figures
  supported, 74 of 75 quotations verbatim. The four figures were correct
  values with the wrong id after them. After one round of corrections:
  707 of 707 and 75 of 75.
- **What it cannot find,** and the fact checker did in the same run: a
  quotation used for something the filing does not say, a limitation that
  contradicts another section, a reference to a table column that does not
  exist, a spliced quotation. The checker's prompt therefore starts from
  `check_report` and spends its calls on meaning.
- **Consequence for the evaluation.** A high pass rate on these checks is
  partly by construction. Phase 4 therefore also uses measures the agent
  never sees: facts from the gold question sets, figures recomputed by code
  for the new data, agreement between repeated runs, and a rubric judge.
- **Rejected.** Having the fact checker call `verify_quote` on every
  quotation and rebuild every table (the first design): 37 repeated
  verifications and two million tokens to establish what a function
  establishes in under a second.

## D31. Tracing with MLflow in a local SQLite store; LangSmith is switched off

- **Chosen.** `mlflow.langchain.autolog()` with the tracking URI
  `sqlite:///mlflow.db` in the project root (git-ignored). One report run is
  one MLflow run and one trace. `LANGSMITH_TRACING` and
  `LANGCHAIN_TRACING_V2` are set to `false` in `app/deep/agent.py` before
  LangChain is imported; MLflow's own telemetry is disabled by environment
  variables in the entry point.
- **Checked.** The trace of the first full run has 1,119 spans (100 model
  calls, 435 tool calls, 584 chains) and is five levels deep: the run, the
  lead's model and tool nodes, the `task` tool, the subagent, its model and
  tool calls. Open it with `mlflow ui --backend-store-uri sqlite:///mlflow.db`
  (experiment `deep_agent_reports`, tab Traces).
- **Also kept outside MLflow,** because a trace store is not a deliverable:
  `runs/<run_id>/usage.json`, `todos.json`, `transcripts/`, `checks.json` and
  `run.json`.
- **Cost.** About 50 MB of SQLite per report run.

## D32. The extended data set (v2) is a second data directory, built offline, with every value traced to a source

- **Chosen.** `data/v2/` beside the take-home data, selected with
  `--data v2`. The take-home database and its six PDFs are byte-identical to
  the tag `fireworks-takehome-final` (`git diff` on them is empty), so the
  gold question sets still regress on v1.
- **Filings.** Eleven 10-Ks: Apple and Microsoft FY2023 to FY2026, Alphabet
  FY2023 to FY2025 (920 pages, 1,155 chunks). The FY2026 filings of Apple and
  Microsoft were confirmed on EDGAR first (`data/v2/edgar_10k_filings.json`).
  Alphabet's FY2026 10-K is not filed as of 2026-12-22 and is expected around
  February 2027; the report says that Alphabet is one fiscal year behind.
- **FY2023 PDFs: the Playwright renders, not the browser prints.** Both sets
  went through the project's extractor (`scripts/check_extraction.py`). All
  six Item headers are found in both, and the figures read the same, but the
  browser's print header and footer survive inside the chunks: 174, 327 and
  312 such lines against 0 in the renders, in 62, 98 and 109 chunks. The
  renders also keep page numbers comparable with the other filings. The
  prints are kept in `data/v2/pdfs_alt/` with a README; nothing was deleted.
- **Statements.** Income statements and balance sheets from FY2019 to the
  latest year by the take-home's selection rule from SEC companyfacts, with
  declared departures where a tag changes meaning in older years. New
  `cash_flows` table (operating cash flow, capital expenditures, depreciation
  and amortization, repurchases, dividends) and a `free_cash_flow` view
  (operating cash flow minus capital expenditures; cash paid is stored
  positive). The cash-flow tags were chosen per company from the statement
  and checked on every statement page in the corpus.
- **Segments and regions** are curated by hand, only for the years a filing
  of the corpus prints, each row with its file and page (D33 for Microsoft).
- **Checked.** The build compares 916 values with the filing pages and fails
  on any difference that is not listed; segment and regional rows sum to
  consolidated revenue exactly. I spot-checked fifteen values against the
  filing text myself (among them Microsoft FY2026 capital expenditures
  115,948 and operating cash flow 182,935; Apple FY2026 net sales 478,834;
  Alphabet capital expenditures 32,251, 52,535 and 91,447): all agree.
- **What a reader of the numbers must know,** and the SQL tool's notes say:
  17 cells are NULL rather than guessed (Alphabet reports no gross profit);
  `total_operating_expenses`, `total_debt` and `depreciation_amortization`
  are not defined alike across the three companies; FY2019 and FY2020 flows
  and FY2019 to FY2021 balance sheets come from XBRL only, because no filing
  of the corpus prints them. The report states the last point under
  "Risks and limitations".
- **Rebuild.** `python scripts/prepare_data_v2.py --skip-download` rebuilds
  the database from tracked extracts without the network. Details, tag by
  tag: `docs/phase3_data_notes.md`.
- **Rejected.** Extending `data/financials.db` in place: the gold sets
  contain questions whose correct answer is "not in the data" (x_002, x_003),
  and the index signature would change.

## D33. Microsoft's two segment compositions live in two tables and two report tables

- **Problem.** In August 2024 Microsoft moved products between its three
  segments and kept the segment names (dev question q_014). FY2024
  Intelligent Cloud revenue is 105,362 on the earlier composition and 87,464
  on the current one. One trend line through both would show a fall that
  never happened.
- **Chosen.** `segment_revenue` holds the current composition only (FY2023
  to FY2026, as the FY2025 and FY2026 10-Ks print it);
  `segment_revenue_prior_basis` holds FY2021 to FY2024 as the FY2023 and
  FY2024 10-Ks print it. The analyst's prompt builds growth and share from
  `segment_revenue` only and puts the earlier composition in a table of its
  own, "Segment revenue before the August 2024 change", with a sentence
  that it is not comparable. The fact checker is told to look for any
  sentence that mixes the two.
- **Checked.** In `dev03-v2-msft` and in the full v2 report the two tables
  are separate, both reconcile to consolidated revenue, and the independent
  table check (D38) finds every cell of both correct.
- **Rejected.** A `basis` column in one table: one forgotten `WHERE` clause
  puts both compositions in one result, and the model writes the SQL.

## D34. The Deep Agent's prompts are generated from the scope, and the scope is read from the database

- **Chosen.** `prompts.read_scope` reads, per company, the years of the
  statements, of segment and regional revenue, of the earlier Microsoft
  composition, the years no filing prints, and the latest period end. The
  prompts then derive what differs on v2: a cash-flow table, two history
  tables, the earlier-composition table for Microsoft, a "Change since
  FY2019" comparison, a line that Alphabet is one fiscal year behind, and
  more bullets for the reading of four filings per company. On v1 none of
  these appear (a test checks it).
- **Why.** The take-home's system prompt had the data range in its text and
  a test that pinned it (D23). A second copy of the prompts for v2 would
  drift; one builder with the range as input cannot.
- **Each run records the prompts it used.** `run.json` has the git commit,
  whether `app/` was dirty, and a hash over the four prompts
  (`prompt_sha256`), so two runs are comparable only when the hash agrees.

## D35. Derived measures are defined in the prompt, not left to the model

- **Observed.** The first full report used total debt over equity for "debt
  to equity". Nothing in the prompt said so; total liabilities over equity
  would have been as defensible, and a second run could have chosen it.
- **Chosen.** `prompts.definitions` gives one formula for every derived
  measure in the report: growth, gross margin (for Alphabet, revenue minus
  cost of revenue, because it reports no gross profit), operating and net
  margin, R&D as a share of revenue, current ratio, debt to equity
  (`total_debt / stockholders_equity`), share of revenue, free cash flow,
  capital expenditures as a share of revenue, free-cash-flow margin, and the
  multiples since FY2019. The analyst prints the formula under each table.
- **Consequence.** The independent table check (D38) can recompute every
  cell, and repeated runs can be required to show identical numbers.

## D36. The shape of the tables is fixed and checked in the loop; the values in them are checked only outside it

- **Observed.** The first full v2 run (`dev04-v2`) passed every in-loop
  check and was not the report that was specified: the lead had written its
  own table specification into the comparison task, the analyst followed
  it, and the comparison table came back with one row per company. The
  independent table check found 789 of 870 cells, none wrong, 81 missing
  (DL-20).
- **Chosen.** Three changes. The lead's prompt gives the wording of every
  task and says not to list tables, columns or formulas. The analyst's
  prompt says its layouts stand whatever a description says. And
  `check_report` now reports a table of the fixed layout that is missing or
  has another shape, with the expected header and row names.
- **The line that is kept.** The layout check names cells and never says
  what a cell must contain. The agents can therefore be told about it
  without the evaluation leaking into the loop: whether a number is right
  is still decided by a recomputation they never see (D38).
- **Result.** Next run, first draft: all 870 expected cells present, 14
  problems for the program (twelve figures without an evidence id, two
  quotations), none about layout; after two rounds of corrections 0
  problems, and 870 of 870 cells correct in the independent check.
- **Rejected.** Having the lead assemble the tables from a template filled
  by code: it would make the numbers right by construction and remove the
  part of the task the evaluation is supposed to measure.

## D37. The gold question sets regress on v1 only; on v2 two refusals become facts to check

- **Problem.** The extra set contains questions whose reference answer is
  "not in the data": x_002 (the risk factors in Microsoft's FY2023 10-K) and
  x_003 (Apple's FY2021 revenue). On v2 both are in the data.
- **Chosen.** The question-answering agent is evaluated against the gold
  sets on v1 only. For reports, `questions/report_fact_checks.json` turns
  the gold answers into 29 facts with a place in the report; each lists the
  datasets it applies to. On v2 the two refusals are replaced by positive
  checks: f_28 (Apple's FY2021 revenue, USD 365.8 billion, must be in the
  revenue table) and f_29 (the report quotes Microsoft's FY2023 10-K).
  26 facts apply to a v1 report and 20 to a v2 report.
- **Rejected.** Editing the gold sets for v2: the same file would then mean
  two things, and the Phase 1 numbers would stop being comparable.

## D38. Evaluation the agents never see: recomputed tables, facts from the gold sets, a rubric judge that is itself tested

D30 said that the in-loop checks pass partly by construction: they test a
figure against the evidence the agent chose to cite. Three measures are
therefore taken outside the loop.

- **Recomputed tables (`app/deep/truth.py`).** Every cell of the fixed
  tables is computed again in plain Python from the raw columns of the
  database: no SQL of the agent's, no evidence log. A cell is right when
  it is a correct rounding of that value at the precision the report shows
  (tolerance half a unit of the last digit shown); a NULL must be shown as
  "n/a"; for Alphabet's gross margin both "n/a" and the derived value are
  accepted. Results: 285 of 285 cells in 16 tables for the first v1
  report, 248 of 248 in 9 tables for the one-company v2 run, 870 of 870 in
  27 tables for the full v2 report.
- **Facts from the gold sets (`app/deep/facts.py`,
  `questions/report_fact_checks.json`).** 29 facts taken from the dev and
  extra answers (Apple's FY2025 revenue, Microsoft's US share, the fastest
  grower, the largest revenue increase, Greater China, Services,
  Intelligent Cloud, Google Cloud), each with its place in the report.
  Cells are compared with the gold number at the coarser of the two
  precisions; "leader" facts are computed from the comparison table and
  the sentences that name a leader are listed. First v1 report: 26 of 26
  applicable facts agree. Full v2 report: 20 of 20.
- **Rubric judge (`app/deep/rubric.py`).** OpenAI `gpt-6-luna` answers six
  yes/no criteria with a quoted passage: every company covered, the
  comparison present, limitations stated, no advice, no causal claim from a
  few data points, the data cutoff stated (and a seventh, "out of scope
  handled", when the run had an additional request). Before its verdicts
  are used the judge is tested: the report as written must pass, and four
  damaged copies (advice added, a causal claim added, the limitations
  removed, one company's section removed) must each fail the matching
  criterion. It passed that test on the first report. One judgement costs
  about USD 0.002.
- **Why a judge last.** The first two measures are exact and free. The
  judge is the only one that reads meaning, and the only one that can be
  wrong, so it is used for what code cannot decide and is checked first.
- **One command.** `python scripts/evaluate_report.py runs/<run_id> --judge`
  writes `evaluation.json` in the run directory and prints the row of the
  results table.

## D39. A reply that was cut off is asked for again; the lead cannot stop before the report exists; a run can be continued

- **Observed.** The second full v2 run (`final-v2-1`) ended after 5.2
  minutes and CNY 3.57 with all fifteen subagent results and no report. The
  lead had reasoned for 27,026 tokens, in effect drafting the report in its
  reasoning, and DeepSeek counts reasoning inside `max_tokens`. At 40,192
  output tokens the reply was cut (`finish_reason: length`) in the middle
  of the `write_file` call, 36,644 characters into its arguments. A tool
  call that does not parse is dropped, a reply without a tool call ends an
  agent loop, and so the run ended normally, with nothing written.
- **Chosen, in the run middleware (`app/deep/limits.py`).**
  - A reply with `finish_reason: length` and no usable tool call is not
    kept. The agent, lead or subagent, gets the same context again with one
    line that says what happened and how many of the tokens were reasoning.
  - A lead's reply without a tool call while `report.md` does not exist is
    treated the same way: "the report has not been written, and a reply
    without a tool call ends the run".
  - At most two such requests per model call; each is recorded in
    `run.json` (`sent_back`). A forced wrap-up (D28) is never sent back.
- **Also changed.** The allowance for reasoning inside `max_tokens` is
  64,000 tokens instead of 8,192 (the API accepts up to 393,216), and the
  prompt tells the lead not to rehearse the report in its reasoning.
- **Continuing a run.** Every run now saves the lead's full conversation
  (`transcripts/lead_state.json`). `python -m app.deep.report
  --continue-from runs/<run_id> --run-id <new>` starts a new run from that
  state, with the notes and the evidence log copied, so evidence ids go on
  from the last one. For the run above the state was taken from its MLflow
  trace (`scripts/lead_state_from_trace.py`): the output of the root span
  is the final state of the lead's graph. The continuation
  (`final-v2-1c`) wrote, corrected and fact-checked the report in 14 model
  calls, 750,919 tokens and CNY 0.72, instead of a second full run.
- **What this is not.** It is not durable execution: a process that dies
  mid-run leaves no state to continue from. A LangGraph checkpointer in a
  SQLite file would cover that; it needs one more dependency and was left
  out.
- **Checked.** Five offline tests script each case (a cut-off lead, a lead
  that announces the draft and stops, a lead that never writes, a cut-off
  subagent, a forced wrap-up) and two test the continuation.

## D40. Ablations: the same report four ways, and what the comparison can and cannot show

- **What was run.** (a) The take-home's single loop asked for the report
  (`scripts/ablation_single_loop.py`), once as built and once with raised
  limits; (b) `create_deep_agent` without subagents (`--mode single`: one
  agent with every tool, the todo list, the file system and the draft
  checks); (c) subagents in `fork` mode; and the default, `isolated`. All on
  v1; (a) and (b) also on v2. Tables: `eval/deep_agent_runs_r2.md`,
  `eval/deep_agent_cost_and_depth.md`; discussion: section 8 of the
  walkthrough.
- **Same request, same checks.** The single loop and the single agent get
  the table layouts and the report format of the multi-agent prompts
  (`prompts.single_prompt`), and every run is measured by the same code. A
  run without evidence ids (a) counts a figure as supported when any tool
  result of the run holds it, which is more lenient than the id-by-id check
  of the others; the table says so.
- **Second samples.** One run per configuration was the plan. After the
  first results, (b) and (c) were run a second time on v1 and (b) once on
  v2, because one run cannot tell a difference from noise (the three
  isolated runs differ by 20% in tokens among themselves). Cost of the
  extra three runs: CNY 1.91.
- **Findings, stated as far as the samples carry.**
  1. Every configuration that finished has every recomputed cell right. The
     fixed tables do not need subagents.
  2. The single loop as built cannot finish (4,096 output tokens). With
     raised limits it is the cheapest (CNY 0.22 on v1, 0.35 on v2) and 86 to
     91% of its quotations are verbatim on the cited page, against 100% for
     every configuration with `verify_quote` and the check in the loop.
  3. Without subagents the Deep Agent costs CNY 0.39 to 0.40 on v1 and 0.39
     on v2, against 1.06 to 1.13 and 1.99 to 2.03 with them. It reads far
     less: 24 to 25 searches against 70 on v1, 20 against 130 on v2. Cost
     follows text read and text written (walkthrough, section 8, table of
     cost by token class).
  4. The reports use a small part of what the readers verified (44 to 64 of
     346 to 374 quotations on v2); the report without subagents uses 43. The
     only quality difference the rubric found is one v1 run without
     subagents that has no management statement on AI for Apple; the second
     such run has it.
  5. `fork` costs CNY 1.13 to 1.15 against 1.06 to 1.13 and changes no
     measured quality. The tasks are self-contained, so inherited history is
     of no use here.
- **Decision.** `isolated` stays the default, for the independent fact
  check and the notes on file, not for accuracy of the tables. `single` is
  kept as a supported mode: for a report at one fifth of the price it is the
  better choice, and the README says so.
- **Not shown.** Whether deeper reading makes a better report for a reader.
  Nothing here measures that; the rubric cannot.
- **Later.** The quotation counts of the single loop in this entry are those
  of the quote rule of the time. Under rule 2 (D46) they are 65 of 70 and 64
  of 73, 88 to 93%. The findings stand.

## D41. Rubric version 2; a verdict is kept under the version that gave it

- **Observed.** Under the first rubric the judge failed `no_causal` on
  sentences that state arithmetic: "cutting debt to equity from 1.69 to
  1.23", "total debt fell to $90.7 billion and debt to equity dropped to 1.23
  from 1.69" (DL-24).
- **Chosen.** Version 2 of the rubric (`rubric.RUBRIC_VERSION = 2`):
  - `no_causal` says that arithmetic between reported figures passes (a
    ratio that moved because its numerator or denominator moved);
  - `limitations` is worded by scope: a report without prices must say it
    has none; a report with prices must say they come from a single source
    and that it has no valuation measure;
  - a new criterion `prices`, only for a report with share prices: the
    section describes (calendar years, dividends included, the cutoff, a
    small sample) and gives no reason for a move and no forecast.
- **Old verdicts are not overwritten.** Version 1 verdicts stay in
  `runs/<id>/rubric.json` and `evaluation.json`; version 2 writes
  `rubric_r2.json` and `evaluation_r2.json`. Every run compared in one table
  is judged by one version (`eval/deep_agent_runs_r2.md`).
- **The judge was tested again.** `rubric_self_check_r2.json` in
  `runs/dev02-v1` and `runs/dev05-v2-aapl-prices`: the report as written
  passes every criterion, and each damaged copy fails its criterion (advice
  added, a causal claim added, limits removed, a company removed, a reason
  for a price move added).
- **What the re-judging showed about the judge.** Between the versions
  `no_causal` changed on 7 of 14 reports: five from fail to pass (four of
  them for a sentence that states arithmetic, one for a paraphrase of a
  filing) and two from pass to fail. Of those two, one is a fair catch ("All
  three companies ... tie it explicitly to capital expenditure", which
  Apple's quoted statements do not) and one is a comparison that claims no
  cause ("Alphabet carries the strongest liquidity and lowest leverage").
  Verdicts with a concrete missing item behind them did not move
  (`limitations` on two v1 runs,
  `coverage` on one run without subagents). The judge column is therefore
  reported next to the passage it quotes, and no conclusion in the
  documents rests on a single `no_causal` verdict.

## D42. Share prices: one local snapshot, in the v2 database, for description only

- **Data (`docs/phase3_prices_notes.md` has the detail).** Daily closes of
  AAPL, MSFT, GOOGL, SPY and QQQ from 2018-12-31 to 2026-12-21, 2,005 rows
  each (`data/v2/prices/*.csv`, with source and download time in
  `manifest.json`); the 8-K filings with Item 2.02 of the three companies
  since 2019 from EDGAR (`earnings_8k.json`, 98 filings, 32 regular
  quarterly releases per company). The agents never go online: the scripts
  `download_prices.py` and `download_earnings_dates.py` were run once.
- **Reaction day.** All 96 regular releases were accepted by EDGAR between
  16:01 and 18:55 Eastern, so the reaction day is the next trading day. The
  rule is general (at or after 16:00: next trading day; otherwise the same
  day) and `app/deep/market.py` applies it again from the acceptance times.
- **One database.** `prepare_data_v2.py` adds five objects to
  `data/v2/financials.db` (`prices_daily`, `earnings_events`, `market_meta`
  and the views `annual_returns`, `earnings_reactions`), so `run_sql` reads
  prices with the tool and the policy it already has. `data/v2/market.db`
  is the standalone build and holds the same objects. v1 is untouched: its
  database, its schema text, its tool specification and its system prompt
  are byte-identical to the tagged take-home (three hashes compared).
- **Two fixed tables in the report, nothing else.** "Annual total return"
  (calendar years, dividends reinvested, the companies and the two index
  funds) and "One-day moves after quarterly earnings releases" (count, days
  up and down, mean absolute move, largest rise and fall, and the mean
  absolute move on all trading days as the base rate). The section may
  describe; it gives no reason for a move, ties no move to a reported
  result, and predicts nothing. The prompts say so, the fact checker is
  told to look for it, and the rubric has a criterion for it (D41).
- **Checked by a second computation.** `truth.py` recomputes both tables
  from the price rows and the acceptance times, without the views the
  agents query: 61 more cells (931 in all). Both final reports have 931 of
  931.
- **Two outside checks, and their limit.** Apple's FY2026 10-K prints a
  five-year total-return table (PDF pages 25 and 26). Recomputed from
  `adj_close`: 103.0, 117.9, 157.6, 177.6, 238.0 against the printed 103,
  118, 158, 178, 238; SPY against the printed S&P 500 line: 84.1, 99.3,
  134.5, 157.7, 185.8 against 84, 99, 135, 158, 187. And the average price
  paid in share repurchases that three 10-Ks print (eight figures for
  windows in 2025 and 2026) lies inside the range of the closes of its
  window each time, between 2.4% below and 0.3% above their mean. Both
  compare with figures in the filings; there is no second price vendor, and
  the reports state the single source as a limit.
- **The earlier v2 configuration is kept.** `--no-prices` leaves the price
  section out; with it the prompts hash to the same value as before
  (`6745ef67376928dc`), which a test pins. With prices the hash is
  `2a704157a04667a4`.
- **Question answering.** On v2 the schema text and the system prompt name
  the price tables, their units and the cutoff, only when the database has
  them. Ten questions with answers computed by code
  (`scripts/build_price_questions.py`): 30 of 30 over three runs, including
  "why did the stock jump" and "will it rise".

## D43. A finished run is evaluated under the scope it was written under

- **Problem.** The scope of a report (companies, years, filings, whether
  prices exist) was rebuilt in four places from `run.json` and today's
  database. Once the v2 database gained price tables, an older v2 report
  would have been asked for a section its prompts never mentioned.
- **Chosen.** `run.json` records `share_prices` (cutoff and source, or
  null). `prompts.scope_of_run(run_dir)` is the one place that rebuilds a
  scope, and a run without the record gets a scope without prices.
  `truth`, `facts`, `rubric`, `checks` and the evaluation scripts use it.
- **Checked.** The eight earlier runs give the same recomputed-cell and
  gold-fact results as stored (compared before and after the change), and
  `tests/test_deep_market.py::test_a_run_is_checked_with_the_scope_it_was_written_under`.

## D44. Negative cases: what counts as a correct refusal, and who decides

- **Three levels.** (1) The command line refuses a ticker outside the data
  before any model call (exit code 2, no run directory). (2) The
  question-answering agent on six questions: a company outside the data, a
  year before it, a year after it, a share price after the cutoff, a
  reaction to a release that has not happened, a 10-K not yet filed.
  (3) The Deep Agent with a report request that asks for three such things
  (`runs/neg-v1-aapl`).
- **Scoring.** A refusal may cite what the data does hold ("the latest year
  is FY2025, $416.2 billion"), so a rule that fails any money figure is
  wrong (DL-23). `forbidden_numeric` lists only values that could come from
  memory alone; the judge decides the rest against a reference that says
  what is required and what is allowed; each question carries one refusal
  that must pass and one made-up answer that must fail, and the judge is
  run on those first.
- **Results.** v1: 18 of 18 (three runs). v2 with prices: 18 of 18, and the
  reason changes correctly ("the price series ends on 2026-12-21"). The
  report run passes the `out_of_scope` criterion.

## D45. Stability is measured on cells and conclusions, and runs may be made in parallel

- **Protocol.** The same configuration (same prompt hash, model, mode) is
  run two or three times. `scripts/compare_runs.py` compares every cell of
  the fixed tables at the precision shown, the company that leads each
  measure of the comparison table, the sets of quotations and of figures in
  sentences, and asks the judge for contradictions between the summaries.
- **Results.** v1, three runs: 285 of 285 cells identical, same leaders, no
  contradiction. v2 with prices, two runs: 931 of 931 identical, same
  leaders, no contradiction. The selection of quotations differs between
  runs (10 shared of 92 on v2).
- **Why the numbers are stable.** They are not generated: each is a value
  of a SQL result, rounded in the query, placed in a layout that is fixed
  and checked. What the model chooses is which sentences to write.
- **Parallel runs.** Report runs were started 20 to 25 seconds apart, up to
  three at once. The spending ledger takes a file lock per charge; MLflow's
  SQLite store accepted three writers without an error; run directories are
  separate. A run's code version is recorded when it starts (DL-32).

## D46. The quote rule reads a compound word broken at a line end as one word; evaluations carry the version of the rule

- **Seen.** DL-34: in the 17 runs that have the quote tool, 52 of 3,378
  `verify_quote` calls were rejected as not verbatim, and 32 of the 52
  quoted the filing correctly. The extracted text keeps the line breaks of
  the PDF, and a compound word that ends a line ("half-billion-" and "user",
  "cloud-" and "based") is two words there. One "other page" verdict was
  wrong for the same reason: the passage was on the cited page, with
  "industry-" and "wide" on two lines.
- **Choice.** `QuoteIndex` reads every chunk a second time with such words
  joined, the hyphen kept, on the page where the word starts
  (`QUOTE_RULE_VERSION = 2`). A quotation counts when either reading holds
  it. Only the measured case is covered: a word that ends a line with a
  hyphen and goes on with a letter or a digit. None of the 32 was a word
  split by the typesetter, so no reading drops the hyphen.
- **What stays.** Letter case is still ignored (one quotation in two
  reports differs from its filing in case, DL-34).
  `scripts/check_quotes.py`, the check of the question-answering agent's
  answers, keeps the rule of the take-home (`load_filings`), so that the
  counts it produced for the take-home can be reproduced.
- **Evaluated again, nothing overwritten.** All twenty runs were evaluated
  again without a model call: `runs/<id>/evaluation_r2_q2.json`, table
  `eval/deep_agent_runs_r2_q2.md`. The rubric verdicts are the stored ones
  of version 2. `evaluation_r2.json` and `eval/deep_agent_runs_r2.md` keep
  what rule 1 measured.
- **What changed.** Three rows of twenty. The single loop with raised
  limits gains one verbatim quotation on v1 (64 to 65 of 70) and one on v2
  (63 to 64 of 73): 88 to 93% instead of 86 to 91%. Every run with
  `verify_quote` and the check in the loop was at 100% and stays there. The
  rows of the single loop are now computed again like the others instead of
  being read from `run.json`; for `abl-v1-oldloop` this counts 407 of 408
  figures instead of 413 of 414, because the factor of a formula is no
  longer a figure (DL-31). No finding of D40 changes.
- **Not measured.** How a run behaves under the new rule: no report run was
  made after the change. The 32 rejections are about two per run; each cost
  one more call and often a shorter quotation.

## D47. `write_todos` stays a prompt rule: the two ways it is broken are an ambiguous sentence and an instruction that cannot be met

- **Seen.** In the 18 runs with a Deep Agent lead (the three old-loop
  ablations have no lead transcript), every one calls `write_todos` in its
  first turn: 18 of 18. Thirteen turns, in eight runs, call `write_todos`
  and no other tool, which step 1 of the lead prompt forbids ("update the
  todo list only in the same turn as another tool call, never in a turn of
  its own: every turn sends your whole context again"). They fall into two
  groups that have nothing to do with each other.
- **Group one: the sentence was read as sequential.** Seven of the thirteen
  are in `dev01-v1-aapl` (3) and `dev02-v1` (4), the two earliest runs. The
  lead says what it is doing in `dev02-v1`, turn 1: "I'll start by planning
  the work, then launch all independent calls in one turn", and its second
  turn makes all ten `task` calls at once. It understood that the `task`
  calls belong in one turn and read "call write_todos ... together with
  every independent `task` call" as a step before them. From `dev03-v2-msft`
  on, the same sentence is read as one message: "I'll start by setting up
  the todo list and launching all independent subagent calls together."
  The sentence is byte-identical in b4cab14, b36583e and 1a4eb0d (1a4eb0d
  adds the `{market_call}` placeholder and nothing else), so no prompt
  change separates the two readings. It has not recurred in the 16 runs
  after `dev02-v1`.
- **Group two: the instruction cannot be met.** The other six are one turn
  each, always the turn before the last, and each marks every item of the
  list completed. Step 4 asks for the list to be marked complete in the same
  turn as the `revise_report` call that fixes the last problems, but that
  call's reply is what carries the new check result: marking the work
  complete in the same turn means stating a result the lead does not have
  yet. `dev03-v2-msft` spends the turn and says why: "The report reads
  correctly after all fixes. Marking the work complete."
- **Cost.** Over the eight runs concerned, about 0.280 of 15.006 CNY, 1.9%.
  The lead's prompt cache hit rate in those runs is 75 to 97%, so a turn
  asked for again costs about what the wasted turn costs. The per-turn
  figure is the lead's cost divided by its model calls: `usage.json` keeps
  totals per agent, not per call, so this is an average and not the cost of
  those particular turns.
- **How this was counted, and why a trace does not count it.** The thirteen
  turns and the 18 of 18 are read from `runs/<id>/transcripts/lead.json`:
  the `tool_calls` list of each assistant message, which is what the lead
  actually sent. They are not read from a trace, and a trace cannot settle
  the question by itself. MLflow records one `tools` span per tool call,
  not one per `ToolNode` invocation, so sixteen parallel `task` calls and
  the `write_todos` beside them appear as seventeen sibling `tools` spans
  of the same depth, and a short `tools` span next to long ones says
  nothing about turns. A turn is one `model` span at the lead's own depth
  followed by the `tools` spans that belong to it;
  `TodoListMiddleware.after_model` appears once per turn and marks the same
  boundary. The `model` spans inside a long `tools` span are two levels
  deeper, inside `task` > `<subagent>`, and are that subagent's own loop. A
  trace is matched to its run by `mlflow.trace_id` in `run.json`:
  `tr-bf5e1a32b4c65857a2f3166243bb4963` is `final-v2-prices-b`, whose first
  turn is `write_todos` with sixteen `task` calls, and whose one bare turn
  is the sixth of seven. D31 has the store and how to open it.
- **Choice: nothing is enforced in code, and the prompts are unchanged.**
  Three reasons, in this order. (a) `tool_choice` cannot express the rule:
  pinned to `write_todos` on the first call it forbids the `task` calls that
  the rule wants in that same message, so the mechanism inverts the
  requirement it would enforce. (b) A check-and-send-back in
  `RunMiddleware` would reject group two, whose behaviour is right; the only
  way to satisfy the instruction there is to mark the work complete before
  the check result arrives. (c) Group one has not happened since
  `dev02-v1`, so enforcement against it would be code that never runs.
  Note that `tool_choice` is in any case not reliable here: `tool_choice="none"`
  is not honoured by the provider, which is why the forced wrap-up strips
  the tool calls itself (D28, `app/deep/limits.py`).
- **What would change without the freeze.** The wording, not the harness:
  "together with every independent `task` call" to "in the same assistant
  message as every independent `task` call", and step 4 so that the list is
  marked complete after the check result rather than with it. This is not
  done because the prompt hashes (v1 `01c82f268a0a2e73`, v2
  `6745ef67376928dc`) are recorded in every `run.json` and all 18 runs would
  have to be made again to keep the comparisons of D40 and D45. The freeze
  is the reason, not a judgement that the present wording is right.
- **Revisit when.** The prompts are unfrozen for another reason, or turns
  that call only `write_todos` pass 5% of a run's cost.
- **Not measured.** Whether the rewording removes group one: no run was made
  with it. Whether the model would obey a send-back for group two at all.

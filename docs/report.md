# 10-K Research Assistant: Technical Report

## What I built

Acme's prototype breaks when a question needs planning or both of its sources, a SQLite database of annual financials and six 10-K filings. I built a local assistant in which one chat model decides per question whether to query the database, search the filings, or both, and returns every query, row and excerpt behind its answer through an HTTP API (JSON or SSE), a web UI and a CLI.

The agent is one tool-calling loop over the Fireworks chat API (qwen3p8-max, `tool_choice` auto), capped at eight model calls and 120 seconds; past either limit, a final tool-free call answers from the evidence gathered and says what is missing. Routing is prompt-driven: six rules, chiefly that every figure, name and quotation must come from a tool result, that numbers and arithmetic go through SQL, narrative through the filings, and that search stops once the evidence suffices. Requiring a tool call every turn was dropped: the model re-checked database figures in the filings.

## Retrieval

**SQL.** The model writes one SELECT. A lexical validator, a read-only connection with an authorizer, a timeout and a row cap make that safe. The tool description carries the schema and the dataset's traps (fiscal-year alignment, raw dollars, Alphabet's hedging line as a reconciliation item); the tool also does the arithmetic on figures read from a filing.

**Filings.** Sections start only at bold "Item N" headers, which contents entries and running headers never are; tests assert the start pages for all six filings. Tables become `label | value | value` rows, so lexical search finds `YouTube ads | 36,147 | 40,367`, a figure the database lacks. Chunks never cross a section and mark each page start, so citations name the exact page. Search filters by company, fiscal year and section first, since the two years' filings read almost alike, then fuses BM25 and cosine (qwen3-embedding-8b) ranks into five excerpts.

## Evaluation

The assignment gives references but no scorer, so the submission has its own (`app/eval.py`). Each question runs three times, since temperature 0 is not deterministic. Numbers are scored by tolerance, entities by the first company named, and the rest by a judge from another model family (deepseek-v4p1-flash), which must pass the reference and fail a corrupted copy before its verdicts count; a second judge agreed on 94%.

| Question set, agent model | Runs passed | Mean latency | Mean tokens | Mean cost |
|---|---|---|---|---|
| Dev (10 questions), qwen3p8-max, shipped | 29/30 | 6.0 s | 15.9k | 3.6¢ |
| Dev, glm-5p3-flash | 30/30 | 9.0 s | 16.6k | 0.3¢ |
| Dev, gpt-oss-120b | 20/30 | 8.3 s | 21.1k | 0.4¢ |
| Extra (11 of my own), qwen3p8-max, shipped | 30/33 | 4.6 s | 14.1k | 3.1¢ |
| Extra, glm-5p3-flash | 33/33 | 5.9 s | 11.9k | 0.2¢ |

Cost is at Fireworks list prices. Every run used the required sources and reached the hand-labelled pages; the shipped model always finished on its own, in 2.4 model calls on average. `scripts/check_quotes.py` finds 110 of the shipped model's 111 quotations verbatim on the cited page; a manual audit of `dev_answers.json` found one counting slip ("six offerings", five listed). The shipped system fails in three ways:

- **Grounding against the reference.** The one dev failure (q_025, one run in three): the reference credits Services with "recurring revenue from subscriptions", wording Apple's FY2025 10-K never uses, so a grounded answer omits it.
- **Definitions in notes.** One extra question fails every run: Other Bets is defined only in a financial-statement note, and the shipped model's answers never include it; glm-5p3-flash's do.
- **Length and noise.** The supply-chain answer runs about 600 words against a reference of under 50. Rounds on near-identical prompts scored 28 to 30, so 29/30 is a sample, and the extra questions came after I saw the dev set.

## Trade-offs

Complexity went where constraints are hard (read-only SQL, chunks inside one section, facts only from tool results); elsewhere I used simple approximations.

| Decision, and what it replaced | Evidence | Cost |
|---|---|---|
| Facts only from tool results, pages from in-text markers; not the model's memory or page ranges | 0 of 63 runs name anything absent from the sources; quotations on the cited page: 16 of 22 before the markers, 110 of 111 after | Loses reference wording the filing lacks |
| qwen3p8-max as the shipped agent, not a model at 1/13 the price | glm-5p3-flash scored 63/63 against 59/63, every quotation on its cited page, but ran 30% to 50% slower | 3.6¢ against 0.3¢ per question |
| Thinking on, not off | Same prompt: 28/30 against 27/30; off, one run looped for nine calls and 163k tokens | 1.5 s per question |
| Five excerpts per search, not three; no reranker | 11/15 against 12/15, and no token saving | 6k to 9k tokens per search |

Two things I got wrong. I compared agent models only after freezing the code, so the shipped default costs thirteen times more for no measured gain in accuracy; `FIREWORKS_MODEL` switches it. And chunks are sized from an assumed 5.7 characters per token, nominally 800 tokens. The logs disagree: a two-call SQL run puts the fixed prompt at 2.8k tokens per call, and removing two of those from a filings-only run leaves 1,270 tokens per prose excerpt and 1,750 per table-heavy one. Prompt tokens are 93% of the total, so excerpt size is the cost lever.

## What I would improve

- Switch the default to glm-5p3-flash after a manual audit like the shipped model's.
- Search Item 8 notes for definition questions, or widen candidates and rerank.
- Enforce a word budget on answers; cut prompt tokens with smaller excerpts and caching.
- Give the judge the cited excerpts, and build a held-out set with verified references.

## AI assistance

I designed the system and wrote the SQL tool, the filings tool and the agent loop myself, against test specifications that Claude Code drafted from my design and then used to review my code. The HTTP server, the UI and the evaluation harness were written by Claude Code under my direction. I reviewed and approved every commit. Claude Code also ran the model comparison and drafted this report and `docs/decisions.md`.

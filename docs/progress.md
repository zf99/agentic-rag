# Progress log: DeepSeek migration and the Deep Agent

Branch `deep-agent`, local commits only. Times are US Eastern (the machine's
clock). The Chinese version is `docs/zh/progress.md`.

## Summary (read this first)

_Work in progress. This section is rewritten at the end of every phase._

- Done so far: Step 0 (keys checked, FY2023 filings moved), Phase 0 (plan).
- Fireworks is unavailable (HTTP 412, the same error as the November
  suspension), so the judge moves to OpenAI. Nothing else depends on it.
- DeepSeek balance: CNY 40.05 at the start.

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

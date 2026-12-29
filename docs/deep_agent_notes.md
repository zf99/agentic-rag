# Deep Agent interview notes: where a constraint belongs, the prompt or the code

This covers the Deep Agent only, not the question-answering agent of the take-home.

Every number here was measured on this branch and can be checked against the files it
names: `runs/<id>/transcripts/lead.json`, `runs/<id>/run.json`, `runs/<id>/usage.json`.
The decision this grew out of is **D47** in `docs/decisions.md` (Chinese:
`docs/zh/decisions_D18_D47.md`). The Chinese copy of this file is
`docs/zh/deep_agent_notes.md`.

---

## 0. The claim, in one line

**Not every requirement written in a prompt should be promoted to an enforced rule in
code.** I have a counterexample, and I measured it.

This runs against the usual instinct — if you can guarantee it in code, don't leave it to
the model's goodwill. Here: the rule cannot be expressed by the mechanism, what the
mechanism would enforce is the opposite of the rule, and enforcing it would turn correct
behaviour into incorrect behaviour.

---

## 1. The facts: how the `write_todos` rule is broken

### Background

Step 1 of the lead prompt (`app/deep/prompts.py:411`):

> In your first turn, call write_todos (one item per step below) **together with** every
> independent `task` call: one financial_analyst call per company, and one filing_reader
> call per filing. Later, update the todo list only in the same turn as another tool call,
> **never in a turn of its own: every turn sends your whole context again.**

Two requirements: there must be a plan in the first turn, and no turn afterwards may exist
only to update the list.

### Measured over the 18 runs that have a Deep Agent lead (three old-loop ablations have none)

| | Result |
|---|---|
| Called `write_todos` in the first turn | **18 of 18** |
| Turns calling `write_todos` and no other tool | **13 turns, across 8 runs** |

Source: `runs/<id>/transcripts/lead.json`, the `tool_calls` list of each assistant message.

### The 13 fall into two unrelated groups

**Group one: 7 turns, in the two earliest runs** (`dev01-v1-aapl` 3, `dev02-v1` 4).
The model read "together with" as "then". Its own words, `dev02-v1` turn 1:

> I'll start by planning the work, **then** launch all independent calls in one turn.

It understood that the `task` calls belong in one turn — its second turn made all ten at
once. It simply lifted `write_todos` out as a step before them. From `dev03-v2-msft` on it
reads the same sentence as one message:

> I'll start by setting up the todo list and launching all independent subagent calls
> **together**.

**The sentence is byte-identical** across b4cab14, b36583e and 1a4eb0d (1a4eb0d only adds
the `{market_call}` placeholder). So the two readings are two samplings of one sentence,
not the result of an edit. It has not recurred in the 16 runs after `dev02-v1`.

**Group two: 6 turns, one per run, always the turn before the last, each marking every
item complete.** Step 4 asks for the list to be marked complete in the same turn as the
`revise_report` call that fixes the last problems — but that call's reply is what carries
the new check result. Marking in the same turn means stating a result the lead does not
have yet. `dev03-v2-msft` says it plainly:

> The report reads correctly after all fixes. Marking the work complete.

**Confirm first, then mark. The model is right; the instruction is what does not hold
together.**

---

## 2. Why nothing is enforced in code (three reasons, in this order)

### (a) `tool_choice` cannot express the rule

It can say four things: `auto`, `none`, `required` (call something, anything), or
`{"type":"function","function":{"name":"write_todos"}}` (call exactly this one).

The last is exclusive. My requirement is "`write_todos` **and** sixteen `task` calls in one
assistant message" — a constraint about a *combination*, which none of the four expresses.

**Pinning it forbids the very sixteen parallel calls the rule asks for. The mechanism
inverts the requirement it would enforce.**

This is the strongest of the three, because it is not "I judged it unnecessary" but "using
it would be wrong".

### (b) Check-and-send-back would reject the group that is right

The only way to express a combination constraint is after the fact: let the model answer
freely, inspect the returned `tool_calls`, and if `write_todos` is missing, append a
`HumanMessage` asking again (reusing the existing `MAX_SEND_BACKS` / `run.sent_back`
machinery).

That would reject group two — whose behaviour is correct. The only way to satisfy the
instruction there is to claim a result that has not arrived. **Enforcement would make it
lie.**

### (c) Group one no longer happens

Not once in the 16 runs after `dev02-v1`. Enforcement against it would be **code that never
runs**, yet still has to be read, maintained and explained.

### Aside: `tool_choice` is not reliable here anyway

The comment at `app/deep/limits.py:176` is an observation, not a guess:

```python
if message is not None and message.tool_calls:    # tool_choice="none" was not honoured
    message.tool_calls = []
```

With `tool_choice="none"` set, DeepSeek still emits tool calls, so the code strips them.
**The layer that actually holds is not the API parameter; it is your own post-processing.**

Use this detail as a credibility anchor in the interview — it is obviously from a real run,
not from documentation.

---

## 3. Cost: **do not use it as the main argument**

| | Figure |
|---|---|
| Total over the 8 runs concerned | 15.006 CNY |
| The 13 bare turns | **about 0.280 CNY, 1.9%** |
| The lead's prompt cache hit rate | **75% – 97%** |

So a bare turn is cheap — and **so is asking for the turn again**, because most of the
resent context is a cache hit.

**The cost argument fails in both directions.** I first said enforcement would be more
expensive than the defect; after computing it I withdrew that.

The trap: if the reason were "saving tokens", enforcement becomes *attractive* — "so spend
2% to stop it, isn't that a win?" and you have no answer.

Method: the per-turn figure is the lead's cost divided by its model calls. `usage.json`
keeps totals per agent, not per call, so this is an average, not the cost of those
particular turns. **State that limit yourself.**

---

## 4. The honest paragraph (worth more than the conclusion)

> If the prompts were not frozen I would change the wording, not the harness: "together
> with every independent `task` call" to "in the same assistant message as", and step 4 so
> that the list is marked complete after the check result rather than with it. It is not
> done because the prompt hashes (v1 `01c82f268a0a2e73`, v2 `6745ef67376928dc`) are
> recorded in every `run.json`, and keeping the comparisons of D40 and D45 would mean
> making all 18 runs again.
>
> **The freeze is the reason, not a judgement that the present wording is right.**

Two very different statements: "we weighed it and decided no fix was needed" is an alibi;
"I know the fix, the cost of redoing the runs is higher, so it stays and is written down"
is an account of the real situation. The second is more credible, and it incidentally shows
that you freeze baselines at all.

---

## 5. The fan-out design (the second thing worth telling)

### What turn 1 actually sent (`final-v2-prices-b`, trace `tr-bf5e1a32…`)

17 tool calls = **1 `write_todos` + 16 `task`**.

Note: not sixteen tools — **one tool, `task`, called sixteen times** with different
arguments.

```
 1. write_todos
 2-4.  financial_analyst   AAPL / MSFT / GOOGL
 5.    financial_analyst   Comparison task: all companies
 6.    financial_analyst   Market task: share prices and earnings releases
 7-17. filing_reader       one per filing, 11 of them
```

### The split is computed from `scope`, not invented by the model

```
analysts = companies + (comparison ? 1 : 0) + (prices ? 1 : 0)
readers  = filings
```

No deviation in 18 runs:

| Configuration | analyst / reader | Total |
|---|---|---|
| v1, 3 companies, 6 filings | 4 / 6 | 10 |
| v2, 3 companies, 11 filings | 4 / 11 | 15 |
| v2 with prices | 5 / 11 | 16 |
| MSFT only, 4 filings | 1 / 4 | 5 |
| AAPL only with prices | 2 / 4 | 6 |
| AAPL only, 2 filings | 1 / 2 | 3 |

The three repetitions (`final-v1-a/b/c`) split identically.

**Fixed skeleton, free interior**: what the model decides is what each `filing_reader`
searches for, which pages it reads, which sentence is worth a `verify_quote` — and the one
extra `task` the lead sent in turn 4 after judging something was still missing.

### What parallelism buys (`final-v2-prices-b`)

| | Time |
|---|---|
| 17 subagents, durations summed (serial) | 733.4 s ≈ 12.2 min |
| Actual | 236.5 s ≈ 3.9 min |
| Factor | **3.1×** |

Shortest subagent 14.3 s, longest 97.1 s.

### I flattened a dependency edge on purpose ← say this

The comparison task **could** have been a downstream node waiting on the three company
analyses. I gave `financial_analyst` `run_sql` so the comparison queries the database
itself, which makes it a peer of the other three with nothing to wait for.

**The task does not lack dependencies; I put the join in one place, the lead** (D27: the
lead has no data tools, each subagent has the least it needs).

Do not say "my task was simple, so there were no dependencies" — that turns a design
decision into a missing capability.

---

## 6. The layering rule: by verifiability, not by importance

| Can it be computed? | Can it be checked cheaply? | What to do | Example here |
|---|---|---|---|
| Yes | — | **Don't ask the model, compute it** | the todo list (scope knows it); `--companies TSLA` is refused before any model call |
| No | Yes | Let the model do it, check in code | `check_report` verifies every figure against the evidence id it cites; `verify_quote` verifies a quotation is verbatim on the cited page |
| No | No | Prompt only, then **measure** | "no causal sentences of its own" |

The middle row is where the engineering is, and it is what the Deep Agent's 6–8× cost buys.

**Many "how do I make the model comply" questions have the answer "the model should not be
asked this".**

The rule is not a dogma: the todo list is "computable, and letting the model emit it buys
nothing", so it can be seeded directly; the fan-out is "computable, but letting the model
emit it buys something else" (the results return to the lead's context, where it can send
follow-ups), so it stays. **It depends on what hangs off it downstream.**

---

## 7. What the multi-agent structure actually bought (ablation)

| | Data | Table cells right | Quotations verbatim | Rubric | Cost CNY |
|---|---|---|---|---|---|
| Single loop (as built) | v1 | 249/285 | 63/72 | 3/6 | 0.39 (cut off at the output limit) |
| Single loop (raised limits) | v1 | 285/285 | 64/70 | 5/6 | 0.44 |
| Single loop (raised limits) | v2 | 870/870 | 63/73 | 5/6 | 0.71 |
| **Deep Agent** | v1 | 285/285 | 75/75 | 6/6 | 3.42 |
| **Deep Agent** | v2 | 870/870 | 93/93 | 6/6 | 4.29 |

**One loop, no subagents, got every table cell right for one sixth to one eighth of the
cost.**

The extra cost bought: every quotation verified on its page (93/93 against 63/73), an
evidence id behind every figure, more reading (129 searches against 27), and no causal
sentence of its own (both single-loop reports fail that rubric criterion).

So the claim is not "complex tasks need multiple agents" but:

> The multi-agent structure is not there to get the work done — one loop gets it done. It
> is there to make every step checkable. I measured the difference, 6 to 8×, and then
> judged whether that price was worth paying.

---

## 8. How it would be done in production (for the follow-up question)

### Principle

**The model answers "what work exists", the code answers "in what order".** The model has
no global view — each turn it sees only its own context — and is bad at scheduling.

### Static versus dynamic fan-out

| | How many tasks at the next level | Example |
|---|---|---|
| Static (mine) | known before the run | 11 filings → 11 readers |
| Dynamic (the real difficulty) | **depends on the previous level's output** | "read the contract, find every vendor named, then look each one up" |

Dynamic fan-out cannot be flattened. The approach: **parallel within a level, scheduled
between levels by code**.

```
level 0 in parallel → collect structured results (not prose)
    ↓
code computes level 1 from them (the model does not decide this)
    ↓
validate (cycles, duplicates, caps, allow-list) → level 1 in parallel
```

Two points that matter: **structured output** (the next level must not parse prose) and
**code computes the next level** (the model reports what it found, not how many tasks
follow). Plus a cap: the next level's task count needs an upper bound.

### Partial failure is the hard part, not ordering

Two strategies: fail fast (trades, orders) or degrade and continue (reports, analysis).
The rule either way: **never let a downstream step run silently on a missing input.**

I implemented degrade-and-continue, in four places:

| Where | What |
|---|---|
| `limits.py:250` | a subagent crash returns a `SUBAGENT_FAILED` ToolMessage instead of raising |
| `limits.py:236` | no budget left returns `TASK_REFUSED`, telling the lead to finish with what it has |
| `limits.py:111` | `run.incomplete` collects all of it |
| `report.py:136` | `finalise_report` prepends an INCOMPLETE banner saying which parts are missing |

**But say this out loud: across 21 runs, `failed_tasks` = 0 and `refused_tasks` = 0 — this
branch has never actually fired.** The two runs marked INCOMPLETE were marked for other
reasons (`abl-v1-oldloop` cut off at the output limit, `final-v2-1` ended before the report
file was written).

> Degradation code is the one kind of code you cannot know is correct unless you trigger it
> deliberately. The happy path is verified on every run; the failure path is verified on
> none until you inject a fault.

### Three real sources of "stuck on each other"

| Source | Guard |
|---|---|
| A genuine cycle in the plan | catch it in validation and refuse to run — milliseconds |
| The model looping while scheduling | a hard cap, `max_task_calls = 40` → `TASK_REFUSED`; plus a duplicate-call guard (the question-answering agent has one, D11) |
| Contention on a shared resource | **one writer per artifact**: subagents may write only `/notes/**`, `/report.md` belongs to the lead, and `revise_report` holds a `write_lock` |

The third is the nastiest: it does not raise, it just produces a wrong result. Under
parallel execution, single-writer ownership matters more than any scheduling strategy.

### "The data changes" is two different problems

- **Between runs** (a new filing appears): recompute `scope`; no dependency problem.
- **During a run**: the real one — subagent 3 and subagent 11 see different numbers, the
  report contradicts itself, and you cannot tell afterwards.

**The answer is a snapshot with a pinned version, and I did that**:
`data/v2/manifest.json` records per file the source URL, download time, row count, first
and last date and SHA-256; the prices record a cutoff of `2026-12-21`; `run.json` records
`git_commit` and `prompt_sha256`.

> Don't let an agent read something that moves; let it read a version that is pinned.

### When both apply

Idempotency keys, per-node retry with backoff (distinguishing retryable from not),
addressable intermediate results (resume rather than restart), and **fault injection**.

---

## 9. How to read the trace (a mistake I made)

MLflow records **one `tools` span per tool call**, not one per `ToolNode` execution. So
sixteen parallel `task` calls plus the `write_todos` beside them appear as **seventeen
sibling `tools` spans at the same depth**.

**Span duration and depth do not separate turns.** I argued that a 26 ms span cannot
contain a 54 s child, therefore different turns — and that was wrong.

How to read it:

- **A turn is one `model` span at the lead's own depth plus the `tools` spans under it**
- `TodoListMiddleware.after_model` appears once per turn and marks the same boundary
- The `model` spans inside a long `tools` span are two levels deeper, inside
  `task` > `<subagent>`; they are that subagent's own loop, not the lead's turns
- A trace maps to its run through `mlflow.trace_id` in `run.json`

---

## 10. The 90-second version

1. **Open with the counterintuitive result**: here I did *not* add enforcement, even though
   the prompt rule is broken 13 times.
2. **Give the three criteria**: the mechanism cannot express it (pinning `tool_choice`
   forbids the 16 parallel `task` calls); enforcement would turn right behaviour into wrong
   (waiting for the check result before marking complete is correct); and the remaining
   group no longer happens.
3. **Drop the credibility anchor**: `tool_choice="none"` is not honoured by DeepSeek, so the
   code strips `tool_calls` itself.
4. **Land on the layering table**: compute what can be computed, check what can be checked,
   prompt-and-measure the rest.
5. **Name the gap**: the degradation path is written but has fired zero times; unit tests
   only.

**The criteria are portable**: has it been violated? is the violation expensive? does the
enforcement mechanism conflict with the requirement itself? Here: yes, 13 times; no, 1.9%;
yes, it conflicts.

---

## 11. Not done — admit these if asked

- Fault injection: the degradation path has never been verified for real.
- Whether the scripted model in `tests/deep_fakes.py` covers the subagent-crash branch —
  **check before claiming it**, do not go from memory.
- The 13 bare turns have no DL number of their own (the series in
  `docs/deep_agent_debug_log.md` ends at DL-34); the observation lives only in D47's
  **Seen.** bullet.

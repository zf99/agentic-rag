# Deep Agent walkthrough

What `create_deep_agent` adds to a tool-calling loop, shown on this project:
a research report on Apple, Microsoft and Alphabet written by a lead agent
and three kinds of subagent. Every number below comes from a run that is in
the repository. Points that come up in interviews are marked **Interview:**.
The Chinese version is `docs/zh/deep_agent_walkthrough.md`.

Where things are:

| What | Where |
|---|---|
| The report to read | `runs/final-v2-prices-b/report.md` (Chinese: `docs/zh/report_final-v2-prices-b.md`) |
| How the agent is assembled | `app/deep/agent.py` (about 150 lines) |
| Prompts, generated from the data in scope | `app/deep/prompts.py` |
| Budgets, metering, cut-off recovery | `app/deep/limits.py` |
| Evidence log and data tools | `app/deep/evidence.py`, `app/deep/tools.py` |
| Checks the agents can call | `app/deep/checks.py`, `app/deep/review.py` |
| Evaluation the agents never see | `app/deep/truth.py`, `app/deep/facts.py`, `app/deep/rubric.py` |
| One table of all runs | `eval/deep_agent_runs_r2_q2.md`, `eval/deep_agent_cost_and_depth.md` |
| The story of any run | `python scripts/describe_run.py runs/<run_id>` |
| Decisions and what went wrong | `docs/decisions.md` (D24 to D46), `docs/deep_agent_debug_log.md` |

Contents: 1. the loop we started from; 2. what `create_deep_agent`
assembles; 3. the four additions (planning, file system, subagents, context
isolation); 4. what this project adds on top; 5. one real run; 6. the trace
in MLflow; 7. evaluation; 8. the ablations; 9. what went wrong; 10. interview
questions; 11. limits.

---

## 1. The starting point: one loop

The take-home agent (`app/agent.py`) is the smallest thing that deserves the
name. One conversation, two read-only tools (`run_sql`, `search_filings`),
and a loop:

```
messages = [system, user]
repeat at most 8 times:
    reply = model(messages, tools)
    if reply has no tool call: return reply          # the answer
    run each tool call, append the results to messages
force one last reply with tools switched off        # decision D8
```

Everything the model has seen stays in `messages`, and every model call sends
all of it again. That is fine for a question: on the dev set the agent needs
two to four model calls, about 15,000 tokens and 4 seconds per question, and
passes 25 of 30 runs on `deepseek-flash` (`eval/dev_phase4_summary.md`).

It stops being fine for a report. The report of section 5 rests on 40 SQL
results and 131 searches of 3,600 to 7,200 tokens each (640,000 tokens of
excerpts, counted with OpenAI's `cl100k` tokenizer). In one conversation all
of that is sent again on every call, and one final reply must hold 46,000
characters of report.

**Interview: what is an agent?** A model that chooses its next action in a
loop, with tools, until it decides it is done. The harness is everything
around the model: the loop, the tools, what goes into the context, when it
must stop. "Deep agent" is a name for a harness with four extra parts:
a plan, a file system, subagents, and a long, detailed system prompt.

---

## 2. What `create_deep_agent` assembles

`create_deep_agent` (package `deepagents`, here 0.7.54) returns a compiled
LangGraph graph. It is LangChain's `create_agent` (a model node and a tool
node in a loop) plus a stack of **middleware**. A middleware can add tools,
add state, and wrap every model call and every tool call. That one
mechanism carries all four additions.

Read from the installed source (`deepagents/graph.py`), the default stack of
the main agent is:

| Middleware | What it adds | In this project |
|---|---|---|
| `FilesystemMiddleware` | tools `ls`, `read_file`, `write_file`, `edit_file`, `delete`, `glob`, `grep`, and `execute` on a sandbox backend | replaced by our own instance with three of them (below) |
| `SubAgentMiddleware` | the `task` tool, one compiled agent per subagent spec | three specs; the built-in `general-purpose` subagent is switched off |
| summarization | compacts old messages at 85% of the model's input window and offloads them to a file | never triggered: the window is 1,048,576 tokens and the largest request of any run was 97,263 |
| `PatchToolCallsMiddleware` | repairs a history in which a tool call has no reply | kept |
| prompt caching, memory, skills, human-in-the-loop | cache markers for Anthropic, Bedrock, Fireworks and OpenAI models; `AGENTS.md` memory; skill folders; approval interrupts | not used (DeepSeek caches a repeated prefix by itself; no memory, no skills, no interrupts) |
| `TodoListMiddleware` | the `write_todos` tool | **not** in the default stack of 0.7; added by us |

The whole assembly of this project is one call per mode. For the default
mode it is (shortened from `app/deep/agent.py`):

```python
create_deep_agent(
    model=lead_chat,                                   # DeepSeekChat, thinking on
    tools=[check_report, revise_report],               # the lead has no data tools
    system_prompt=prompts.lead_prompt(scope),
    middleware=[TodoListMiddleware(),
                FilesystemMiddleware(backend=backend, tools=["ls", "read_file", "write_file"]),
                DraftCheckMiddleware(checker.lint),    # ours: checks after every write of the draft
                RunMiddleware(run)],                   # ours: budgets, metering, cut-off recovery
    subagents=[analyst_spec, reader_spec, checker_spec],
    permissions=LEAD_PERMISSIONS,                      # write only /report.md and /notes/**
    backend=FilesystemBackend(root_dir=run_dir, virtual_mode=True),
    name="lead")
```

A subagent is a dictionary (`SubAgent`): `name`, `description` (what the lead
reads when it chooses), `system_prompt`, `tools`, `model`, `middleware`,
`permissions`, and optionally `mode`.

```mermaid
flowchart TD
    U[request: companies, dataset] --> L
    subgraph run["runs/&lt;run_id&gt;/  (the only place the agents can write)"]
        L["lead<br/>write_todos, task, ls/read_file/write_file,<br/>check_report, revise_report<br/>no data tools"]
        A["financial_analyst x5<br/>run_sql"]
        R["filing_reader x11<br/>search_filings, verify_quote<br/>one filing per call"]
        C["fact_checker x1<br/>check_report, get_evidence,<br/>run_sql, verify_quote"]
        N[("notes/*.md")]
        D[("report.md")]
        E[("evidence.jsonl<br/>written by the tool wrapper only")]
    end
    L -- "task(description)" --> A & R
    A & R -- "summary (2,000 to 8,000 chars)" --> L
    A & R --> N
    L --> D
    L -- "task: Check /report.md" --> C
    C -- "list of problems" --> L
    A & R & C -. every data call gets an id .-> E
    D -. checked after every write .-> L
```

**Interview: what is middleware in LangChain 1.x?** A class with hooks around
the agent loop: `before_agent`, `before_model`, `wrap_model_call`,
`wrap_tool_call`, `after_model`, plus optional tools and state fields. `create_agent` composes
them in order. It replaces the older habit of subclassing the agent or
writing a custom graph for every variation. In this project budgets, the
search window, the draft check and the cut-off recovery are four small
middleware classes, and none of them needed a change to the graph.

---

## 3. The four additions

### 3.1 Planning: `write_todos`

**What it is.** A tool that stores a list of `{content, status}` items in
the agent's state and returns it. Nothing executes the list. It is a
scratchpad that the model writes for itself, and that the harness and the
reader can see.

**Here.** The lead's prompt gives a fixed procedure (gather, write, fix,
fact-check, close) and asks for one todo item per step. In the real run of
section 5 the lead wrote six items and updated them twice.

**What it bought.** Visibility: `todos.json` shows where a run was when it
stopped. Adherence is harder to attribute, because the same procedure is in
the prompt.

**What it cost.** A model call. A turn that only updates the list sends the
whole context again for nothing (DL-16: four of the lead's 22 calls in the
first three-company run). The prompt now says: update the list in the same
turn as another tool call. One such turn remains in most runs: the last
update, just before the closing note.

**Interview: does the todo list make the agent plan?** No. Planning is the
model's; the list makes the plan explicit, persistent across turns and
inspectable. Its value grows with the length of the task and falls when the
procedure is already fixed by the prompt, as it is here.

### 3.2 A file system

**What it is.** File tools on a pluggable **backend**. The default backend
keeps files in the graph state (virtual, gone with the thread). A
`FilesystemBackend` maps them to a directory on disk; others map them to a
store or a sandbox. Files serve two purposes: an agent can put large
material somewhere other than its context, and agents can hand work to each
other without passing it through a message.

**Here.**

- `FilesystemBackend(root_dir=runs/<run_id>, virtual_mode=True)`: the
  agents see `/report.md` and `/notes/...`; paths cannot leave the run
  directory.
- Tools offered: `ls`, `read_file`, `write_file` (the analyst and the
  readers get no `ls`). Not offered to anyone: `execute` (no shell),
  `delete`, `glob`, `grep`, `edit_file` (see below).
- Permissions, first match wins: reading `/evidence.jsonl` is denied;
  writing is allowed for `/report.md` and `/notes/**` (lead) or `/notes/**`
  (subagents) and denied everywhere else. The evidence log and the usage
  file are written by the harness and cannot be touched by an agent.
- Each subagent writes its full result to `notes/` and returns a short
  summary. The lead writes the report once with `write_file`.

**What went wrong.** deepagents refuses parallel `edit_file` calls on one
file, so eight corrections took eight model calls (DL-15). The lead now has
one tool of ours, `revise_report(edits)`, that applies all corrections in
one call and returns the check result. The fact checker of the first trial
read the evidence log through `read_file`, slice by slice: 67 calls and 3.2
million tokens (DL-11); hence the deny rule and a compact
`get_evidence(ids)` tool.

**Interview: why give an agent a file system?** Context offloading and
hand-off. A tool result of 8,000 tokens that the agent may need later costs
8,000 tokens on every later call if it stays in the conversation, and
nothing if it is in a file with a one-line pointer. **Interview: how do you
make that safe?** Confine the root, offer only the operations needed, deny
by path, and keep the files that prove what happened (evidence, usage)
outside the agents' write access.

### 3.3 Subagents: the `task` tool

**What it is.** `task(description, subagent_type)` runs another agent to
completion and returns its last message as the tool result. The lead sees
only that message. Several `task` calls in one turn run in parallel.

**Here.** Three declarative subagents, each with the least it needs (D27):

| Subagent | Tools | One call does | Model-call cap |
|---|---|---|---|
| `financial_analyst` | `run_sql` | the fixed tables of one company, or the comparison, or the share-price tables | 18 |
| `filing_reader` | `search_filings`, `verify_quote` | one 10-K filing: strategy, AI, investment, risks, segment drivers, each with a verified quotation | 12 |
| `fact_checker` | `check_report`, `get_evidence`, `run_sql`, `verify_quote` | the finished draft: what the deterministic checks cannot see | 22 |

The lead has **no data tools**. It cannot answer from its own SQL; it must
delegate, and it must write from what comes back.

**Things the library does that you should know.**

- It adds a `general-purpose` subagent with all of the lead's tools unless a
  harness profile disables it. With it the lead can route around the
  specialists (DL-10). It is switched off here.
- The lead writes the task description. If the prompt lets it, it rewrites
  the task and the result comes back in another shape (DL-20: a comparison
  table that passed every check and was not the table specified). The task
  wording is now fixed in the lead's prompt ("Company task: Apple (AAPL).")
  and the layouts live in the subagent's prompt.
- A subagent's reply is free text. One reader shortened citations to
  "(p. 3)" (DL-17). The format the lead needs is stated in the reader's
  prompt, and the checks catch what slips.

**Interview: when do you use a subagent instead of a tool?** When the work
needs its own loop (several model calls with intermediate results that the
caller does not need), when it can run in parallel with other work, or when
it needs a different prompt and a smaller tool set. A subagent is a tool
whose implementation is an agent.

### 3.4 Context isolation

**What it is.** In the default mode, `isolated`, a subagent starts from its
own system prompt and the task description. It sees nothing of the lead's
conversation, and the lead sees nothing of the subagent's except the reply.

**The numbers, from the run in section 5.** The eleven readers used
1,484,933 tokens in 67 model calls. What entered the lead's context from
them was eleven summaries, 49,777 characters in all, about 12,000 tokens.
The lead's seven model calls averaged 47,600 prompt tokens.

**Isolation between agents is half of it. Inside a subagent the same problem
returns.** A reader that keeps twelve search results in its conversation
sends about 60,000 tokens of excerpts on every call. The first trial used
864,000 tokens to read one filing (DL-11). `SearchWindowMiddleware`
(`app/deep/context.py`) shows the excerpts of a search to the model once, in
the call right after the search, and replaces them by a stub (id, query,
pages) in every later request. The reader's prompt says so, and tells it to
verify what it wants to keep in that same turn. A reader now uses 108,000
to 201,000 tokens per filing.

**What that saves, measured.** Replaying the transcripts of the run in
section 5 without the window: the readers would have sent 1.9 million more
tokens, and the run would be about 4.5 million tokens instead of 2.6
million. In money, at DeepSeek's price for cached input, those 1.9 million
tokens are CNY 0.04, and the window itself costs CNY 0.02 in stubs that are
sent uncached. So here it saves tokens (which the run's budget counts) and
context length (which the model has to read), and almost no money. On a
provider that charges the full price for re-sent input the same tokens
would be CNY 1.90, nearly the price of the run again (D29 found the same
on the first trial). Sizes of tool results in this document are counted
with `cl100k`; DeepSeek's own count of the same text is within 3% (checked
against the prompt sizes of the readers' first two calls in the trace).

**`fork`: the other mode.** With `mode: "fork"` (marked experimental in
0.7.54) the subagent continues the lead's conversation: same system prompt
as the lead (so the provider's prompt cache is reused), the lead's messages
up to the `task` call, then one message that holds a preamble ("you are the
subagent that was just invoked"), the subagent's own instructions and the
task. Read from the source and tested offline
(`tests/test_deep_agent.py::test_fork_mode_hands_a_subagent_the_leads_conversation_and_puts_its_own_instructions_in_the_task`).
Section 8 has the measured difference.

**Interview: what does context isolation buy?** Three things, and they are
separate: (1) capacity, when the material is larger than the window;
(2) cost and attention, because the lead's later calls do not carry what the
subagent read; (3) parallelism, because isolated contexts do not depend on
each other. **Interview: what does it cost?** The subagent knows only what
the task description says, so a vague description gives a vague result; and
the lead knows only the summary, so anything the summary drops is gone
unless it is in a file.

---

## 4. What this project adds on top of the library

None of this is in `deepagents`. It is the part that makes the output
checkable.

- **An evidence log (`app/deep/evidence.py`, D26).** The wrapper around
  `run_sql`, `search_filings` and `verify_quote` writes every call with its
  full result to `evidence.jsonl` and starts the reply with an id:
  `[E012] {...}`. The report cites the id after every figure and quotation.
  Figures are rounded in SQL, so the number in the report is a value in a
  query result, not arithmetic done by the model.
- **Deterministic checks inside the loop (`app/deep/checks.py`, D30).** After
  every write of `/report.md` the reply carries the result of the checks:
  every figure is in the evidence it cites, every quotation is verbatim on
  the page it cites, the headings and the table layouts are the ones
  specified. The layout check names a missing table, row or column and never
  a value (D36), so the agent cannot copy an answer from the checker.
- **Budgets with a forced wrap-up (`app/deep/limits.py`, D28).** One
  `RunMiddleware` for all agents: 6,000,000 tokens, 45 minutes, 40 `task`
  calls, a cap on model calls per agent. When a limit is reached the agent
  gets one more call with tools switched off and writes from what it has;
  the report is then marked INCOMPLETE. No run of the final configurations
  reached a limit.
- **Cut-off recovery (D39).** DeepSeek counts reasoning tokens inside
  `max_tokens`. A lead that drafted the report in its reasoning was cut off
  in the middle of the `write_file` call; the tool call did not parse, a
  reply without a tool call ends an agent loop, and the run ended "normally"
  with no report after CNY 3.57 (DL-21). The middleware now asks again when
  a reply ends with `finish_reason: length`, and the lead cannot end before
  `report.md` exists.
- **Continuing a run.** `--continue-from runs/<run_id>` starts the lead from
  the saved state of another run. The cut-off run above was finished for
  CNY 0.72 instead of being repeated.
- **Thinking mode with tools (`app/deep/model.py`, D24).** DeepSeek returns
  HTTP 400 if an earlier assistant message of a tool conversation comes back
  without its `reasoning_content`. `langchain_deepseek.ChatDeepSeek` stores
  the field and does not send it back, so `DeepSeekChat` restores it on
  every request.
- **Tracing (D31).** `mlflow.langchain.autolog()` into a local SQLite store.
  LangSmith is switched off by environment variable before LangChain is
  imported.

**Interview: how do you stop an agent?** In layers, none of which relies on
the model: a recursion limit on the graph, a cap on model calls per agent, a
token budget, a wall clock, a cap on delegations. When one is reached, do
not raise: give the agent one last call without tools and take what it has,
marked as incomplete. **Interview: what is the difference between this and
durable execution?** Continuing from a saved state is not crash recovery. A
LangGraph checkpointer saves the state after every step, so a process that
dies can resume from the last step; this project saves the state at the end
of a run only (D39 says so).

---

## 5. One real run

`runs/final-v2-prices-b`, 22 December 2026: Apple, Microsoft and Alphabet on
the extended data (statements FY2019 to FY2026, eleven 10-K filings, share
prices to 21 December 2026). 2,579,810 tokens, 103 model calls, 3.9 minutes,
CNY 2.03. The tables below are from the output of
`python scripts/describe_run.py runs/final-v2-prices-b` (the tools column
leaves out the one `write_file` with which each subagent saved its note).

### 5.1 The plan

The lead's first reply wrote the list and started the work in the same turn:

1. Launch all financial_analyst and filing_reader tasks
2. Collect subagent replies and read notes where needed
3. Write the full draft to /report.md
4. Fix check_report problems with revise_report until CLEAN
5. Run fact_checker and fix its problems
6. Mark todos complete and give closing note

It updated the list twice: once in the turn that started the fact checker,
and once on its own before the closing note.

### 5.2 The lead's seven turns

| Turn | Tool calls | Reasoning (chars) | Returned into its context (chars) |
|---|---|---|---|
| 1 | `task` x16, `write_todos` | 206 | 77,067 |
| 2 | `write_file` (/report.md, 46 KB) | 34,699 | 1,098 |
| 3 | `revise_report` | 1,489 | 264 |
| 4 | `task` (fact checker), `write_todos` | 157 | 2,873 |
| 5 | `revise_report` | 0 | 264 |
| 6 | `write_todos` | 0 | 533 |
| 7 | none: the closing note | 0 | 0 |

Seven model calls for the lead. Turn 1 fans out everything that does not
depend on anything else. Turn 2 is the only expensive one: the lead reads
77,000 characters of summaries and writes the whole report in one call.

### 5.3 The seventeen subagent calls

| Subagent | Task (as the lead wrote it) | Start | Duration | Model calls | Tokens | Cache hits | CNY | Tools | Returned (chars) |
|---|---|---|---|---|---|---|---|---|---|
| filing_reader | Read the AAPL FY2023 10-K. | +0 s | 37 s | 6 | 123,518 | 38% | 0.117 | verify_quote x26, search_filings x12 | 4,498 |
| filing_reader | Read the AAPL FY2024 10-K. | +0 s | 52 s | 7 | 156,296 | 48% | 0.138 | verify_quote x35, search_filings x12 | 3,811 |
| filing_reader | Read the AAPL FY2025 10-K. | +0 s | 36 s | 6 | 124,293 | 40% | 0.114 | verify_quote x36, search_filings x11 | 3,671 |
| filing_reader | Read the AAPL FY2026 10-K. | +0 s | 37 s | 6 | 127,072 | 37% | 0.123 | verify_quote x26, search_filings x12 | 5,053 |
| filing_reader | Read the GOOGL FY2023 10-K. | +0 s | 47 s | 6 | 136,768 | 39% | 0.139 | verify_quote x40, search_filings x12 | 3,939 |
| filing_reader | Read the MSFT FY2023 10-K. | +0 s | 51 s | 6 | 145,098 | 40% | 0.145 | verify_quote x39, search_filings x12 | 5,158 |
| filing_reader | Read the MSFT FY2024 10-K. | +0 s | 33 s | 6 | 120,836 | 36% | 0.112 | verify_quote x25, search_filings x12 | 4,843 |
| filing_reader | Read the MSFT FY2025 10-K. | +0 s | 46 s | 6 | 144,920 | 40% | 0.140 | verify_quote x35, search_filings x12 | 5,407 |
| filing_reader | Read the MSFT FY2026 10-K. | +0 s | 49 s | 6 | 145,059 | 40% | 0.142 | verify_quote x38, search_filings x12 | 4,832 |
| financial_analyst | Company task: Alphabet (GOOGL). | +0 s | 52 s | 4 | 86,363 | 91% | 0.087 | run_sql x10 | 8,040 |
| financial_analyst | Company task: Apple (AAPL). | +0 s | 54 s | 6 | 116,981 | 93% | 0.084 | run_sql x6 | 5,971 |
| financial_analyst | Company task: Microsoft (MSFT). | +0 s | 32 s | 4 | 68,626 | 91% | 0.056 | run_sql x11 | 7,255 |
| financial_analyst | Comparison task: all companies. | +0 s | 23 s | 3 | 48,949 | 92% | 0.038 | run_sql x2 | 3,139 |
| financial_analyst | Market task: share prices and earnings releases. | +0 s | 14 s | 4 | 47,459 | 94% | 0.021 | run_sql x6 | 2,360 |
| filing_reader | Read the GOOGL FY2024 10-K. | +14 s | 37 s | 6 | 133,865 | 38% | 0.127 | verify_quote x40, search_filings x12 | 4,612 |
| filing_reader | Read the GOOGL FY2025 10-K. | +23 s | 37 s | 6 | 127,208 | 37% | 0.121 | verify_quote x34, search_filings x12 | 3,953 |
| fact_checker | Check /report.md. | +131 s | 97 s | 8 | 364,070 | 88% | 0.159 | run_sql x5, get_evidence x4, check_report, read_file, ls | 2,340 |

What to see in this table:

- **Parallelism.** The sixteen calls of turn 1 add up to 636 seconds of work
  and were all done 60 seconds after the first of them started. Two readers
  started 14 and 23 seconds late, exactly when the two shortest calls ended:
  14 calls ran at once and two waited. That matches Python's default thread pool
  (`cpu_count + 4` workers, 10 cores here), on which LangGraph runs the
  tool calls of one turn. Over the whole run, 784 seconds of model time fit
  in 236 seconds of wall clock.
- **Compression.** A reader consumed about 135,000 tokens and returned 3,700
  to 5,400 characters. The full result is in `notes/` (8 to 12 KB per
  filing) for anyone who wants it.
- **Cache hits differ by role.** The analyst's calls are 91 to 94% cache
  hits: a long fixed prompt and small results. A reader's are 36 to 48%:
  most of what a reader sends is excerpts it sees for the first time, and
  the search window has removed the old excerpts that would have been the
  cache hits. A low share of cache hits is not a fault here; it is what is
  left when the re-sent text is gone.
- **Where the money went.** Readers CNY 1.42 of 2.03 (70%); analyst 0.29;
  lead 0.17; fact checker 0.16. By kind of token: output CNY 1.09 (of which
  reasoning 0.49), input seen for the first time 0.91, cached input 0.03.

### 5.4 Files written

`notes/financials_AAPL.md`, `financials_MSFT.md`, `financials_GOOGL.md`,
`financials_comparison.md`, `market.md` (the analyst); eleven
`notes/filing_<TICKER>_FY<year>.md` (the readers); `notes/fact_check.md` (the
fact checker); `report.md` (the lead, 46,301 bytes, 29 tables). Written by
the harness: `evidence.jsonl` (545 records), `usage.json`, `todos.json`,
`run.json`, `checks.json`, `transcripts/`.

### 5.5 The draft, the checks, the fact checker

| At | Asked by | Trigger | Result | Figures supported | Quotations verbatim on page |
|---|---|---|---|---|---|
| 136 s | lead | write_file | 4 PROBLEMS | 1129/1133 | 64/64 |
| 140 s | lead | revise_report | CLEAN | 1132/1132 | 64/64 |
| 143 s | fact_checker | check_report | CLEAN | 1132/1132 | 64/64 |
| 241 s | lead | revise_report | CLEAN | 1132/1132 | 64/64 |

The first draft had four problems: three figures in one sentence without an
evidence id ("Dividends paid are 0.0 through FY2023, then 7.4 in FY2024 and
10.0 in FY2025."), and the factor "100 x" of a formula read as a figure (a
false alarm of the checker, fixed afterwards, DL-31). One `revise_report`
call cleared them.

Then the fact checker, in its own context, looked for what the checks cannot
see. It confirmed the summary, the comparison and the price section against
the evidence, and listed two problems, both claims about what a filing does
**not** say:

> AAPL "Management on AI" bullet 1: the clause "without naming artificial
> intelligence as a product line" is a claim about what the FY2023 filing
> does not say and is not backed by the adjacent quotation (E366 only gives
> the Item 1 business description) [...] — PROBLEM.

A deterministic check cannot find that: the quotation next to the sentence
is verbatim and on the right page. The lead removed both claims in turn 5.

### 5.6 What the result was measured against

1,132 of 1,132 figures are in the SQL result they cite; 64 of 64 quotations
are verbatim on the page they cite; **931 of 931 table cells equal values
recomputed from the database by separate code**; 20 of 20 applicable facts
from the gold question sets agree; the rubric judge passes 7 of 7 criteria.
A second run of the same configuration (`final-v2-prices-a`) has the same
931 cells, digit for digit (`eval/stability_v2.md`).

---

## 6. The trace in MLflow

From the project root (the store `mlflow.db` is local and not committed):

```bash
.venv/bin/mlflow ui --backend-store-uri sqlite:///mlflow.db
```

Open http://127.0.0.1:5000, then Experiments, `deep_agent_reports`, Traces.
Each report run is one trace named after its run id; `run.json` holds the
trace id. The root span is the lead's graph. Under it: one span per model
call (`DeepSeekChat`), one per tool call; a `task` span contains the whole
subagent graph with its own model and tool spans, so the sixteen parallel
calls of turn 1 appear as sixteen sibling subtrees that overlap in time. The
trace of this run has 1,434 spans.

What the trace is good for: the exact messages of any model call, the
timeline, and recovering state (the cut-off run of D39 was continued from
the output of its root span). What it is not good for: totals per agent and
cost, which is why `usage.json` exists.

**Interview: why not LangSmith?** A constraint of this task (no external
service). The general point: tracing is an OpenTelemetry-style tree of
spans, and LangChain's callbacks feed any backend; pick one and learn to read
a trace, because a trace is how you debug an agent.

---

## 7. How the report is evaluated

Five layers, in the order in which they can be trusted (D30, D38, D41).

| Layer | What it checks | Who sees it | Can it be wrong? |
|---|---|---|---|
| 1. Checks against the run's own evidence (`checks.py`) | every figure is in the SQL result it cites; every quotation is verbatim on the cited page; headings and table shapes | the agents, after every write | passes partly by construction: the agent chose what to cite |
| 2. Recomputed tables (`truth.py`) | every cell of the fixed tables against values computed again from the raw database rows in plain Python; the share-price tables from the price rows and the filing times | nobody during the run | only if the second computation shares a bug with the data |
| 3. Facts from the gold question sets (`facts.py`) | 29 facts the take-home's gold answers state (Apple's FY2025 revenue, the fastest grower, ...) | nobody during the run | no model involved |
| 4. Rubric judge (`rubric.py`, `gpt-6-luna`) | coverage, comparison, limits stated, no advice, no causal claim, cutoff stated, price section descriptive | nobody during the run | yes; so it is tested first on damaged copies |
| 5. Stability (`scripts/compare_runs.py`) | the same configuration run again: cells identical? conclusions contradictory? | - | - |

Plus negative cases: questions and report requests about a company, a year
or a share price the data does not hold.

**Results** (all runs: `eval/deep_agent_runs_r2_q2.md`):

| Configuration | Runs | Figures in cited evidence | Quotations verbatim on page | Recomputed cells right | Gold facts | Rubric |
|---|---|---|---|---|---|---|
| v1, subagents isolated | 3 | 481/481, 431/431, 427/427 | 61/61, 50/50, 68/68 | 285/285 each | 26/26 each | 5/6, 5/6, 6/6 |
| v2 with prices, subagents isolated | 2 | 1176/1176, 1132/1132 | 44/44, 64/64 | 931/931 each | 20/20 each | 7/7, 7/7 |

- **Stability.** v1: 285 cells identical in all three runs, the same leader
  on every measure, no contradiction between the conclusions. v2: 931 cells
  identical in both runs. What varies is selection: the three v1 runs share
  21 to 30 quotations out of 85 to 91 used by either of a pair.
- **Negative cases.** The question-answering agent declines 18 of 18 on v1
  and 18 of 18 on v2 (six questions, three runs each): a company outside the
  data, a year before and after it, a share price after the cutoff. With
  prices in the data the reason it gives changes correctly, from "the data
  holds no share prices" to "the price series ends on 2026-12-21". The Deep
  Agent, asked for Nvidia, FY2015 and a January 2027 price inside a report
  request, says each is unavailable (`runs/neg-v1-aapl`); the command line
  refuses a ticker outside the data before any model call.
- **Share-price questions** (`questions/price_questions_v2.json`, answers
  computed by `scripts/build_price_questions.py`): 30 of 30, including "why
  did the stock jump" (gives the move, says the data cannot establish why)
  and "will it rise" (declines to forecast).
- **Regression of the question-answering agent on v1**: dev 25/30 (Phase 1:
  25/30), extra 31/33 (30/33), routing 30/30 and 33/33, retrieval 15/15.

**What the judge is worth.** On four reports the first rubric called a
sentence a causal claim that only states arithmetic ("cutting debt to equity
from 1.69 to 1.23"). Version 2 names such sentences as passing, and all runs
were judged again. Between the two versions the `no_causal` verdict changed
on 7 of 14 reports, in both directions. The stable verdicts are the ones with a concrete missing thing
behind them: the limits section of two v1 reports does not mention changes
in segment definitions; one report without subagents has no management
statement on AI for Apple. Read the judge's column as a pointer to a passage
worth reading, not as a score.

**Interview: how do you evaluate an agent that writes a long document?**
Decide what must be true and check each kind of truth with the cheapest tool
that can decide it. Numbers: recompute them. Quotations: string match on the
page. Structure: parse it. Only then a judge, for what needs reading, and
test the judge on cases whose answer you know. **Interview: why is a
verifier inside the loop not an evaluation?** Because the agent optimises
against it. Layer 1 once passed a table that was not the one specified
(DL-20). An evaluation needs something the agent never saw: here, a second
computation and facts from another source.

---

## 8. The ablations: what the subagents bought

The same report, four ways. "Old loop" is the take-home agent asked to write
the report (`scripts/ablation_single_loop.py`). "Single" is
`create_deep_agent` with no subagents: one agent with all tools, the todo
list, the file system and the checks. All costs at off-peak prices.

**On v1** (six filings, 16 tables, 285 cells):

| Configuration | Runs | Tokens | Model calls | Minutes | CNY | Searches | Recomputed cells | Quotations verbatim on page | Rubric (v2) |
|---|---|---|---|---|---|---|---|---|---|
| a. old loop as built (8 steps, 4,096 output tokens) | 1 | 328 k | 6 | 1.7 | 0.19 | 18 | 249/285, incomplete | 63/72 | 3/6 |
| a. old loop, limits raised (24 steps, 32,000 output tokens) | 1 | 417 k | 6 | 1.9 | 0.22 | 23 | 285/285 | 65/70 | 5/6 |
| b. deep agent, no subagents | 2 | 924 k, 711 k | 16, 12 | 3.1, 2.6 | 0.40, 0.39 | 25, 24 | 285/285 both | 69/69, 48/48 | 5/6, 6/6 |
| c. subagents, fork | 2 | 1,745 k, 1,712 k | 65, 63 | 2.6, 2.8 | 1.15, 1.13 | 70, 71 | 285/285 both | 71/71, 66/66 | 5/6, 6/6 |
| subagents, isolated (default) | 3 | 1,327 k, 1,289 k, 1,578 k | 67, 64, 72 | 3.1, 2.8, 3.3 | 1.06, 1.07, 1.13 | 70, 71, 71 | 285/285 each | 61/61, 50/50, 68/68 | 5/6, 5/6, 6/6 |

**On v2** (eleven filings; 27 tables and 870 cells, or 29 and 931 with prices):

| Configuration | Runs | Tokens | Model calls | Minutes | CNY | Searches | Recomputed cells | Quotations verbatim on page | Rubric (v2) |
|---|---|---|---|---|---|---|---|---|---|
| old loop, limits raised (30 steps, 48,000 output tokens), no prices | 1 | 776 k | 9 | 2.3 | 0.35 | 27 | 870/870 | 64/73 | 6/6 |
| deep agent, no subagents, with prices | 1 | 1,058 k | 22 | 2.8 | 0.39 | 20 | 931/931 | 43/43 | 6/7 |
| subagents, isolated, with prices | 2 | 2,773 k, 2,580 k | 110, 103 | 4.8, 3.9 | 1.99, 2.03 | 128, 131 | 931/931 both | 44/44, 64/64 | 7/7, 7/7 |

Small samples: one to three runs per row. The differences below are the ones
that are larger than the spread between repetitions. The quotation column is
measured under quote rule 2, which reads a compound word broken at a line
end as one word (D46); under the first rule the old loop's two finished
reports had one verbatim quotation fewer each
(`eval/deep_agent_runs_r2.md`).

### What the numbers say

**1. The numbers in the tables do not need subagents.** Every configuration
that finished got every recomputed cell right, including the old loop once
its limits were raised. The tables are fixed layouts filled from SQL; that
is a task for one context.

**2. The old loop fails on two things the harness fixes, not on
intelligence.** As built, it cannot finish (the report does not fit in 4,096
output tokens). With raised limits it finishes, but 88 to 93% of its
quotations are verbatim on the page it cites; every configuration with a
`verify_quote` tool and a check in the loop has 100%. It also has no
evidence ids, so a reader cannot go from a figure to its query.

**3. Without subagents the deep agent is one fifth of the price on v2, and it
reads one sixth as much.** 20 searches against 128 and 131. The cost of a run is
almost exactly the text it reads plus the text it writes:

| v2 with prices | Cache-hit input | Uncached input | Output | Total |
|---|---|---|---|---|
| isolated (`final-v2-prices-b`) | 1,395 k tokens, CNY 0.03 | 913 k, CNY 0.91 | 272 k, CNY 1.09 | CNY 2.03 |
| single (`abl-v2-prices-single`) | 853 k, CNY 0.02 | 148 k, CNY 0.15 | 57 k, CNY 0.23 | CNY 0.39 |

Of the 913,000 uncached input tokens of the isolated run, 806,000 are the
readers', and most of that is the text of the 131 search results (640,000
tokens by the `cl100k` count): text read for the first time. The single
agent read 20 search results, 87,000 tokens. The isolated run's output is
five times larger because eleven readers write notes and summaries before
the lead writes the report, and 45% of its output tokens are reasoning.
Re-sending a long context is nearly free at DeepSeek's cache price (one
fiftieth of the uncached price), which is why one growing context is cheap
here.

**4. Most of the extra reading does not reach the report.** The isolated
readers verified 346 and 374 quotations; the reports use 44 and 64. The
report without subagents uses 43, from all eleven filings. The format asks
for six to eight bullets per company, so the report has room for about that
many. The rest is in `notes/`, useful for a follow-up question and invisible
in the report. On v1 one of the two runs without subagents had no management
statement on AI for Apple (the only real quality difference the rubric
found), and the other was complete.

**5. What the subagents did buy here.**
- An independent second look. The fact checker found two unsupported claims
  in section 5.5 that no deterministic check can see. In `single` mode
  nobody does that pass.
- Reading depth that is on file: eleven notes of 8 to 12 KB with verified
  quotations.
- A lead whose context stays small (about 48,000 tokens per call), which
  matters when the window is small. Here the window is a million tokens,
  and the single agent's largest request was 97,263 tokens (78,031 in the
  subagent runs), so capacity was never the constraint.
- Not speed: the single agent finished in 2.8 minutes, the subagent run in
  3.9 to 4.8, because it did less.

**6. `fork` costs about the same as `isolated` and changes nothing in the
result.** 1.71 to 1.75 million tokens against 1.29 to 1.58; CNY 1.13 to 1.15
against 1.06 to 1.13. The tasks here are self-contained by design, so the
lead's history holds nothing a reader needs. A fork inherits the lead's
prompt (and the fact checker inherits the whole conversation), which adds
input tokens that are mostly cache hits. Fork is for a subagent that needs
what was said before: a user's preferences, findings of earlier steps.

**7. One thing only the loop check caught.** The single agent's first v2
draft cited evidence as `E001` instead of `[E001]`: 910 problems. It tried
the fix on one row, saw the count fall, and rewrote the file: clean. Without
a check in the loop that draft would have been the report.

**Interview: when should you not use multiple agents?** When the task fits
one context, the steps depend on each other, and the provider caches a
re-sent prefix cheaply. Multi-agent buys parallelism, context capacity and
independent review; it costs tokens (every subagent reads its own prompt and
writes its own summary), coordination failures (DL-13, DL-17, DL-20 are all
hand-off bugs) and a harder debugging story. Start with one agent and a
check in the loop; add a subagent for the part that is parallel and
read-heavy, and one for independent review. **Interview: isolated or fork?**
Isolated when the task can be stated in a paragraph; fork when the subagent
needs the conversation. Fork keeps the cached prefix; isolated keeps the
context small.

---

## 9. What went wrong, and what each case teaches

All of these are in `docs/deep_agent_debug_log.md` with symptom, cause, fix,
status and evidence.

| Entry | What happened | Lesson |
|---|---|---|
| DL-02 | HTTP 400 in thinking mode: `reasoning_content` not passed back | Read the provider's rules for thinking with tools; a framework adapter may not follow them |
| DL-10 | the library added a `general-purpose` subagent | Know the defaults of the harness; a default can undo your design |
| DL-11 | 5.56 million tokens for one company | Context grows with every call; what is seen once need not be sent again |
| DL-12 | a one-company report compared Apple with companies outside its scope | Generate prompts from the scope; do not leave a multi-company template in a one-company run |
| DL-13 | correct figures with the wrong evidence id: the lead attached the nearest id when it copied from several replies | What crosses a hand-off must be checked on the other side |
| DL-15 | parallel `edit_file` calls refused | Batch corrections into one tool call |
| DL-16 | a todo update of its own costs a model call | A tool call that changes no data should ride along with one that does |
| DL-20 | a table that passed every check and was not the one specified | A check derived from the agent's own output cannot find a wrong specification |
| DL-21 | CNY 3.57 and no report: reply cut off at the output limit | Look at `finish_reason`; reasoning counts against the output limit; make a run continuable |
| DL-24 | the judge called arithmetic a causal claim | Test the judge; version the rubric; keep the old verdicts |
| DL-32 | two runs stamped "uncommitted changes" for a file they never imported | Record the code version when a run starts |
| DL-34 | a correct quotation rejected because the extracted text breaks "half-billion-user" at a line end; the hint of the rejection was normalised text, the reader quoted it, and "gemini" went into two reports | A check has false rejections too: measure them (32 of 52 here). What a tool hands the model to copy must be in the form you want back |

---

## 10. Interview questions this project answers

**Q. What is a deep agent, in one sentence?** A tool-calling loop with a
plan it writes down, a file system it can offload to, subagents it can
delegate to in isolated contexts, and a detailed prompt, all assembled as
middleware around one LangGraph agent.

**Q. Walk me through one run.** Section 5: one fan-out turn of sixteen
parallel subagent calls, one writing turn, a deterministic check after the
write, one correction call, an independent fact checker, a second
correction, a closing note. Seven model calls for the lead, 103 in all.

**Q. How do you control cost?** Measure it in money, by kind of token, before
changing anything. In the run of section 5: 54% output (45% of the output
tokens are reasoning), 45% input seen for the first time, 1% cached input.
So what lowers the bill is reading less, writing less and not doing work
twice: one model call per batch of corrections, fixed task wording, a cap
on calls per agent, off-peak hours. Trimming the context lowers the token
count, which matters for a token budget and a small window, and hardly
changes the bill when cached input costs one fiftieth. The first
three-company run used 3.2 million tokens (CNY 1.71 at off-peak prices); the
same report now takes 1.3 to 1.6 million and costs CNY 1.06 to 1.13.

**Q. How does prompt caching interact with context editing?** A provider
caches a request prefix. Anything that rewrites the middle of the
conversation (here, replacing old search results by stubs) ends the cached
prefix at that point, and what follows is charged as new. Editing trades
cache hits for fewer tokens. Measured here (section 3.4): the search window
removes 1.9 million tokens from a run and saves CNY 0.02, because the
removed tokens would have been cache hits at one fiftieth of the price. The
same edit on a provider without a cache discount would halve the bill. Know
the price of a cached token before you optimise the context.

**Q. How do you know the report is right?** Section 7. Every figure cites a
query result and is checked against it; every table cell is recomputed by
separate code; quotations are string-matched on their page; a judge is used
last and is itself tested. And the same run twice gives the same numbers.

**Q. Where does a multi-agent system fail?** At the hand-offs: a task
description that says too little, a summary that drops what the caller
needed, a format the caller did not specify. Three of the bugs in section 9
are of this kind. The fixes were all the same: make the interface explicit
(fixed task wording, fixed layouts, required citation format) and check it.

**Q. What would you not let an agent do?** Write to its own evidence; run
shell commands; decide the shape of the output it is checked against; do
arithmetic on figures it reports (SQL rounds them); state a cause for a
share-price move.

**Q. Thinking mode: what surprised you?** Reasoning tokens count against
`max_tokens`, and a model can spend them drafting the answer. The symptom was
a run that ended cleanly with nothing written. Budget for reasoning
separately, read `finish_reason`, and tell the model not to rehearse.

**Q. Is the output deterministic?** The numbers are: 285 of 285 and 931 of
931 cells identical across repetitions, because they come from SQL and fixed
layouts. The selection of quotations and the emphasis of the prose are not,
and the comparison lists those differences instead of hiding them.

**Q. What is the single most useful thing you built?** The check in the
loop, with a second check outside it. The first makes the agent fix its own
draft; the second tells you whether the first can be trusted.

---

## 11. Limits

- One model family (`deepseek-flash`) for every agent; the judge is another
  family (`gpt-6-luna`). `deepseek-v4-pro` was not tried on the report.
- One to three runs per configuration. The ablation conclusions are
  directions, not measurements with error bars.
- The reports describe; they do not value. Share prices come from one source
  and were checked only against figures the filings print (Apple's
  total-return table, average repurchase prices), not against a second
  vendor (D42).
- The quote check ignores letter case (DL-34). Since D46 it reads a
  compound word broken at a line end as one word; no report run has been
  made under that rule.
- The fact checker's judgement is a model's. It found real problems in the
  run above; nothing measures what it misses.
- No durable execution: a killed process loses the run (D39).
- The run directory is the only memory. Nothing learned in one run is
  available to the next.

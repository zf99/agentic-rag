"""Tell the story of one report run from the files it left: plan, delegation, files, checks, cost.

    python scripts/describe_run.py runs/<run_id>                 # prints Markdown
    python scripts/describe_run.py runs/<run_id> --out FILE.md

Reads only the run directory (run.json, usage.json, todos.json, transcripts/,
notes/, evidence.jsonl). No model, no network. The walkthrough
(docs/deep_agent_walkthrough.md) uses its output for one real run.

What it shows, in the order a reader of a trace would ask:
1. the plan: the todo list the lead wrote, and each later state of it;
2. the lead's turns: what it called in each model call and what came back;
3. the subagent calls: who, the task wording, when, how long, tokens, tools;
4. the files written under the run directory;
5. the history of the draft checks;
6. tokens, cache hits and cost per agent.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any


def load(path: Path, default: Any = None) -> Any:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def table(header: list[str], rows: list[list[Any]]) -> list[str]:
    return ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)] + [
        "| " + " | ".join(str(cell) for cell in row) + " |" for row in rows]


def tools_text(calls: dict[str, int]) -> str:
    return ", ".join(f"{name} x{count}" for name, count in sorted(calls.items(), key=lambda kv: -kv[1])) or "none"


def hit_share(counter: dict[str, Any]) -> str:
    prompt = counter.get("prompt_tokens") or 0
    return f"{100.0 * (counter.get('cache_hit_tokens') or 0) / prompt:.0f}%" if prompt else "n/a"


def plan_lines(todos: dict[str, Any]) -> list[str]:
    history = todos.get("history") or []
    if not history:
        return ["The lead wrote no todo list."]
    out = [f"The lead wrote the list once and updated it {len(history) - 1} time(s). First version:", ""]
    out += [f"{index}. {item['content']} ({item['status']})" for index, item in enumerate(history[0], 1)]
    for number, state in enumerate(history[1:], 2):
        marks = ", ".join(f"{index}: {item['status']}" for index, item in enumerate(state, 1))
        changed = "" if [i["content"] for i in state] == [i["content"] for i in history[0]] else " (wording changed)"
        out.append(f"\nState {number}: {marks}{changed}")
    return out


def lead_turns(messages: list[dict[str, Any]]) -> list[list[Any]]:
    rows, turn, index = [], 0, 0
    while index < len(messages):
        message = messages[index]
        if message.get("role") != "ai":
            index += 1
            continue
        turn += 1
        calls = Counter(call.get("name", "?") for call in (message.get("tool_calls") or []))
        replies = []
        index += 1
        while index < len(messages) and messages[index].get("role") == "tool":
            replies.append(messages[index])
            index += 1
        returned = sum(reply.get("chars", 0) for reply in replies)
        rows.append([turn, tools_text(dict(calls)) if calls else "(no tool: the closing reply)",
                     f"{message.get('reasoning_chars', 0):,}", f"{message.get('chars', 0):,}", f"{returned:,}"])
    return rows


def describe(run_dir: Path) -> str:
    run, usage = load(run_dir / "run.json", {}), load(run_dir / "usage.json", {})
    todos = load(run_dir / "todos.json", {})
    lead = load(run_dir / "transcripts" / "lead.json", {})
    total = usage.get("total", {})
    out = [f"### Run `{run.get('run_id', run_dir.name)}`", "",
           f"{', '.join(run.get('companies', []))} on {run.get('dataset')}, mode {run.get('mode')}, model {run.get('model')} "
           f"(reasoning effort {run.get('reasoning_effort')}). {total.get('total_tokens', 0):,} tokens in "
           f"{total.get('model_calls', 0)} model calls, {usage.get('elapsed_seconds', 0) / 60:.1f} minutes, "
           f"CNY {total.get('cost_cny', 0):.2f}. Prompt cache: {hit_share(total)} of the prompt tokens were cache hits. "
           f"{run.get('evidence_records', 0)} evidence records."
           + (" **Incomplete**: " + str(run.get("incomplete_reason")) if run.get("incomplete") else ""), ""]

    out += ["#### 1. The plan (write_todos)", ""] + plan_lines(todos) + [""]

    messages = lead.get("messages") or []
    if messages:
        out += ["#### 2. The lead's turns", "",
                "One row per model call of the lead. \"Returned\" is what the tools sent back into the lead's context.", ""]
        out += table(["Turn", "Tool calls in this turn", "Reasoning (chars)", "Text (chars)", "Returned (chars)"],
                     lead_turns(messages)) + [""]

    tasks = usage.get("tasks") or []
    if tasks:
        start = min(datetime.fromisoformat(task["started_at"]) for task in tasks)
        rows = []
        for task in sorted(tasks, key=lambda t: (t["started_at"], t["agent"], t["description"])):
            offset = (datetime.fromisoformat(task["started_at"]) - start).total_seconds()
            rows.append([task["agent"], task["description"][:70], f"+{offset:.0f} s", f"{task['seconds']:.0f} s",
                         task["model_calls"], f"{task['total_tokens']:,}", hit_share(task), f"{task['cost_cny']:.3f}",
                         tools_text(task.get("tool_calls") or {}), f"{task.get('returned_chars', 0):,}"])
        longest = max(task["seconds"] for task in tasks)
        together = sum(task["seconds"] for task in tasks)
        out += ["#### 3. The subagent calls (the `task` tool)", "",
                f"{len(tasks)} calls. Their durations add up to {together:.0f} s; calls started in one turn run in parallel, "
                f"and the longest took {longest:.0f} s. \"Start\" is seconds after the first call started. \"Returned\" is the "
                "size of the summary that entered the lead's context.", ""]
        out += table(["Subagent", "Task description (as the lead wrote it)", "Start", "Duration", "Model calls", "Tokens",
                      "Cache hits", "CNY", "Tools used", "Returned (chars)"], rows) + [""]

    files = sorted(p for p in run_dir.rglob("*") if p.is_file() and "transcripts" not in p.parts)
    agent_files = [p for p in files if p.parent.name == "notes" or p.name == "report.md"]
    out += ["#### 4. Files", "", "Written by the agents through the file tools (confined to the run directory):", ""]
    out += [f"- `{p.relative_to(run_dir)}` ({p.stat().st_size:,} bytes)" for p in agent_files]
    out += ["", "Written by the harness, not writable by the agents: " + ", ".join(
        f"`{p.relative_to(run_dir)}`" for p in files if p not in agent_files) + ", and `transcripts/`.", ""]

    checks = run.get("check_report_calls") or []
    if checks:
        out += ["#### 5. The draft checks", ""]
        out += table(["At", "Asked by", "Trigger", "Result", "Figures supported", "Quotations verbatim on page"], [
            [f"{c.get('at_seconds', 0):.0f} s", c.get("agent"), c.get("trigger"), c.get("result"),
             f"{(c.get('checked') or {}).get('figures_supported', '')}/{(c.get('checked') or {}).get('figures', '')}",
             f"{(c.get('checked') or {}).get('quotations_verbatim_on_page', '')}/{(c.get('checked') or {}).get('quotations', '')}"]
            for c in checks]) + [""]
    if run.get("sent_back") or run.get("forced_wrap_ups"):
        out += [f"Replies sent back: {json.dumps(run.get('sent_back'))}. Forced wrap-ups: {json.dumps(run.get('forced_wrap_ups'))}.", ""]

    by_agent = usage.get("by_agent") or {}
    out += ["#### 6. Tokens and cost per agent", ""]
    out += table(["Agent", "Model calls", "Tokens", "Prompt", "Cache hits", "Completion", "of which reasoning",
                  "Model seconds", "CNY", "Tools used"], [
        [name, c["model_calls"], f"{c['total_tokens']:,}", f"{c['prompt_tokens']:,}", hit_share(c),
         f"{c['completion_tokens']:,}", f"{c['reasoning_tokens']:,}", f"{c['model_seconds']:.0f}", f"{c['cost_cny']:.3f}",
         tools_text(c.get("tool_calls") or {})] for name, c in sorted(by_agent.items(), key=lambda kv: -kv[1]["total_tokens"])]
        + [["**all**", total.get("model_calls"), f"{total.get('total_tokens', 0):,}", f"{total.get('prompt_tokens', 0):,}",
            hit_share(total), f"{total.get('completion_tokens', 0):,}", f"{total.get('reasoning_tokens', 0):,}",
            f"{total.get('model_seconds', 0):.0f}", f"{total.get('cost_cny', 0):.3f}", ""]])
    seconds = total.get("model_seconds") or 0
    if seconds and usage.get("elapsed_seconds"):
        out += ["", f"Model time adds up to {seconds:.0f} s in {usage['elapsed_seconds']:.0f} s of wall clock: "
                    f"{seconds / usage['elapsed_seconds']:.1f} model calls were running at once on average."]
    return "\n".join(out) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("run_dir", type=Path)
    parser.add_argument("--out", type=Path, help="write the Markdown here instead of printing it")
    args = parser.parse_args(argv)
    text = describe(args.run_dir)
    if args.out:
        args.out.write_text(text, encoding="utf-8")
        print(f"wrote {args.out}")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())

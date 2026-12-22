"""Deep Agent that writes an equity research report from the two read-only tools.

Built on `deepagents.create_deep_agent` (LangGraph). The question-answering
agent in `app/agent.py` is untouched; this package only reuses its tools.

Modules
- model.py     DeepSeek chat model for LangChain that sends reasoning back
- evidence.py  numbered evidence log of every tool call (runs/<id>/evidence.jsonl)
- quotes.py    verbatim-quotation check against a filing page
- tools.py     LangChain wrappers of run_sql and search_filings, plus verify_quote
- review.py    tools on the draft itself: check_report, get_evidence, revise_report
- context.py   search excerpts are shown to an agent once
- limits.py    token, time and call budgets with a forced wrap-up
- usage.py     tokens, time and cost per agent and per subagent call
- prompts.py   system prompts of the lead and the three subagents
- agent.py     create_deep_agent assembly
- report.py    command line entry point: python -m app.deep.report
- checks.py    deterministic checks of a report against its evidence
"""

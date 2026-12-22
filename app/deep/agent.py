"""Assembly of the Deep Agent with `deepagents.create_deep_agent`.

What create_deep_agent gives, and how each piece is configured here:
- planning: `TodoListMiddleware` adds the `write_todos` tool (deepagents 0.7
  no longer installs it by default);
- a file system: `FilesystemBackend(root_dir=runs/<run_id>, virtual_mode=True)`
  confines `ls`, `read_file`, `write_file` and `edit_file` to the run's own
  directory. `execute`, `delete`, `glob` and `grep` are not offered, and
  write permissions allow only /report.md and /notes/ (the lead) or /notes/
  (subagents), so evidence.jsonl and usage.json cannot be touched. Reading
  evidence.jsonl is denied too: it is large, and `get_evidence` gives the
  fact checker a compact view of a record;
- subagents: three declarative `SubAgent` specs behind the `task` tool, each
  with its own prompt and only the tools it needs. They are `isolated` by
  default (a subagent starts from the task description alone); `fork` and
  `single` (no subagents) exist for the ablations;
- context: `SearchWindowMiddleware` shows an agent the excerpts of a search
  once (app/deep/context.py);
- review: the deterministic checks run after every write of the draft and
  are a tool for the lead and the fact checker (app/deep/review.py);
- budgets and metering: one `RunMiddleware` shared by all agents.

The built-in general-purpose subagent is switched off through a harness
profile, so the lead cannot route around the three specialists.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

os.environ["LANGSMITH_TRACING"] = "false"        # no LangSmith: traces go to local MLflow only
os.environ["LANGCHAIN_TRACING_V2"] = "false"

from deepagents import (  # noqa: E402
    FilesystemMiddleware,
    FilesystemPermission,
    GeneralPurposeSubagentProfile,
    HarnessProfile,
    create_deep_agent,
    register_harness_profile,
)
from deepagents._models import get_model_provider  # noqa: E402
from deepagents.backends import FilesystemBackend  # noqa: E402
from langchain.agents.middleware import TodoListMiddleware  # noqa: E402

from app.config import Settings  # noqa: E402
from app.deep import prompts  # noqa: E402
from app.deep.context import SearchWindowMiddleware  # noqa: E402
from app.deep.evidence import EVIDENCE_FILE, EvidenceLog  # noqa: E402
from app.deep.limits import LEAD, RunMiddleware, RunState  # noqa: E402
from app.deep.model import build_model  # noqa: E402
from app.deep.quotes import QuoteIndex  # noqa: E402
from app.deep.review import DraftChecker, DraftCheckMiddleware, build_review_tools  # noqa: E402
from app.deep.tools import build_tools  # noqa: E402

MODES = ("isolated", "fork", "single")
FILE_TOOLS = {
    LEAD: ["ls", "read_file", "write_file"],            # the draft is corrected with revise_report, in one call
    "financial_analyst": ["read_file", "write_file"],
    "filing_reader": ["read_file", "write_file"],
    "fact_checker": ["ls", "read_file", "write_file"],
}
SUBAGENT_TOOLS = {
    "financial_analyst": ("run_sql",),
    "filing_reader": ("search_filings", "verify_quote"),
    "fact_checker": ("check_report", "get_evidence", "run_sql", "verify_quote"),
}
LEAD_TOOLS = ("check_report", "revise_report")
SINGLE_TOOLS = ("run_sql", "search_filings", "verify_quote", "check_report", "revise_report")
# First matching rule wins; anything not matched is allowed, so each list ends with a deny.
NO_EVIDENCE_READ = FilesystemPermission(operations=["read"], paths=[f"/{EVIDENCE_FILE}"], mode="deny")
LEAD_PERMISSIONS = [
    NO_EVIDENCE_READ,
    FilesystemPermission(operations=["write"], paths=["/report.md", "/notes/**"], mode="allow"),
    FilesystemPermission(operations=["write"], paths=["/**"], mode="deny"),
]
SUBAGENT_PERMISSIONS = [
    NO_EVIDENCE_READ,
    FilesystemPermission(operations=["write"], paths=["/notes/**"], mode="allow"),
    FilesystemPermission(operations=["write"], paths=["/**"], mode="deny"),
]
_PROFILES_REGISTERED: set[str] = set()


def _register_profile(chat: Any) -> None:
    """Switch off deepagents' built-in general-purpose subagent for this model's provider.

    create_deep_agent adds a `general-purpose` subagent to every agent unless
    the harness profile of the model's provider disables it. Profiles are
    looked up by provider name ("deepseek" for ChatDeepSeek).
    """
    provider = get_model_provider(chat) or "deepseek"
    if provider not in _PROFILES_REGISTERED:
        register_harness_profile(provider, HarnessProfile(
            general_purpose_subagent=GeneralPurposeSubagentProfile(enabled=False)))
        _PROFILES_REGISTERED.add(provider)


def build_agent(settings: Settings, scope: prompts.Scope, run: RunState, evidence: EvidenceLog,
                quote_index: QuoteIndex, run_dir: Path, *, mode: str = "isolated",
                reasoning_effort: str | None = "high", model: Any = None, lead_model: Any = None):
    """The compiled Deep Agent for one run.

    `model` replaces the DeepSeek model (tests pass a scripted one). `lead_model`
    gives the lead a different model from the subagents: a scripted lead with
    real subagents exercises one subagent alone for a few cents.
    """
    if mode not in MODES:
        raise ValueError(f"mode must be one of {MODES}, got {mode!r}")
    chat = model if model is not None else build_model(settings, reasoning_effort=reasoning_effort)
    lead_chat = lead_model if lead_model is not None else chat
    _register_profile(chat)
    _register_profile(lead_chat)
    tools = build_tools(settings, scope.coverage, evidence, quote_index)
    run.report_file = run_dir / "report.md"
    checker = DraftChecker(settings, scope, run_dir, quote_index, run)
    tools.update(build_review_tools(settings, scope, run_dir, quote_index, run, checker))
    backend = FilesystemBackend(root_dir=str(run_dir), virtual_mode=True)
    meter = RunMiddleware(run)
    draft_check = DraftCheckMiddleware(checker.lint)

    def files(role: str) -> FilesystemMiddleware:
        return FilesystemMiddleware(backend=backend, tools=FILE_TOOLS[role])

    if mode == "single":
        return create_deep_agent(
            model=lead_chat, tools=[tools[t] for t in SINGLE_TOOLS], system_prompt=prompts.single_prompt(scope),
            middleware=[TodoListMiddleware(), files(LEAD), SearchWindowMiddleware(), draft_check, meter], subagents=[],
            permissions=LEAD_PERMISSIONS, backend=backend, name=LEAD)

    subagent_prompts = {"financial_analyst": prompts.analyst_prompt(scope),
                        "filing_reader": prompts.reader_prompt(scope),
                        "fact_checker": prompts.checker_prompt(scope)}
    descriptions = prompts.subagent_descriptions(scope)
    subagents = []
    for name, tool_names in SUBAGENT_TOOLS.items():
        spec: dict[str, Any] = {
            "name": name, "description": descriptions[name], "model": chat,
            "system_prompt": subagent_prompts[name], "tools": [tools[t] for t in tool_names],
            "middleware": [files(name), SearchWindowMiddleware(), meter], "permissions": SUBAGENT_PERMISSIONS,
        }
        if mode == "fork":
            spec["mode"] = "fork"
        subagents.append(spec)
    return create_deep_agent(
        model=lead_chat, tools=[tools[t] for t in LEAD_TOOLS], system_prompt=prompts.lead_prompt(scope),
        middleware=[TodoListMiddleware(), files(LEAD), draft_check, meter], subagents=subagents,
        permissions=LEAD_PERMISSIONS, backend=backend, name=LEAD)

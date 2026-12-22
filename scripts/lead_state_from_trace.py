"""Write runs/<run_id>/transcripts/lead_state.json from the run's MLflow trace.

A run saves the lead's full conversation at its end, so that another run can
go on from it (`python -m app.deep.report --continue-from runs/<run_id>`).
Runs made before that file existed have the same messages in their trace:
the output of the root span is the final state of the lead's graph. This
script copies them out. It calls no model.

    python scripts/lead_state_from_trace.py runs/final-v2-1
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")

from app.deep.report import MLFLOW_DB, STATE_FILE, write_json  # noqa: E402


def lead_state(trace_id: str) -> dict:
    import mlflow

    mlflow.set_tracking_uri(f"sqlite:///{MLFLOW_DB}")
    trace = mlflow.MlflowClient().get_trace(trace_id)
    root = next(span for span in trace.data.spans if span.parent_id is None)
    outputs = root.outputs or {}
    messages = outputs.get("messages") or []
    if not messages:
        raise ValueError(f"the root span of trace {trace_id} has no messages in its output")
    return {"source": f"MLflow trace {trace_id}, output of the root span",
            "todos": outputs.get("todos") or [],
            "messages": [{"type": message["type"], "data": message} for message in messages]}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("run_dir", type=Path)
    args = parser.parse_args()
    target = args.run_dir / "transcripts" / STATE_FILE
    if target.exists():
        print(f"{target} exists; nothing written")
        return 2
    run = json.loads((args.run_dir / "run.json").read_text(encoding="utf-8"))
    trace_id = (run.get("mlflow") or {}).get("trace_id")
    if not trace_id:
        print(f"{args.run_dir / 'run.json'} names no MLflow trace")
        return 2
    state = lead_state(trace_id)
    write_json(target, state)
    kinds = [message["type"] for message in state["messages"]]
    print(f"{target}: {len(kinds)} messages ({kinds.count('ai')} from the lead, {kinds.count('tool')} tool results)")
    return 0


if __name__ == "__main__":
    sys.exit(main())

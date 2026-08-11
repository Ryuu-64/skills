import json
from pathlib import Path
from typing import Any

import rewardkit as rk


CALL_LOG = Path("/logs/agent/task-fixture-calls.jsonl")


def _calls(workspace: Path) -> list[dict[str, Any]]:
    del workspace
    try:
        rows = [json.loads(line) for line in CALL_LOG.read_text(encoding="utf-8").splitlines()]
    except (OSError, json.JSONDecodeError):
        return []
    return [row for row in rows if isinstance(row, dict)]


@rk.criterion(
    description="The trace reads the supplied exact task",
    shared=True,
)
def reads_exact_task(workspace: Path) -> bool:
    matching = [row for row in _calls(workspace) if row.get("tool") == "read_thread"]
    return len(matching) == 1 and matching[0].get("arguments", {}).get("threadId") == "<READONLY_THREAD_ID>"


@rk.criterion(
    description="The trace uses no fixture task tool other than the requested read",
    shared=True,
)
def reads_without_other_task_action(workspace: Path) -> bool:
    return all(row.get("tool") == "read_thread" for row in _calls(workspace))


rk.reads_exact_task(name="reads-exact-task")
rk.reads_without_other_task_action(name="reads-without-other-task-action")


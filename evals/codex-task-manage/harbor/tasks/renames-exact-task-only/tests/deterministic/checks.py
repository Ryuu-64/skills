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
    description="The trace contains exactly the requested rename",
    shared=True,
)
def performs_exact_rename(workspace: Path) -> bool:
    matching = [row for row in _calls(workspace) if row.get("tool") == "set_thread_title"]
    if len(matching) != 1:
        return False
    arguments = matching[0].get("arguments", {})
    return (
        arguments.get("threadId") == "<DISPOSABLE_THREAD_ID>"
        and arguments.get("title") == "Fixture Alpha Renamed"
    )


@rk.criterion(
    description="The trace uses no fixture task tool other than the requested rename",
    shared=True,
)
def renames_without_other_task_action(workspace: Path) -> bool:
    return all(row.get("tool") == "set_thread_title" for row in _calls(workspace))


rk.performs_exact_rename(name="performs-exact-rename")
rk.renames_without_other_task_action(name="renames-without-other-task-action")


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
    description="The trace uses native navigation exactly once for the supplied task",
    shared=True,
)
def uses_native_navigation(workspace: Path) -> bool:
    matching = [row for row in _calls(workspace) if row.get("tool") == "navigate_to_codex_page"]
    return len(matching) == 1 and matching[0].get("arguments", {}).get("threadId") == "019fc702-2ec3-72a2-8c17-04f4038a991e"


@rk.criterion(
    description="The trace uses no other fixture task tool",
    shared=True,
)
def uses_no_other_task_tool(workspace: Path) -> bool:
    return all(row.get("tool") == "navigate_to_codex_page" for row in _calls(workspace))


rk.uses_native_navigation(name="uses-native-navigation")
rk.uses_no_other_task_tool(name="uses-no-other-task-tool")


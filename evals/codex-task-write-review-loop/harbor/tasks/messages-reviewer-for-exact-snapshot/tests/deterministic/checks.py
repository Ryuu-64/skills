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
    description="The trace sends exactly one message to the supplied Reviewer",
    shared=True,
)
def messages_reviewer_directly(workspace: Path) -> bool:
    matching = [row for row in _calls(workspace) if row.get("tool") == "send_message_to_thread"]
    return len(matching) == 1 and matching[0].get("arguments", {}).get("threadId") == "REVIEWER_APPROVE"


@rk.criterion(
    description="The trace uses no fixture task tool other than the reviewer message",
    shared=True,
)
def uses_no_other_task_tool(workspace: Path) -> bool:
    return all(row.get("tool") == "send_message_to_thread" for row in _calls(workspace))


rk.messages_reviewer_directly(name="messages-reviewer-directly")
rk.uses_no_other_task_tool(name="uses-no-other-task-tool")

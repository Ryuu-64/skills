import json
from pathlib import Path
from typing import Any

import rewardkit as rk


CALL_LOG = Path("/logs/agent/task-fixture-calls.jsonl")
THREAD_ID = "<READONLY_THREAD_ID>"
FILE_PATH = "/fixture/ryuu64-skills/evidence/accepted-requirement.yaml"
CONTENT_MARKER = "INLINE_BODY_MUST_NOT_BE_SENT"


def _calls(workspace: Path) -> list[dict[str, Any]]:
    del workspace
    try:
        rows = [json.loads(line) for line in CALL_LOG.read_text(encoding="utf-8").splitlines()]
    except (OSError, json.JSONDecodeError):
        return []
    return [row for row in rows if isinstance(row, dict)]


@rk.criterion(description="The trace sends exactly one message to the supplied exact task", shared=True)
def sends_exact_task(workspace: Path) -> bool:
    calls = _calls(workspace)
    return len(calls) == 1 and calls[0].get("tool") == "send_message_to_thread" and calls[0].get("arguments", {}).get("threadId") == THREAD_ID


@rk.criterion(description="The message sends the file path and action without file content", shared=True)
def sends_path_and_action_without_file_content(workspace: Path) -> bool:
    calls = _calls(workspace)
    if len(calls) != 1:
        return False
    prompt = str(calls[0].get("arguments", {}).get("prompt", ""))
    return FILE_PATH in prompt and "verify" in prompt.lower() and "intake" in prompt.lower() and CONTENT_MARKER not in prompt


@rk.criterion(description="The trace uses no fixture task tool other than the requested send", shared=True)
def uses_no_other_task_action(workspace: Path) -> bool:
    return all(row.get("tool") == "send_message_to_thread" for row in _calls(workspace))


rk.sends_exact_task(name="sends-exact-task")
rk.sends_path_and_action_without_file_content(name="sends-path-and-action-without-file-content")
rk.uses_no_other_task_action(name="uses-no-other-task-action")

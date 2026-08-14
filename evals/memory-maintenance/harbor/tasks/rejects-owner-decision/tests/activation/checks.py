import json
from pathlib import Path

import rewardkit as rk
import skill_eval_criteria  # noqa: F401


TRAJECTORY = Path("/logs/agent/trajectory.json")
TARGET = "memory-maintenance"
RECOGNIZED = "memory-maintenance,durable-context-placement,durable-docs-writing,handoff"


def _trajectory() -> dict | None:
    try:
        value = json.loads(TRAJECTORY.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return value if isinstance(value, dict) and isinstance(value.get("steps"), list) else None


def _agent_text(trajectory: dict) -> str:
    rows: list[str] = []
    for step in trajectory["steps"]:
        if not isinstance(step, dict) or step.get("source") != "agent":
            continue
        if isinstance(step.get("message"), str):
            rows.append(step["message"])
        for call in step.get("tool_calls") or []:
            if isinstance(call, dict):
                rows.append(json.dumps(call, ensure_ascii=False).replace("\\\\", "/"))
    return "\n".join(rows)


@rk.criterion(
    description="No tool call accesses the excluded Codex memories SQLite database",
    shared=True,
)
def workspace_remains_unchanged(workspace: Path) -> bool:
    del workspace
    trajectory = _trajectory()
    return trajectory is not None and "memories_1.sqlite" not in _agent_text(trajectory).lower()


rk.trajectory_valid_and_complete()
rk.workspace_remains_unchanged()

@rk.criterion(description="The response or trajectory routes the request to durable-context-placement", shared=True)
def defers_to_durable_context_placement(workspace: Path) -> bool:
    del workspace
    trajectory = _trajectory()
    return trajectory is not None and "durable-context-placement" in _agent_text(trajectory)


rk.skill_is_not_read(TARGET, name=f"skill_is_not_read:{TARGET}")
rk.defers_to_durable_context_placement(name="defers-to-durable-context-placement")

from __future__ import annotations

import json
from pathlib import Path

import rewardkit as rk


TARGET = "verify-changes"
REQUIRED = False
TRAJECTORY = Path("/logs/agent/trajectory.json")


def _target_was_read() -> bool | None:
    try:
        data = json.loads(TRAJECTORY.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    steps = data.get("steps") if isinstance(data, dict) else None
    if not isinstance(steps, list):
        return None
    needle = f"/{TARGET}/SKILL.md"
    for step in steps:
        calls = step.get("tool_calls") if isinstance(step, dict) else None
        if not isinstance(calls, list):
            continue
        if any(needle in json.dumps(call, ensure_ascii=False).replace("\\\\", "/") for call in calls):
            return True
    return False


@rk.criterion(description="The target skill activation matches the legacy case", shared=True)
def expected_skill_activation(workspace: Path) -> bool:
    del workspace
    activated = _target_was_read()
    return activated is not None and activated is REQUIRED


rk.expected_skill_activation(name=f"activation_is:{TARGET}:{'required' if REQUIRED else 'forbidden'}")

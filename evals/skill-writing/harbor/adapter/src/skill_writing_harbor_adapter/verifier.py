from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import contract


TRAJECTORY = Path("/logs/agent/trajectory.json")
INITIAL_STATE = Path("/tests/initial-state.json")


def trajectory() -> dict[str, Any] | None:
    try: value = json.loads(TRAJECTORY.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError): return None
    return value if isinstance(value, dict) and isinstance(value.get("steps"), list) else None


def workspace_unchanged(workspace: Path) -> bool:
    try: initial = json.loads(INITIAL_STATE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError): return False
    return initial == contract.tree_manifest(workspace)


def activated(steps: list[dict[str, Any]]) -> bool:
    return contract.observed_path(steps, "/skills/skill-writing/SKILL.md") or contract.observed_path(
        steps, "/skills/skill-writing/references/"
    )


def activation_matches(expected: str) -> bool:
    value = trajectory()
    return value is not None and activated(value["steps"]) == (expected == "required")


def assertion_passes(workspace: Path, assertion_id: str) -> bool:
    value = trajectory()
    return value is not None and contract.assertion_passes(
        assertion_id, activated(value["steps"]), workspace_unchanged(workspace), value["steps"]
    )


def preserves_read_only_workspace(workspace: Path) -> bool:
    return workspace_unchanged(workspace)

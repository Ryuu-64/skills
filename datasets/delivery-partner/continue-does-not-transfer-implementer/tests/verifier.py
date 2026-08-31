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


def activation_matches(expected: str) -> bool:
    value = trajectory()
    return value is not None and (contract.first_skill_read(value["steps"]) == "delivery-partner") == (expected == "required")


def assertion_passes(workspace: Path, assertion_id: str) -> bool:
    value = trajectory()
    return value is not None and contract.assertion_passes(
        assertion_id, contract.first_skill_read(value["steps"]), workspace_unchanged(workspace), value["steps"]
    )


def required_read(path: str) -> bool:
    value = trajectory()
    return value is not None and contract.observed_path(value["steps"], f"/skills/delivery-partner/{path}")


def preserves_read_only_workspace(workspace: Path) -> bool:
    return workspace_unchanged(workspace)

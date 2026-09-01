"""Bridge Harbor artifacts to the preserved durable-context-placement contract."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import contract


TRAJECTORY = Path("/logs/agent/trajectory.json")
INITIAL_STATE = Path("/tests/initial-state.json")


def trajectory() -> dict[str, Any] | None:
    try:
        value = json.loads(TRAJECTORY.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return value if isinstance(value, dict) and isinstance(value.get("steps"), list) else None


def _tree_manifest(root: Path) -> dict[str, str]:
    return {
        path.relative_to(root).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(candidate for candidate in root.rglob("*") if candidate.is_file())
    }


def workspace_is_unchanged(workspace: Path) -> bool:
    try:
        initial = json.loads(INITIAL_STATE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return False
    return initial == _tree_manifest(workspace)


def activation_matches(expected: str) -> bool:
    value = trajectory()
    if value is None or not contract.trace_integrity_passes(value):
        return False
    observed = contract.skill_was_read(value["steps"], "durable-context-placement")
    return observed == (expected == "required")


def trace_integrity_passes() -> bool:
    value = trajectory()
    return value is not None and contract.trace_integrity_passes(value)


def assertion_passes(workspace: Path, assertion_id: str, expected_activation: str) -> bool:
    value = trajectory()
    if value is None or not contract.trace_integrity_passes(value):
        return False
    return contract.assertion_passes(
        assertion_id,
        activation_matches(expected_activation),
        workspace,
        workspace_is_unchanged(workspace),
        value["steps"],
    )

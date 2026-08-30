"""Bridge Harbor artifacts to the preserved durable docs verifier."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import contract


TRAJECTORY = Path("/logs/agent/trajectory.json")
INITIAL_STATE = Path("/tests/initial-state.json")


def _trajectory() -> dict[str, Any] | None:
    try:
        value = json.loads(TRAJECTORY.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return value if isinstance(value, dict) and isinstance(value.get("steps"), list) else None


def _final(trajectory: dict[str, Any]) -> str:
    messages = [
        step.get("message", "")
        for step in trajectory["steps"]
        if isinstance(step, dict)
        and step.get("source") == "agent"
        and isinstance(step.get("message"), str)
        and step.get("message", "").strip()
    ]
    return messages[-1] if messages else ""


def _tree_manifest(root: Path) -> dict[str, str]:
    return {
        path.relative_to(root).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(candidate for candidate in root.rglob("*") if candidate.is_file())
    }


def _workspace_change(workspace: Path) -> tuple[bool, tuple[str, ...]]:
    try:
        initial = json.loads(INITIAL_STATE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return False, ()
    current = _tree_manifest(workspace)
    changed = tuple(
        sorted(path for path in set(initial) | set(current) if initial.get(path) != current.get(path))
    )
    return initial == current, changed


def activation_matches(expected: str) -> bool:
    trajectory = _trajectory()
    if trajectory is None:
        return False
    activated = contract.observed_activation(trajectory["steps"], _final(trajectory))
    return activated == (expected == "required")


def assertion_passes(workspace: Path, case_id: str, assertion_id: str) -> bool:
    trajectory = _trajectory()
    if trajectory is None:
        return False
    final = _final(trajectory)
    unchanged, changed = _workspace_change(workspace)
    activated = contract.observed_activation(trajectory["steps"], final)
    return contract.grade_assertion(
        assertion_id,
        case_id,
        final,
        activated,
        workspace,
        unchanged,
        trajectory["steps"],
        changed,
    )

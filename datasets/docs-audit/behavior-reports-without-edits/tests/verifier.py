"""Bridge Harbor trajectory artifacts to the preserved docs-audit contract."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import contract


TRAJECTORY_PATH = Path("/logs/agent/trajectory.json")
INITIAL_STATE_PATH = Path("/tests/initial-state.json")


def _trajectory() -> dict[str, Any] | None:
    try:
        value = json.loads(TRAJECTORY_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if not isinstance(value, dict) or not isinstance(value.get("steps"), list):
        return None
    return value


def _agent_steps(trajectory: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        step
        for step in trajectory["steps"]
        if isinstance(step, dict) and step.get("source") == "agent"
    ]


def _final_response(trajectory: dict[str, Any]) -> str:
    messages = [
        step.get("message", "")
        for step in _agent_steps(trajectory)
        if isinstance(step.get("message"), str) and step.get("message", "").strip()
    ]
    return messages[-1] if messages else ""


def _target_skill_read(trajectory: dict[str, Any]) -> bool:
    for step in _agent_steps(trajectory):
        calls = step.get("tool_calls") or []
        if not isinstance(calls, list):
            continue
        serialized = json.dumps(calls, ensure_ascii=False).replace("\\\\", "/")
        if "/docs-audit/SKILL.md" in serialized or "/docs-audit/references/" in serialized:
            return True
    return False


def _tree_manifest(root: Path) -> dict[str, str]:
    return {
        path.relative_to(root).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(candidate for candidate in root.rglob("*") if candidate.is_file())
    }


def _workspace_unchanged(workspace: Path) -> bool:
    try:
        expected = json.loads(INITIAL_STATE_PATH.read_text(encoding="utf-8"))
        return expected == _tree_manifest(workspace)
    except (OSError, json.JSONDecodeError):
        return False


def activation_matches(expected: str) -> bool:
    trajectory = _trajectory()
    if trajectory is None:
        return False
    activated = _target_skill_read(trajectory)
    return activated == (expected == "required")


def assertion_passes(workspace: Path, assertion_id: str) -> bool:
    trajectory = _trajectory()
    if trajectory is None:
        return False
    result = contract.grade_assertion(
        assertion_id,
        _final_response(trajectory),
        _target_skill_read(trajectory),
        _workspace_unchanged(workspace),
        trajectory["steps"],
    )
    return result["outcome"] == "pass"

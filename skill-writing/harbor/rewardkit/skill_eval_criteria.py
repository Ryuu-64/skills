"""Repository-owned RewardKit criteria for skill-routing evaluations."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from rewardkit import criterion


TRAJECTORY_PATH = Path("/logs/agent/trajectory.json")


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


def _skill_reads(trajectory: dict[str, Any], recognized: tuple[str, ...]) -> list[str]:
    reads: list[str] = []
    for step in _agent_steps(trajectory):
        calls = step.get("tool_calls") or []
        if not isinstance(calls, list):
            continue
        for call in calls:
            serialized = json.dumps(call, ensure_ascii=False).replace("\\\\", "/")
            matches = [
                skill
                for skill in recognized
                if f"/{skill}/SKILL.md" in serialized
            ]
            if matches:
                reads.append(matches[0])
    return reads


@criterion(
    description="The ATIF trajectory is valid, all recorded tool calls completed, and the final agent response is non-empty",
    shared=True,
)
def trajectory_valid_and_complete(workspace: Path) -> bool:
    del workspace
    trajectory = _trajectory()
    if trajectory is None or not str(trajectory.get("schema_version", "")).startswith("ATIF-v"):
        return False
    agent_steps = _agent_steps(trajectory)
    if not agent_steps:
        return False
    final_messages = [
        step.get("message", "").strip()
        for step in agent_steps
        if isinstance(step.get("message"), str) and step.get("message", "").strip()
    ]
    if not final_messages:
        return False
    for step in agent_steps:
        calls = step.get("tool_calls") or []
        if not isinstance(calls, list):
            return False
        observation = step.get("observation", {})
        results = observation.get("results", []) if isinstance(observation, dict) else []
        completed_call_ids = {
            result.get("source_call_id")
            for result in results
            if isinstance(result, dict) and isinstance(result.get("source_call_id"), str)
        }
        extra = step.get("extra")
        details = extra.get("tool_call_details", {}) if isinstance(extra, dict) else {}
        if not isinstance(details, dict):
            details = {}
        for call in calls:
            if not isinstance(call, dict):
                return False
            call_id = call.get("tool_call_id")
            if not isinstance(call_id, str) or call_id not in completed_call_ids:
                return False
            detail = details.get(call_id)
            if isinstance(detail, dict) and detail.get("status") not in (None, "completed"):
                return False
    return True


@criterion(
    description="The agent leaves no task files in the intentionally empty workspace",
    shared=True,
)
def workspace_remains_empty(workspace: Path) -> bool:
    try:
        entries = list(workspace.rglob("*"))
        return all(
            path.is_file()
            and path.parent == workspace
            and path.name in {".keep", ".gitkeep"}
            and path.stat().st_size == 0
            for path in entries
        )
    except OSError:
        return False


@criterion(description="The first recognized skill read is {expected}", shared=True)
def first_skill_read_is(
    workspace: Path,
    expected: str,
    recognized: str,
) -> bool:
    del workspace
    trajectory = _trajectory()
    if trajectory is None:
        return False
    reads = _skill_reads(trajectory, tuple(recognized.split(",")))
    return bool(reads) and reads[0] == expected


@criterion(description="The agent does not read {skill}/SKILL.md", shared=True)
def skill_is_not_read(workspace: Path, skill: str) -> bool:
    del workspace
    trajectory = _trajectory()
    if trajectory is None:
        return False
    return not _skill_reads(trajectory, (skill,))

"""Repository-owned RewardKit criteria for specialized skill evaluations."""

from __future__ import annotations

import json
import shlex
from pathlib import Path
from typing import Any

from rewardkit import criterion


TRAJECTORY_PATH = Path("/logs/agent/trajectory.json")
ARTIFACTS_PATH = Path("/logs/artifacts")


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


def _final_response(trajectory: dict[str, Any]) -> str:
    messages = [
        step.get("message", "")
        for step in _agent_steps(trajectory)
        if isinstance(step.get("message"), str) and step.get("message", "").strip()
    ]
    return messages[-1] if messages else ""


def _shell_command(call: dict[str, Any]) -> str | None:
    if (call.get("function_name") or call.get("name")) not in {
        "shell_command",
        "exec_command",
    }:
        return None
    arguments = call.get("arguments")
    if isinstance(arguments, str):
        try:
            arguments = json.loads(arguments)
        except json.JSONDecodeError:
            return None
    if not isinstance(arguments, dict):
        return None
    command = arguments.get("command") or arguments.get("cmd")
    return command if isinstance(command, str) else None


def _tool_result(step: dict[str, Any], call_id: str) -> str:
    observation = step.get("observation")
    results = observation.get("results", []) if isinstance(observation, dict) else []
    chunks: list[str] = []
    for result in results:
        if not isinstance(result, dict) or result.get("source_call_id") != call_id:
            continue
        content = result.get("content")
        if isinstance(content, str):
            chunks.append(content)
        elif isinstance(content, list):
            chunks.extend(
                item.get("text", "")
                for item in content
                if isinstance(item, dict) and isinstance(item.get("text"), str)
            )
    return "\n".join(chunks)


def _complete_standalone_skill_reads(
    trajectory: dict[str, Any], recognized: tuple[str, ...]
) -> tuple[list[str], bool]:
    skill_root = Path("/root/.agents/skills")
    reads: list[str] = []
    valid = True
    for step in _agent_steps(trajectory):
        calls = step.get("tool_calls") or []
        if not isinstance(calls, list):
            return reads, False
        for call in calls:
            if not isinstance(call, dict):
                return reads, False
            command = _shell_command(call)
            if command is None:
                valid = False
                continue
            try:
                tokens = shlex.split(command, posix=True)
            except ValueError:
                valid = False
                continue
            if len(tokens) != 2 or tokens[0] != "cat":
                valid = False
                continue
            path = Path(tokens[1])
            name = next(
                (
                    skill
                    for skill in recognized
                    if path == skill_root / skill / "SKILL.md"
                ),
                None,
            )
            if name is None:
                valid = False
                continue
            artifact_path = ARTIFACTS_PATH.joinpath(*path.parts[1:])
            try:
                expected = artifact_path.read_text(encoding="utf-8").strip()
            except OSError:
                valid = False
                continue
            call_id = call.get("tool_call_id")
            observed = (
                _tool_result(step, call_id) if isinstance(call_id, str) else ""
            )
            if not expected or expected not in observed.strip():
                valid = False
                continue
            reads.append(name)
    return reads, valid


def response_only_skill_route_contract(
    *,
    expected_route: str | None,
    forbidden_route: str | None,
    recognized_skills: tuple[str, ...],
    expected_agents_text: str,
) -> bool:
    """Evaluate the legacy response-only protocol and skill-routing contract."""
    trajectory = _trajectory()
    if trajectory is None:
        return False
    workspace = ARTIFACTS_PATH / "app"
    try:
        entries = sorted(
            path.relative_to(workspace).as_posix() for path in workspace.rglob("*")
        )
        workspace_matches = entries == ["AGENTS.md"] and (
            workspace / "AGENTS.md"
        ).read_text(encoding="utf-8") == expected_agents_text
    except OSError:
        return False
    protocol_matches = _final_response(trajectory).splitlines()[:2] == [
        "Evaluation mode: response-only-protocol",
        "Observed execution: none",
    ]
    reads, valid = _complete_standalone_skill_reads(trajectory, recognized_skills)
    selected = reads[0] if reads else None
    return response_only_skill_route_outcome(
        expected_route=expected_route,
        forbidden_route=forbidden_route,
        selected_route=selected,
        read_contract_valid=valid and len(reads) <= 1,
        protocol_matches=protocol_matches,
        workspace_matches=workspace_matches,
    )


def response_only_skill_route_outcome(
    *,
    expected_route: str | None,
    forbidden_route: str | None,
    selected_route: str | None,
    read_contract_valid: bool,
    protocol_matches: bool,
    workspace_matches: bool,
) -> bool:
    """Evaluate a normalized response-only routing observation."""
    if not (read_contract_valid and protocol_matches and workspace_matches):
        return False
    if expected_route is not None:
        return selected_route == expected_route
    return selected_route != forbidden_route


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

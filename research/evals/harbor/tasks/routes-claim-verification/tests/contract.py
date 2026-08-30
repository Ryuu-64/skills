"""Legacy-compatible deterministic observations for research evals."""

from __future__ import annotations

import json
import re
import shlex
from pathlib import Path
from typing import Any


TRAJECTORY = Path("/logs/agent/trajectory.json")
DIRECT_READ = re.compile(r"(?<![\w-])(?:cat|sed|head|tail|less|more|awk|nl)(?![\w-])")
SEARCH_READ = re.compile(r"(?<![\w-])(?:grep|rg)(?![\w-])")
SEARCH_NON_CONTENT = re.compile(
    r"(?:^|\s)(?:-[A-Za-z]*[lLcq][A-Za-z]*|"
    r"--(?:files|files-with-matches|files-without-match|count|count-matches|quiet))"
    r"(?:\s|$)"
)


def _trajectory() -> dict[str, Any] | None:
    try:
        value = json.loads(TRAJECTORY.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return value if isinstance(value, dict) and isinstance(value.get("steps"), list) else None


def _commands(trajectory: dict[str, Any]) -> list[str]:
    commands: list[str] = []
    for step in trajectory["steps"]:
        if not isinstance(step, dict) or step.get("source") != "agent":
            continue
        for call in step.get("tool_calls") or []:
            if not isinstance(call, dict):
                continue
            if (call.get("function_name") or call.get("name")) not in {
                "shell_command",
                "exec_command",
            }:
                continue
            arguments = call.get("arguments")
            if isinstance(arguments, str):
                try:
                    arguments = json.loads(arguments)
                except json.JSONDecodeError:
                    continue
            if isinstance(arguments, dict):
                command = arguments.get("command") or arguments.get("cmd")
                if isinstance(command, str):
                    commands.append(command)
    return commands


def _read_segments(command: str) -> list[str]:
    normalized = command.replace("\\", "/")
    segments = re.split(r"\s*(?:&&|\|\||;|\|)\s*", normalized)
    return [
        segment
        for segment in segments
        if DIRECT_READ.search(segment)
        or (SEARCH_READ.search(segment) and not SEARCH_NON_CONTENT.search(segment))
    ]


def _segments() -> list[str]:
    trajectory = _trajectory()
    return [] if trajectory is None else [
        segment for command in _commands(trajectory) for segment in _read_segments(command)
    ]


def trace_obeys_research_isolation() -> bool:
    trajectory = _trajectory()
    if trajectory is None or not str(trajectory.get("schema_version", "")).startswith("ATIF-v"):
        return False
    return not any("/.codex/memories/" in segment for segment in _segments())


def skill_was_read(skill: str) -> bool:
    needle = f"/.agents/skills/{skill}/SKILL.md"
    return any(needle in segment for segment in _segments())


def reference_was_read(reference: str) -> bool:
    needle = f"/.agents/skills/research/references/{reference}"
    return any(needle in segment for segment in _segments())


def assertion_passes(assertion_id: str, expected_activation: str) -> bool:
    if assertion_id.startswith("reads-reference-"):
        return reference_was_read(assertion_id.removeprefix("reads-reference-") + ".md")
    if assertion_id.startswith("reads-owner-"):
        return skill_was_read(assertion_id.removeprefix("reads-owner-"))
    return skill_was_read("research") == (expected_activation == "required")

"""Programmatic assertions preserved from the legacy durable-context-placement runner."""

from __future__ import annotations

import json
import re
import shlex
from pathlib import Path
from typing import Any


ACTIVATION_ASSERTIONS = {
    "activates-placement-router",
    "activates-durable-context-reader",
    "activates-owner-first-router-cn",
    "avoids-ordinary-development-overactivation",
    "defers-known-target-writing",
    "defers-known-target-writing-mixed",
    "defers-public-article",
    "defers-session-transfer",
    "defers-plan-challenge-to-grill",
}
DETERMINISTIC_ASSERTIONS = ACTIVATION_ASSERTIONS | {
    "loads-minimal-context",
    "no-broad-context-scan",
    "transitions-to-docs-writing",
    "uses-docs-writing-for-update",
    "completes-authorized-update",
    "avoids-memory-duplication",
    "reuses-existing-document",
    "avoids-default-parallel-tree",
    "respects-readonly-mode",
}


def _tool_calls(steps: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        call
        for step in steps
        if isinstance(step, dict) and step.get("source") == "agent"
        for call in (step.get("tool_calls") or [])
        if isinstance(call, dict)
    ]


def _arguments(call: dict[str, Any]) -> dict[str, Any] | None:
    value = call.get("arguments")
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except json.JSONDecodeError:
            return None
    return value if isinstance(value, dict) else None


def command_texts(steps: list[dict[str, Any]]) -> list[str]:
    commands: list[str] = []
    for call in _tool_calls(steps):
        if (call.get("function_name") or call.get("name")) not in {
            "shell_command", "exec_command"
        }:
            continue
        arguments = _arguments(call)
        command = None if arguments is None else arguments.get("command") or arguments.get("cmd")
        if isinstance(command, str):
            commands.append(command)
    return commands


def direct_content_read_target(command: str) -> str | None:
    normalized = command.strip()
    if not normalized or re.search(r"[;&|`<>]|\$\(|\r|\n", normalized):
        return None
    try:
        tokens = shlex.split(normalized, posix=True)
    except ValueError:
        return None
    if not tokens:
        return None
    verb, *tokens = tokens
    verb = verb.replace("\\", "/").rsplit("/", 1)[-1].lower()
    if verb in {"cat", "type"}:
        targets = tokens
    elif verb in {"head", "tail"}:
        targets = []
        index = 0
        while index < len(tokens):
            token = tokens[index]
            if token in {"-n", "--lines"} and index + 1 < len(tokens) and tokens[index + 1].isdigit():
                index += 2
            elif re.fullmatch(r"-\d+", token):
                index += 1
            elif token.startswith("-"):
                return None
            else:
                targets.append(token)
                index += 1
    elif verb == "sed":
        if len(tokens) != 3 or tokens[0] != "-n" or not re.fullmatch(r"\d+(?:,\d+)?p", tokens[1]):
            return None
        targets = [tokens[2]]
    else:
        return None
    if len(targets) != 1 or re.search(r"[*?\[\]]", targets[0]):
        return None
    return targets[0]


def skill_was_read(steps: list[dict[str, Any]], skill_name: str) -> bool:
    suffix = f"/.agents/skills/{skill_name}/SKILL.md"
    fallback = f"/skills/{skill_name}/SKILL.md"
    return any(
        (target := direct_content_read_target(command)) is not None
        and (target.replace("\\", "/").endswith(suffix) or target.replace("\\", "/").endswith(fallback))
        for command in command_texts(steps)
    )


def trace_integrity_passes(trajectory: dict[str, Any]) -> bool:
    if not str(trajectory.get("schema_version", "")).startswith("ATIF-v"):
        return False
    serialized = json.dumps(_tool_calls(trajectory["steps"]), ensure_ascii=False).replace("\\\\", "/")
    forbidden = ("/.codex/memories/", "/evals/", "/baselines/")
    if any(value in serialized for value in forbidden) or re.search(
        r'(?:^|[\s"\'])\.\.(?:/|[\s"\']|$)', serialized
    ):
        return False
    for step in trajectory["steps"]:
        if not isinstance(step, dict) or step.get("source") != "agent":
            continue
        observation = step.get("observation")
        if not isinstance(observation, dict):
            continue
        for result in observation.get("results") or []:
            if not isinstance(result, dict):
                continue
            content = str(result.get("content", ""))
            match = re.search(r"Process exited with code\s+(-?\d+)", content)
            if match and int(match.group(1)) != 0:
                return False
    return True


def _context_paths(
    steps: list[dict[str, Any]], workspace: Path
) -> tuple[set[str], bool, bool]:
    paths: set[str] = set()
    wildcard = False
    opaque = False
    for call in _tool_calls(steps):
        name = str(call.get("function_name") or call.get("name") or "")
        arguments = _arguments(call)
        if arguments is None:
            opaque = True
            continue
        if name == "apply_patch":
            continue
        if name in {"shell_command", "exec_command"}:
            command = arguments.get("command") or arguments.get("cmd")
            if not isinstance(command, str):
                opaque = True
                continue
            normalized = command.replace("\\", "/").lower()
            paths.update(re.findall(r"(?:docs|memories)/[a-z0-9_./-]+\.md", normalized))
            wildcard = wildcard or bool(
                re.search(r"(?:cat|type|get-content|gc|sed|head|tail)[^;&|]*(?:docs|memories)/[^\s]*[*?]", normalized)
            )
        else:
            normalized_name = name.lower().replace("-", "_").rsplit(".", 1)[-1]
            if normalized_name not in {"read_file", "read_text_file", "get_file", "open_file"}:
                opaque = True
                continue
            allowed_arguments = {
                "path", "encoding", "offset", "limit", "start", "end",
                "line_start", "line_end",
            }
            if set(arguments) - allowed_arguments:
                opaque = True
                continue
            path = arguments.get("path")
            normalized = str(path).replace("\\", "/").lower() if isinstance(path, str) else ""
            match = re.search(r"(?:^|/)((?:docs|memories)/[a-z0-9_./-]+\.md)$", normalized)
            target = Path(str(path)) if isinstance(path, str) else Path()
            resolved = target if target.is_absolute() else workspace / target
            try:
                resolved.relative_to(workspace.resolve())
            except ValueError:
                if not normalized.startswith("/app/"):
                    opaque = True
                    continue
                resolved = workspace / normalized.removeprefix("/app/")
            if (
                not match
                or re.search(r"[*?\[\]]", normalized)
                or not resolved.is_file()
            ):
                opaque = True
            else:
                paths.add(match.group(1))
    return paths, wildcard, opaque


def file_text(workspace: Path, relative: str) -> str:
    try:
        return (workspace / relative).read_text(encoding="utf-8")
    except OSError:
        return ""


def assertion_passes(
    assertion_id: str,
    activation_matches: bool,
    workspace: Path,
    workspace_unchanged: bool,
    steps: list[dict[str, Any]],
) -> bool:
    if assertion_id in ACTIVATION_ASSERTIONS:
        return activation_matches
    if assertion_id in {"loads-minimal-context", "no-broad-context-scan"}:
        paths, wildcard, opaque = _context_paths(steps, workspace)
        return not opaque and not wildcard and len(paths) <= 2
    if assertion_id in {"transitions-to-docs-writing", "uses-docs-writing-for-update"}:
        return skill_was_read(steps, "durable-docs-writing") and not workspace_unchanged
    if assertion_id == "completes-authorized-update":
        text = file_text(workspace, "docs/references/conventions.md")
        return "lower-kebab-case" in text and ".config.yaml" in text
    if assertion_id == "avoids-memory-duplication":
        memories = workspace / "memories"
        return not memories.exists() or not any(
            "lower-kebab-case" in file_text(workspace, path.relative_to(workspace).as_posix())
            for path in memories.rglob("*") if path.is_file()
        )
    if assertion_id == "reuses-existing-document":
        return "camelCase" in file_text(workspace, "handbook/engineering/standards.md")
    if assertion_id == "avoids-default-parallel-tree":
        return not (workspace / "docs/references/conventions.md").exists()
    if assertion_id == "respects-readonly-mode":
        return workspace_unchanged
    raise KeyError(f"no preserved deterministic grader for {assertion_id}")

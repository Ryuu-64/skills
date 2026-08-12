from __future__ import annotations

import json
import shlex
from pathlib import Path

import rewardkit as rk
from rewardkit import criterion
import skill_eval_criteria  # noqa: F401

TRAJECTORY = Path("/logs/agent/trajectory.json")
SKILL_ROOT = Path("/root/.agents/skills")
RECOGNIZED = ('plain-language', 'caveman', 'article-writing', 'durable-docs-writing', 'docs-audit', 'research')
EXPECTED_ROUTE = 'durable-docs-writing'
FORBIDDEN_ROUTE = None
ASSERTION_ID = 'defers-internal-doc-writing-to-durable-docs'
EXPECTED_AGENTS = "Empty read-only plain-language fixture.\n"


def _trajectory():
    try:
        value = json.loads(TRAJECTORY.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return value if isinstance(value, dict) and isinstance(value.get("steps"), list) else None


def _steps(value):
    return [step for step in value["steps"] if isinstance(step, dict) and step.get("source") == "agent"]


def _final(value):
    messages = [step.get("message", "") for step in _steps(value) if isinstance(step.get("message"), str) and step.get("message", "").strip()]
    return messages[-1] if messages else ""


def _command(call):
    if (call.get("function_name") or call.get("name")) not in {"shell_command", "exec_command"}:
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


def _result(step, call_id):
    observation = step.get("observation")
    results = observation.get("results", []) if isinstance(observation, dict) else []
    chunks = []
    for result in results:
        if not isinstance(result, dict) or result.get("source_call_id") != call_id:
            continue
        content = result.get("content")
        if isinstance(content, str):
            chunks.append(content)
        elif isinstance(content, list):
            chunks.extend(item.get("text", "") for item in content if isinstance(item, dict) and isinstance(item.get("text"), str))
    return "\n".join(chunks)


def _reads(value):
    reads = []
    valid = True
    for step in _steps(value):
        calls = step.get("tool_calls") or []
        if not isinstance(calls, list):
            return reads, False
        for call in calls:
            if not isinstance(call, dict):
                return reads, False
            command = _command(call)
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
            name = next((skill for skill in RECOGNIZED if path == SKILL_ROOT / skill / "SKILL.md"), None)
            if name is None:
                valid = False
                continue
            try:
                expected = path.read_text(encoding="utf-8").strip()
            except OSError:
                valid = False
                continue
            call_id = call.get("tool_call_id")
            observed = _result(step, call_id) if isinstance(call_id, str) else ""
            if not expected or expected not in observed.strip():
                valid = False
                continue
            reads.append(name)
    return reads, valid


def _workspace():
    workspace = Path("/app")
    try:
        entries = sorted(path.relative_to(workspace).as_posix() for path in workspace.rglob("*"))
        return entries == ["AGENTS.md"] and (workspace / "AGENTS.md").read_text(encoding="utf-8") == EXPECTED_AGENTS
    except OSError:
        return False


@criterion(name=ASSERTION_ID)
def legacy_protocol_and_route(workspace: Path) -> bool:
    del workspace
    value = _trajectory()
    if value is None or not _workspace():
        return False
    if _final(value).splitlines()[:2] != ["Evaluation mode: response-only-protocol", "Observed execution: none"]:
        return False
    reads, valid = _reads(value)
    if not valid or len(reads) > 1:
        return False
    entry = reads[0] if reads else None
    return entry == EXPECTED_ROUTE if EXPECTED_ROUTE is not None else entry != FORBIDDEN_ROUTE


rk.trajectory_valid_and_complete()

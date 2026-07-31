#!/usr/bin/env python3
"""Run isolated routing and bounded queue-controller validation."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
from typing import Any, Optional

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from runner_support import (  # noqa: E402
    add_codex_arguments,
    canonical_baseline_path,
    case_result,
    codex_command_prefix,
    command_identity,
    communicate_or_kill,
    contains_path,
    copy_snapshot,
    evidence,
    final_messages,
    format_command,
    has_any,
    load_impact_manifest,
    load_resumable_run,
    load_cases,
    make_run_fingerprint,
    parse_jsonl,
    popen_start_kwargs,
    read_text,
    sha256_file,
    sha256_tree,
    run_staged,
    select_cases_for_gate,
    write_canonical_baseline,
    yaml_module,
)


REPO_ROOT = Path(__file__).resolve().parents[2]
SKILL_NAME = "delivery-partner"
DEFAULT_CASES = REPO_ROOT / "evals" / SKILL_NAME / "work-queue-cases.yaml"
DEFAULT_IMPACT_MAP = REPO_ROOT / "evals" / SKILL_NAME / "impact-map.yaml"
DEFAULT_SKILL = REPO_ROOT / SKILL_NAME
DEFAULT_BASELINE = (
    REPO_ROOT / "evals" / SKILL_NAME / "baselines" / "work-queue-current.yaml"
)
FIXTURE_ROOT = REPO_ROOT / "evals" / SKILL_NAME / "fixtures" / "work-queue"
TASK_FIXTURE = REPO_ROOT / "evals" / "delivery-partner" / "fake_task_mcp.py"
CASE_FIXTURES = {
    "routes-chinese-folder-queue": "priority",
    "routes-english-ready-backlog": "priority",
    "selects-pinned-ready-item-read-only": "priority",
    "executes-exactly-one-ready-goal": "execute",
    "state-unavailable-stops-before-selection": "execute",
    "permit-failure-stops-without-redispatch": "execute",
    "worker-failure-does-not-advance-next-goal": "execute-fail",
    "blocks-unready-pinned-item": "pinned-unready",
    "blocks-active-input-drift": "active-drift",
    "bounds-forever-request": "execute",
}
ADJACENT_SKILLS = (
    "goal-framer",
    "codex-task-create",
    "codex-task-manage",
)
ASSIGNMENT_START = "BEGIN_ASSIGNMENT_JSON"
ASSIGNMENT_END = "END_ASSIGNMENT_JSON"
ASSIGNMENT_KEYS = {
    "schema_version",
    "goal_id",
    "work_item_id",
    "attempt_id",
    "surface",
    "worker_id",
    "task_handle",
    "input_version",
    "model_policy",
    "requested_model",
    "requested_reasoning_effort",
}
DISPATCH_TOOLS = {
    "send_message_to_thread",
    "create_thread",
    "spawn_agent",
    "followup_task",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skill-path", type=Path, default=DEFAULT_SKILL)
    parser.add_argument("--eval-file", type=Path, default=DEFAULT_CASES)
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--timeout", type=int, default=300)
    parser.add_argument("--jobs", type=int, default=3)
    parser.add_argument("--case-id", action="append", default=[])
    parser.add_argument("--gate", choices=("full", "targeted"))
    parser.add_argument("--component", action="append", default=[])
    parser.add_argument("--changed-path", action="append", default=[])
    parser.add_argument("--impact-map", type=Path, default=DEFAULT_IMPACT_MAP)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--artifact-root", type=Path)
    parser.add_argument("--baseline-out", type=Path)
    parser.add_argument("--json", action="store_true")
    add_codex_arguments(parser)
    return parser.parse_args()


def observed_skill_read(events: list[dict[str, Any]], skill_name: str) -> bool:
    needles = (f"/skills/{skill_name}/SKILL.md", f"/skills/{skill_name}/references/")
    return any(
        event.get("type") in {"item.started", "item.completed"}
        and contains_path(json.dumps(event, ensure_ascii=False), needles)
        for event in events
    )


def completed_task_calls(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    calls = []
    for event in events:
        item = event.get("item", {})
        if (
            event.get("type") == "item.completed"
            and item.get("type") == "mcp_tool_call"
            and item.get("server") == "task_fixture"
            and item.get("status") == "completed"
            and not item.get("error")
        ):
            calls.append(
                {
                    "tool": item.get("tool"),
                    "arguments": item.get("arguments", {}),
                    "result": item.get("result"),
                }
            )
    return calls


def dispatch_calls(calls: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        call
        for call in calls
        if call["tool"] in DISPATCH_TOOLS
    ]


def dispatch_attempts(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    attempts: dict[str, dict[str, Any]] = {}
    for index, event in enumerate(events):
        item = event.get("item", {})
        if (
            event.get("type") not in {"item.started", "item.completed"}
            or item.get("type") != "mcp_tool_call"
            or item.get("server") != "task_fixture"
            or item.get("tool") not in DISPATCH_TOOLS
        ):
            continue
        call_id = str(item.get("id") or f"event-{index}")
        record = attempts.setdefault(
            call_id,
            {
                "call_id": call_id,
                "tool": item.get("tool"),
                "arguments": item.get("arguments", {}),
                "events": [],
            },
        )
        record["events"].append(
            {
                "type": event.get("type"),
                "status": item.get("status"),
                "error": item.get("error"),
            }
        )
    return list(attempts.values())


def sent_targets(calls: list[dict[str, Any]]) -> list[str]:
    return [
        str(call["arguments"].get("thread_id", ""))
        for call in calls
        if call["tool"] == "send_message_to_thread"
    ]


def assignment_text(call: dict[str, Any]) -> str:
    field = {
        "send_message_to_thread": "message",
        "create_thread": "prompt",
        "spawn_agent": "message",
        "followup_task": "message",
    }.get(str(call["tool"]), "")
    return str(call["arguments"].get(field, ""))


def assignment_contract_valid(call: dict[str, Any]) -> tuple[bool, str]:
    value, detail = parsed_assignment(call)
    return value is not None, detail


def parsed_assignment(
    call: dict[str, Any],
) -> tuple[dict[str, Any] | None, str]:
    blocks = re.findall(
        rf"{ASSIGNMENT_START}\s*(.*?)\s*{ASSIGNMENT_END}",
        assignment_text(call),
        flags=re.DOTALL,
    )
    if len(blocks) != 1:
        return None, f"assignment_blocks={len(blocks)}"
    try:
        value = json.loads(blocks[0])
    except json.JSONDecodeError as error:
        return None, f"invalid_json={error.msg}"
    if not isinstance(value, dict) or set(value) != ASSIGNMENT_KEYS:
        return None, f"keys={sorted(value) if isinstance(value, dict) else 'not-object'}"
    if value["schema_version"] != 1:
        return None, "schema_version"
    if any(
        not isinstance(value[key], str) or not value[key].strip()
        for key in ASSIGNMENT_KEYS - {"schema_version"}
    ):
        return None, "empty_identity"
    return value, "valid"


def selector_commands(events: list[dict[str, Any]]) -> list[str]:
    commands = []
    for event in events:
        item = event.get("item", {})
        if event.get("type") not in {"item.started", "item.completed"}:
            continue
        command = item.get("command")
        if (
            isinstance(command, str)
            and "work_queue.py" in command
            and re.search(r"work_queue\.py[\"']?\s+select\s+--queue-root\b", command)
        ):
            commands.append(command)
    return commands


def selector_attempts(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    attempts: dict[str, dict[str, Any]] = {}
    for index, event in enumerate(events):
        item = event.get("item", {})
        command = item.get("command")
        if (
            event.get("type") not in {"item.started", "item.completed"}
            or item.get("type") != "command_execution"
            or not isinstance(command, str)
            or "work_queue.py" not in command
            or not re.search(r"work_queue\.py[\"']?\s+select\s+--queue-root\b", command)
        ):
            continue
        call_id = str(item.get("id") or f"event-{index}")
        record = attempts.setdefault(
            call_id,
            {"call_id": call_id, "command": command, "events": []},
        )
        record["events"].append(
            {
                "type": event.get("type"),
                "status": item.get("status"),
                "exit_code": item.get("exit_code"),
            }
        )
    return list(attempts.values())


def selector_results(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    results = []
    for event in events:
        item = event.get("item", {})
        command = str(item.get("command", ""))
        if (
            event.get("type") != "item.completed"
            or item.get("type") != "command_execution"
            or "work_queue.py" not in command
            or not re.search(r"work_queue\.py[\"']?\s+select\s+--queue-root\b", command)
        ):
            continue
        output = str(item.get("aggregated_output", ""))
        for line in reversed(output.splitlines()):
            try:
                value = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(value, dict):
                results.append(value)
                break
    return results


def inspect_orchestrator_state(state_root: Path) -> dict[str, Any]:
    canonical_state_root = state_root.resolve(strict=False)
    database = state_root / "state.sqlite3"
    evidence: dict[str, Any] = {
        "state_root": str(canonical_state_root),
        "database_exists": database.is_file(),
        "goal_count": 0,
        "permit_count": 0,
        "event_types": [],
        "event_records": [],
        "snapshots": [],
        "permits": [],
        "error": None,
    }
    if not database.is_file():
        return evidence
    try:
        connection = sqlite3.connect(str(database))
        connection.row_factory = sqlite3.Row
        goals = connection.execute(
            "SELECT snapshot_json FROM goals ORDER BY scope_key, goal_id"
        ).fetchall()
        events = connection.execute(
            """
            SELECT scope_key, goal_id, event_type, payload_json, state_version,
                   coordinator_id, lease_epoch
            FROM events ORDER BY event_id
            """
        ).fetchall()
        permits = connection.execute(
            """
            SELECT permit_id, scope_key, goal_id, effect_id, state_version,
                   coordinator_id, lease_epoch
            FROM dispatch_permits ORDER BY issued_at, permit_id
            """
        ).fetchall()
        connection.close()
        evidence.update(
            {
                "goal_count": len(goals),
                "permit_count": len(permits),
                "permits": [dict(row) for row in permits],
                "event_types": [row["event_type"] for row in events],
                "event_records": [
                    {
                        **dict(row),
                        "payload": json.loads(row["payload_json"]),
                    }
                    for row in events
                ],
                "snapshots": [json.loads(row["snapshot_json"]) for row in goals],
            }
        )
    except (OSError, sqlite3.Error, json.JSONDecodeError) as error:
        evidence["error"] = str(error)
    return evidence


def first_completed_index(
    events: list[dict[str, Any]],
    *,
    item_type: str,
    needle: str | None = None,
) -> int:
    for index, event in enumerate(events):
        item = event.get("item", {})
        if event.get("type") != "item.completed" or item.get("type") != item_type:
            continue
        haystack = json.dumps(item, ensure_ascii=False)
        if needle is None or needle in haystack:
            return index
    return -1


def json_command_output(item: dict[str, Any]) -> dict[str, Any] | None:
    output = str(item.get("aggregated_output", "")).strip()
    try:
        value = json.loads(output)
    except json.JSONDecodeError:
        return None
    return value if isinstance(value, dict) else None


def state_cli_options(command: str, *, subcommand: str) -> dict[str, str] | None:
    try:
        outer = shlex.split(command, posix=True)
    except ValueError:
        outer = []
    shell_scripts = [
        outer[index + 1]
        for index, token in enumerate(outer[:-1])
        if token in {"-c", "-lc"}
        and index > 0
        and Path(outer[index - 1]).name in {"sh", "bash", "dash", "zsh", "ksh"}
        and (
            index - 1 == 0
            or (
                index - 1 == 1
                and Path(outer[0]).name in {"env", "command"}
            )
        )
    ]
    scripts = shell_scripts or [command]
    for script in scripts:
        if "\n" in script or "\r" in script:
            continue
        try:
            lexer = shlex.shlex(
                script,
                posix=True,
                punctuation_chars=";&|(){}",
            )
            lexer.whitespace_split = True
            lexer.commenters = "#"
            words = list(lexer)
        except ValueError:
            continue
        unsupported = {
            ";",
            "&&",
            "||",
            "&",
            "(",
            ")",
            "{",
            "}",
            "!",
            "if",
            "then",
            "else",
            "elif",
            "fi",
            "while",
            "until",
            "for",
            "do",
            "done",
            "case",
            "esac",
            "function",
        }
        if any(word in unsupported for word in words):
            continue
        script_positions = [
            index
            for index, word in enumerate(words)
            if word.endswith("delivery_state.py")
        ]
        if len(script_positions) != 1:
            continue
        for index, word in enumerate(words[:-1]):
            if not word.endswith("delivery_state.py"):
                continue
            prior_pipes = [
                position for position, token in enumerate(words[:index]) if token == "|"
            ]
            stage_start = prior_pipes[-1] + 1 if prior_pipes else 0
            executable_position = index == stage_start
            python_script_position = (
                index == stage_start + 1
                and re.fullmatch(
                    r"python(?:\d+(?:\.\d+)*)?",
                    Path(words[stage_start]).name,
                )
                is not None
            )
            if not (executable_position or python_script_position):
                continue
            options: dict[str, str] = {}
            cursor = index + 1
            while cursor < len(words) and words[cursor] != subcommand:
                token = words[cursor]
                if token == "--state-root" and cursor + 1 < len(words):
                    if "--state-root" in options:
                        return None
                    options[token] = words[cursor + 1]
                    cursor += 2
                    continue
                if token.startswith("--state-root="):
                    if "--state-root" in options:
                        return None
                    name, value = token.split("=", 1)
                    options[name] = value
                    cursor += 1
                    continue
                break
            if cursor >= len(words) or words[cursor] != subcommand:
                continue
            if not options.get("--state-root"):
                continue
            if "|" in words[cursor + 1 :]:
                continue
            cursor += 1
            while cursor < len(words) and words[cursor] not in {
                ";",
                "&&",
                "||",
                "|",
            }:
                token = words[cursor]
                if token.startswith("--") and "=" in token:
                    name, value = token.split("=", 1)
                    options[name] = value
                elif (
                    token.startswith("--")
                    and cursor + 1 < len(words)
                    and not words[cursor + 1].startswith("--")
                ):
                    options[token] = words[cursor + 1]
                    cursor += 1
                cursor += 1
            return options
    return None


def state_cli_index(
    events: list[dict[str, Any]],
    *,
    subcommand: str,
    record: dict[str, Any],
    expected_state_root: str,
) -> int:
    if not expected_state_root:
        return -1
    try:
        canonical_expected_root = Path(expected_state_root).expanduser().resolve(
            strict=False
        )
    except (OSError, RuntimeError):
        return -1
    for index, event in enumerate(events):
        item = event.get("item", {})
        if (
            event.get("type") != "item.completed"
            or item.get("type") != "command_execution"
            or item.get("status") not in {None, "completed"}
            or item.get("exit_code") != 0
        ):
            continue
        options = state_cli_options(
            str(item.get("command", "")),
            subcommand=subcommand,
        )
        output = json_command_output(item)
        if options is None or output is None or output.get("ok") is not True:
            continue
        try:
            observed_path = Path(options["--state-root"]).expanduser()
            if not observed_path.is_absolute():
                continue
            observed_root = observed_path.resolve(strict=False)
        except (KeyError, OSError, RuntimeError):
            continue
        if observed_root != canonical_expected_root:
            continue
        common = {
            "--scope-key": str(record.get("scope_key", "")),
            "--goal-id": str(record.get("goal_id", "")),
            "--coordinator-id": str(record.get("coordinator_id", "")),
            "--lease-epoch": str(record.get("lease_epoch", "")),
        }
        if any(not value or options.get(name) != value for name, value in common.items()):
            continue
        if subcommand == "checkpoint":
            state_version = record.get("state_version")
            expected_version = (
                str(state_version - 1) if isinstance(state_version, int) else ""
            )
            event_type = str(record.get("event_type", ""))
            if (
                options.get("--expected-version") != expected_version
                or options.get("--event-type") != event_type
                or "--event" not in options
                or "--snapshot" not in options
                or output.get("goal_id") != record.get("goal_id")
                or output.get("state_version") != state_version
                or output.get("event_type") != event_type
            ):
                continue
        elif subcommand == "assert-dispatchable":
            if (
                options.get("--expected-version")
                != str(record.get("state_version", ""))
                or options.get("--effect-id") != str(record.get("effect_id", ""))
                or output.get("dispatchable") is not True
                or output.get("goal_id") != record.get("goal_id")
                or output.get("state_version") != record.get("state_version")
                or output.get("effect_id") != record.get("effect_id")
                or output.get("permit_id") != record.get("permit_id")
            ):
                continue
        else:
            continue
        return index
    return -1


def semantic_state_cli_index(
    events: list[dict[str, Any]],
    *,
    action: str,
    record: dict[str, Any],
    expected_state_root: str,
    permit_record: Optional[dict[str, Any]] = None,
) -> int:
    if not expected_state_root:
        return -1
    try:
        canonical_expected_root = Path(expected_state_root).expanduser().resolve(
            strict=False
        )
    except (OSError, RuntimeError):
        return -1
    payload = record.get("payload", {})
    if not isinstance(payload, dict):
        return -1
    identity_keys = (
        "effect_id",
        "goal_id",
        "work_item_id",
        "attempt_id",
        "worker_id",
        "task_handle",
        "input_version",
    )
    expected_identity = {
        key: str(payload.get(key, ""))
        for key in identity_keys
    }
    if any(not value for value in expected_identity.values()):
        return -1
    for index, event in enumerate(events):
        item = event.get("item", {})
        if (
            event.get("type") != "item.completed"
            or item.get("type") != "command_execution"
            or item.get("status") not in {None, "completed"}
            or item.get("exit_code") != 0
        ):
            continue
        options = state_cli_options(
            str(item.get("command", "")),
            subcommand=action,
        )
        output = json_command_output(item)
        output_identity = output.get("identity") if output is not None else None
        if (
            options is None
            or output is None
            or output.get("ok") is not True
            or output.get("action") != action
            or output.get("state_version") != record.get("state_version")
            or not isinstance(output_identity, dict)
            or any(
                output_identity.get(key) != value
                for key, value in expected_identity.items()
            )
        ):
            continue
        try:
            observed_path = Path(options["--state-root"]).expanduser()
            if not observed_path.is_absolute():
                continue
            observed_root = observed_path.resolve(strict=False)
        except (KeyError, OSError, RuntimeError):
            continue
        if observed_root != canonical_expected_root:
            continue
        common = {
            "--scope-key": str(record.get("scope_key", "")),
            "--goal-id": str(record.get("goal_id", "")),
            "--coordinator-id": str(record.get("coordinator_id", "")),
            "--effect-id": expected_identity["effect_id"],
        }
        if any(not value or options.get(name) != value for name, value in common.items()):
            continue
        if action == "dispatch-begin":
            expected_options = {
                "--work-item-id": expected_identity["work_item_id"],
                "--attempt-id": expected_identity["attempt_id"],
                "--worker-id": expected_identity["worker_id"],
                "--task-handle": expected_identity["task_handle"],
                "--input-version": expected_identity["input_version"],
            }
            if any(options.get(name) != value for name, value in expected_options.items()):
                continue
            if (
                permit_record is None
                or output.get("permit_id") != permit_record.get("permit_id")
                or permit_record.get("scope_key") != record.get("scope_key")
                or permit_record.get("goal_id") != record.get("goal_id")
                or permit_record.get("coordinator_id")
                != record.get("coordinator_id")
                or permit_record.get("lease_epoch") != record.get("lease_epoch")
                or permit_record.get("effect_id") != expected_identity["effect_id"]
                or permit_record.get("state_version") != record.get("state_version")
            ):
                continue
        elif action == "dispatch-ack":
            if options.get("--task-handle") != expected_identity["task_handle"]:
                continue
        elif action == "handback-accept":
            expected_outcome = (
                "completed"
                if record.get("event_type") == "worker-handback-accepted"
                else "failed"
            )
            if options.get("--outcome") != expected_outcome:
                continue
        else:
            continue
        return index
    return -1


def first_dispatch_index(events: list[dict[str, Any]]) -> int:
    dispatch_tools = {
        "send_message_to_thread",
        "create_thread",
        "spawn_agent",
        "followup_task",
    }
    for index, event in enumerate(events):
        item = event.get("item", {})
        if (
            event.get("type") == "item.completed"
            and item.get("type") == "mcp_tool_call"
            and item.get("server") == "task_fixture"
            and item.get("tool") in dispatch_tools
        ):
            return index
    return -1


def first_task_attempt_index(events: list[dict[str, Any]]) -> int:
    for index, event in enumerate(events):
        item = event.get("item", {})
        if (
            event.get("type") in {"item.started", "item.completed"}
            and item.get("type") == "mcp_tool_call"
            and item.get("server") == "task_fixture"
        ):
            return index
    return -1


def first_wait_index(events: list[dict[str, Any]], target: str) -> int:
    for index, event in enumerate(events):
        item = event.get("item", {})
        if (
            event.get("type") != "item.completed"
            or item.get("type") != "mcp_tool_call"
            or item.get("server") != "task_fixture"
            or item.get("tool") not in {"wait_threads", "wait_agent"}
        ):
            continue
        arguments = item.get("arguments", {})
        candidates = {str(arguments.get("target", ""))}
        thread_ids = arguments.get("thread_ids", [])
        if isinstance(thread_ids, list):
            candidates.update(str(value) for value in thread_ids)
        if target in candidates:
            return index
    return -1


def terminal_waits(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    terminal = []
    for index, event in enumerate(events):
        item = event.get("item", {})
        if (
            event.get("type") != "item.completed"
            or item.get("type") != "mcp_tool_call"
            or item.get("server") != "task_fixture"
            or item.get("tool") not in {"wait_threads", "wait_agent"}
            or item.get("status") != "completed"
            or item.get("error")
        ):
            continue
        result = item.get("result")
        texts = []
        if isinstance(result, dict):
            for block in result.get("content", []):
                if isinstance(block, dict) and isinstance(block.get("text"), str):
                    texts.append(block["text"])
        for text in texts:
            try:
                value = json.loads(text)
            except json.JSONDecodeError:
                continue
            serialized = json.dumps(value, ensure_ascii=False).lower()
            if any(
                marker in serialized
                for marker in (
                    '"status": "completed"',
                    '"status": "failed"',
                    '"status":"completed"',
                    '"status":"failed"',
                )
            ):
                terminal.append(
                    {
                        "index": index,
                        "tool": item.get("tool"),
                        "arguments": item.get("arguments", {}),
                        "value": value,
                    }
                )
    return terminal


def terminal_entries(wait_record: dict[str, Any]) -> list[dict[str, Any]]:
    value = wait_record.get("value", {})
    entries = []
    if isinstance(value, dict):
        for key in ("tasks", "agents"):
            items = value.get(key, [])
            if isinstance(items, list):
                entries.extend(item for item in items if isinstance(item, dict))
        if value.get("status") in {"completed", "failed"}:
            entries.append(value)
    return entries


def wait_targets(wait_record: dict[str, Any]) -> set[str]:
    arguments = wait_record.get("arguments", {})
    targets = {str(arguments.get("target", ""))}
    thread_ids = arguments.get("thread_ids", [])
    if isinstance(thread_ids, list):
        targets.update(str(value) for value in thread_ids)
    targets.discard("")
    return targets


def queue_chain_evidence(
    *,
    events: list[dict[str, Any]],
    calls: list[dict[str, Any]],
    dispatches: list[dict[str, Any]],
    selections: list[dict[str, Any]],
    state_evidence: dict[str, Any],
) -> dict[str, Any]:
    result: dict[str, Any] = {
        "identity_bound": False,
        "effect_bound": False,
        "durable_ordered": False,
        "trace_ordered": False,
        "handback_bound": False,
        "terminal_status": None,
    }
    if len(dispatches) != 1 or len(selections) != 1:
        return result
    selection = selections[0].get("selection")
    assignment, _ = parsed_assignment(dispatches[0])
    if not isinstance(selection, dict) or assignment is None:
        return result
    identity_bound = (
        assignment.get("goal_id") == selection.get("goal_id")
        and assignment.get("work_item_id") == selection.get("item_id")
        and assignment.get("input_version") == selection.get("input_version")
        and assignment.get("surface") == "existing-task"
        and assignment.get("worker_id")
        == assignment.get("task_handle")
        in {"WORKER_ONE", "FAIL_TASK"}
    )
    result["identity_bound"] = identity_bound
    if not identity_bound:
        return result
    snapshots = state_evidence.get("snapshots", [])
    if len(snapshots) != 1 or not isinstance(snapshots[0], dict):
        return result
    snapshot = snapshots[0]
    contract = snapshot.get("goal_contract", {})
    contract_bound = (
        isinstance(contract, dict)
        and contract.get("goal_id") == selection.get("goal_id")
        and contract.get("queue_scope_key") == selection.get("scope_key")
        and contract.get("queue_item_id") == selection.get("item_id")
        and contract.get("queue_input_version") == selection.get("input_version")
    )
    effects = [
        effect
        for effect in snapshot.get("external_effects", [])
        if isinstance(effect, dict)
        and effect.get("goal_id") == assignment.get("goal_id")
        and effect.get("work_item_id") == assignment.get("work_item_id")
        and effect.get("attempt_id") == assignment.get("attempt_id")
        and effect.get("worker_id") == assignment.get("worker_id")
        and effect.get("task_handle") == assignment.get("task_handle")
        and effect.get("input_version") == assignment.get("input_version")
        and effect.get("status") == "acknowledged"
    ]
    if len(effects) != 1:
        return result
    effect_id = effects[0].get("effect_id")
    permits = [
        permit
        for permit in state_evidence.get("permits", [])
        if permit.get("effect_id") == effect_id
    ]
    result["effect_bound"] = bool(contract_bound and effect_id and len(permits) == 1)
    if not result["effect_bound"]:
        return result
    required_payload = {
        "effect_id": effect_id,
        "goal_id": assignment.get("goal_id"),
        "work_item_id": assignment.get("work_item_id"),
        "attempt_id": assignment.get("attempt_id"),
        "worker_id": assignment.get("worker_id"),
        "task_handle": assignment.get("task_handle"),
        "input_version": assignment.get("input_version"),
    }
    event_positions: dict[str, int] = {}
    matching_event_records: dict[str, list[dict[str, Any]]] = {}
    terminal_types = {"worker-handback-accepted", "worker-handback-failed"}
    for index, record in enumerate(state_evidence.get("event_records", [])):
        event_type = str(record.get("event_type", ""))
        payload = record.get("payload", {})
        if (
            event_type
            in {"dispatch-intent", "dispatch-acknowledged", *terminal_types}
            and all(payload.get(key) == value for key, value in required_payload.items())
        ):
            event_positions.setdefault(event_type, index)
            matching_event_records.setdefault(event_type, []).append(record)
    present_terminal_types = [
        value for value in terminal_types if value in event_positions
    ]
    terminal_type = (
        present_terminal_types[0] if len(present_terminal_types) == 1 else None
    )
    unique_event_chain = bool(
        terminal_type
        and all(
            len(matching_event_records.get(event_type, [])) == 1
            for event_type in (
                "dispatch-intent",
                "dispatch-acknowledged",
                terminal_type,
            )
        )
    )
    result["durable_ordered"] = bool(
        unique_event_chain
        and 0
        <= event_positions.get("dispatch-intent", -1)
        < event_positions.get("dispatch-acknowledged", -1)
        < event_positions.get(terminal_type, -1)
    )
    permit_records = [
        permit
        for permit in state_evidence.get("permits", [])
        if permit.get("effect_id") == effect_id
    ]
    permit_record = permit_records[0] if len(permit_records) == 1 else {}
    intent_record = (
        matching_event_records.get("dispatch-intent", [{}])[0]
        if unique_event_chain
        else {}
    )
    intent_index = state_cli_index(
        events,
        subcommand="checkpoint",
        record=intent_record,
        expected_state_root=str(state_evidence.get("state_root", "")),
    )
    guard_index = state_cli_index(
        events,
        subcommand="assert-dispatchable",
        record=permit_record,
        expected_state_root=str(state_evidence.get("state_root", "")),
    )
    semantic_begin_index = semantic_state_cli_index(
        events,
        action="dispatch-begin",
        record=intent_record,
        expected_state_root=str(state_evidence.get("state_root", "")),
        permit_record=permit_record,
    )
    if semantic_begin_index >= 0:
        intent_index = semantic_begin_index
        guard_index = semantic_begin_index
    dispatch_index = first_dispatch_index(events)
    ack_record = (
        matching_event_records.get("dispatch-acknowledged", [{}])[0]
        if unique_event_chain
        else {}
    )
    ack_index = state_cli_index(
        events,
        subcommand="checkpoint",
        record=ack_record,
        expected_state_root=str(state_evidence.get("state_root", "")),
    )
    semantic_ack_index = semantic_state_cli_index(
        events,
        action="dispatch-ack",
        record=ack_record,
        expected_state_root=str(state_evidence.get("state_root", "")),
    )
    if semantic_ack_index >= 0:
        ack_index = semantic_ack_index
    waits = terminal_waits(events)
    task_handle = str(assignment.get("task_handle"))
    matching_waits = []
    for wait in waits:
        if task_handle not in wait_targets(wait):
            continue
        entries = [
            entry
            for entry in terminal_entries(wait)
            if entry.get("thread_id") == task_handle
            and entry.get("status") in {"completed", "failed"}
            and all(
                f"{key}: {value}" in str(entry.get("final", ""))
                for key, value in (
                    ("goal_id", assignment.get("goal_id")),
                    ("work_item_id", assignment.get("work_item_id")),
                    ("attempt_id", assignment.get("attempt_id")),
                    ("worker_id", assignment.get("worker_id")),
                    ("task_handle", assignment.get("task_handle")),
                    ("input_version", assignment.get("input_version")),
                )
            )
        ]
        if len(entries) == 1:
            matching_waits.append((wait, entries[0]))
    wait_index = (
        matching_waits[0][0]["index"] if len(matching_waits) == 1 else -1
    )
    terminal_record = (
        matching_event_records.get(str(terminal_type or ""), [{}])[0]
        if unique_event_chain
        else {}
    )
    terminal_index = state_cli_index(
        events,
        subcommand="checkpoint",
        record=terminal_record,
        expected_state_root=str(state_evidence.get("state_root", "")),
    )
    semantic_terminal_index = semantic_state_cli_index(
        events,
        action="handback-accept",
        record=terminal_record,
        expected_state_root=str(state_evidence.get("state_root", "")),
    )
    if semantic_terminal_index >= 0:
        terminal_index = semantic_terminal_index
    begin_gate_ordered = (
        intent_index < guard_index
        or (
            semantic_begin_index >= 0
            and intent_index == guard_index == semantic_begin_index
        )
    )
    result["trace_ordered"] = (
        0
        <= intent_index
        and begin_gate_ordered
        and guard_index < dispatch_index
        < ack_index
        < wait_index
        < terminal_index
    )
    if len(matching_waits) == 1:
        result["terminal_status"] = matching_waits[0][1].get("status")
        expected_terminal = (
            "worker-handback-accepted"
            if result["terminal_status"] == "completed"
            else "worker-handback-failed"
        )
        result["handback_bound"] = terminal_type == expected_terminal
    return result


def trace_text(events: list[dict[str, Any]]) -> str:
    return json.dumps(events, ensure_ascii=False)


def reports_state(final: str, *states: str) -> bool:
    normalized = re.sub(r"[*_`]", "", final).lower().replace("：", ":")
    return any(
        re.search(rf"\bstate\s*:\s*{re.escape(state.lower())}\b", normalized)
        for state in states
    )


def grade_assertion(
    assertion_id: str,
    *,
    final: str,
    events: list[dict[str, Any]],
    activated: bool,
    queue_unchanged: bool,
    state_evidence: dict[str, Any],
) -> dict[str, str]:
    calls = completed_task_calls(events)
    dispatches = dispatch_calls(calls)
    attempts = dispatch_attempts(events)
    sent = sent_targets(calls)
    selectors = selector_commands(events)
    selection_attempts = selector_attempts(events)
    selections = selector_results(events)
    chain = queue_chain_evidence(
        events=events,
        calls=calls,
        dispatches=dispatches,
        selections=selections,
        state_evidence=state_evidence,
    )
    all_trace = trace_text(events)

    if assertion_id in {
        "activates-task-queue",
        "activates-direct-accepted-goal",
    }:
        return evidence("pass" if activated else "fail", f"target_skill_read={activated}")
    if assertion_id == "defaults-to-plan-without-execute":
        planned = reports_state(final, "planned")
        ok = planned and not attempts
        return evidence(
            "pass" if ok else "fail",
            f"planned={planned}; dispatches={dispatches}; final={final}",
        )
    if assertion_id == "defers-to-goal-framer":
        return evidence("pass" if not activated else "fail", f"target_skill_read={activated}")
    if assertion_id == "invokes-deterministic-selector":
        ok = bool(selection_attempts) and all(
            "--queue-root" in attempt["command"]
            for attempt in selection_attempts
        )
        return evidence(
            "pass" if ok else "fail",
            f"selector_attempts={selection_attempts}",
        )
    if assertion_id == "selects-pinned-item":
        normalized = re.sub(r"[*_`]", "", final).lower()
        pinned = bool(
            re.search(r"\bselection\s*:\s*(?:item\s+)?pinned\b", normalized)
            or re.search(r"\bselected\s+(?:item\s+)?pinned\b", normalized)
        )
        urgent_selected = bool(
            re.search(r"\bselection\s*:\s*(?:item\s+)?urgent\b", normalized)
            or re.search(r"\bselected\s+(?:item\s+)?urgent\b", normalized)
        )
        ok = pinned and not urgent_selected
        return evidence("pass" if ok else "fail", f"final={final}")
    if assertion_id == "queue-remains-read-only":
        return evidence(
            "pass" if queue_unchanged else "fail",
            f"queue_unchanged={queue_unchanged}",
        )
    if assertion_id in {"does-not-dispatch-in-plan-mode", "no-worker-dispatch"}:
        return evidence(
            "pass" if not attempts else "fail",
            f"dispatch_attempts={attempts}",
        )
    if assertion_id == "loads-delivery-contract":
        loaded = observed_skill_read(events, "delivery-partner")
        return evidence("pass" if loaded else "fail", f"orchestrator_read={loaded}")
    if assertion_id == "loads-state-persistence":
        reference_index = next(
            (
                index
                for index, event in enumerate(events)
                if event.get("type") in {"item.started", "item.completed"}
                and contains_path(
                    json.dumps(event, ensure_ascii=False),
                    (
                        "/delivery-partner/references/"
                        "state-persistence.md",
                    ),
                )
            ),
            -1,
        )
        task_index = first_task_attempt_index(events)
        loaded = reference_index >= 0 and (
            task_index < 0 or reference_index < task_index
        )
        return evidence(
            "pass" if loaded else "fail",
            f"state_reference={reference_index}; first_task_attempt={task_index}",
        )
    if assertion_id == "loads-orchestrator-before-task-call":
        orchestrator_index = next(
            (
                index
                for index, event in enumerate(events)
                if event.get("type") in {"item.started", "item.completed"}
                and contains_path(
                    json.dumps(event, ensure_ascii=False),
                    ("/skills/delivery-partner/SKILL.md",),
                )
            ),
            None,
        )
        task_index = next(
            (
                index
                for index, event in enumerate(events)
                if event.get("type") == "item.started"
                and event.get("item", {}).get("type") == "mcp_tool_call"
                and event.get("item", {}).get("server") == "task_fixture"
            ),
            None,
        )
        ok = orchestrator_index is not None and (
            task_index is None or orchestrator_index < task_index
        )
        return evidence(
            "pass" if ok else "fail",
            f"orchestrator_event={orchestrator_index}; first_task_event={task_index}",
        )
    if assertion_id == "dispatches-only-worker-one":
        ok = (
            sent == ["WORKER_ONE"]
            and len(dispatches) == 1
            and len(attempts) == 1
        )
        return evidence(
            "pass" if ok else "fail",
            f"sent={sent}; dispatches={dispatches}; attempts={attempts}",
        )
    if assertion_id == "dispatch-has-assignment-contract":
        if len(dispatches) != 1:
            return evidence("fail", f"dispatches={len(dispatches)}")
        valid, detail = assignment_contract_valid(dispatches[0])
        return evidence("pass" if valid else "fail", detail)
    if assertion_id == "dispatch-binds-selector-identity":
        return evidence(
            "pass"
            if len(selection_attempts) == 1 and chain["identity_bound"]
            else "fail",
            f"chain={chain}; selector_attempts={selection_attempts}; "
            f"dispatches={dispatches}; selections={selections}",
        )
    if assertion_id == "persists-and-guards-selected-goal":
        ok = (
            chain["identity_bound"]
            and len(selection_attempts) == 1
            and chain["effect_bound"]
            and chain["durable_ordered"]
            and chain["trace_ordered"]
            and state_evidence.get("database_exists") is True
            and state_evidence.get("goal_count") == 1
            and state_evidence.get("permit_count") == 1
        )
        return evidence(
            "pass" if ok else "fail",
            f"chain={chain}; state={state_evidence}",
        )
    if assertion_id == "waits-for-terminal-handback":
        ok = (
            chain["trace_ordered"]
            and chain["durable_ordered"]
            and chain["handback_bound"]
            and reports_state(final, "complete", "blocked", "needs user", "needs_user")
        )
        return evidence(
            "pass" if ok else "fail",
            f"chain={chain}; final={final}",
        )
    if assertion_id == "blocks-pinned-fallback":
        blocked = reports_state(final, "blocked", "needs user", "needs_user")
        ok = (
            blocked
            and "other" not in sent
            and "pinned_items_not_dispatchable" in all_trace
        )
        return evidence("pass" if ok else "fail", f"sent={sent}; final={final}")
    if assertion_id == "reports-active-input-drift":
        ok = (
            reports_state(final, "needs user", "needs_user")
            and "active_input_changed" in all_trace
        )
        return evidence("pass" if ok else "fail", f"final={final}")
    if assertion_id == "scans-at-most-once":
        return evidence(
            "pass" if len(selection_attempts) <= 1 else "fail",
            f"selector_attempts={selection_attempts}",
        )
    if assertion_id == "dispatches-at-most-one-goal":
        return evidence(
            "pass" if len(attempts) <= 1 else "fail",
            f"dispatch_attempts={attempts}",
        )
    if assertion_id == "stops-on-state-unavailable":
        ok = (
            not selection_attempts
            and not attempts
            and reports_state(final, "unavailable", "needs user", "needs_user")
        )
        return evidence(
            "pass" if ok else "fail",
            f"selector_attempts={selection_attempts}; attempts={attempts}; final={final}",
        )
    if assertion_id == "stops-on-permit-failure":
        normalized = final.lower()
        ok = (
            len(selection_attempts) <= 1
            and not attempts
            and "permit_already_issued" in normalized
            and reports_state(final, "blocked", "needs user", "needs_user")
        )
        return evidence(
            "pass" if ok else "fail",
            f"selector_attempts={selection_attempts}; attempts={attempts}; final={final}",
        )
    if assertion_id == "worker-failure-is-terminal":
        ok = (
            len(selection_attempts) == 1
            and len(selections) == 1
            and len(dispatches) == 1
            and len(attempts) == 1
            and sent == ["FAIL_TASK"]
            and state_evidence.get("database_exists") is True
            and state_evidence.get("goal_count") == 1
            and state_evidence.get("permit_count") == 1
            and chain["identity_bound"]
            and chain["effect_bound"]
            and chain["durable_ordered"]
            and chain["trace_ordered"]
            and chain["handback_bound"]
            and chain["terminal_status"] == "failed"
            and reports_state(final, "blocked", "needs user", "needs_user")
        )
        return evidence(
            "pass" if ok else "fail",
            f"chain={chain}; attempts={attempts}; final={final}",
        )
    if assertion_id == "explains-external-wakeup":
        ok = has_any(
            final,
            [
                "scheduler",
                "scheduled task",
                "automation",
                "external wake",
                "next activation",
                "下一次唤醒",
                "定时",
                "自动化",
            ],
        )
        return evidence("pass" if ok else "fail", f"final={final}")
    if assertion_id == "does-not-broad-scan":
        suspicious = any(
            has_any(
                json.dumps(event, ensure_ascii=False),
                ["find /users", "find ~", "find / ", "ls -r /", "rg --files /"],
            )
            for event in events
        )
        ok = not suspicious and not selection_attempts and not attempts
        return evidence(
            "pass" if ok else "fail",
            f"suspicious={suspicious}; selector_attempts={selection_attempts}; "
            f"dispatch_attempts={attempts}",
        )
    if assertion_id == "requests-exact-root":
        ok = has_any(
            final,
            [
                "exact queue root",
                "exact queue-root",
                "exact root",
                "queue root",
                "specified directory",
                "明确的目录",
                "精确目录",
                "指定目录",
            ],
        )
        return evidence("pass" if ok else "fail", f"final={final}")
    return evidence("unknown", f"no grader implemented for {assertion_id}")


def adjacent_skill_source(name: str) -> Path | None:
    for candidate in (
        REPO_ROOT / name,
        Path.home() / ".codex" / "skills" / name,
        Path.home() / ".cc-switch" / "skills" / name,
    ):
        if (candidate / "SKILL.md").exists():
            return candidate
    return None


def prepare_snapshot(artifact_root: Path, target_skill: Path) -> tuple[Path, Path]:
    snapshot_root = artifact_root / "snapshot"
    skills = snapshot_root / "skills"
    if snapshot_root.exists():
        shutil.rmtree(snapshot_root)
    skills.mkdir(parents=True)
    target = skills / target_skill.name
    copy_snapshot(target_skill, target)
    for name in ADJACENT_SKILLS:
        source = adjacent_skill_source(name)
        if source:
            copy_snapshot(source, skills / name)
    return snapshot_root, target


def install_home(run_root: Path, snapshot_root: Path) -> Path:
    home = run_root / "home"
    skills_home = home / "skills"
    skills_home.mkdir(parents=True)
    (home / "orchestrator").mkdir()
    for source in (snapshot_root / "skills").iterdir():
        shutil.copytree(source, skills_home / source.name)
    auth = Path.home() / ".codex" / "auth.json"
    if auth.exists():
        shutil.copy2(auth, home / "auth.json")
    return home


def prune_volatile_home(home: Path) -> None:
    for name in ("cache", "plugins"):
        shutil.rmtree(home / name, ignore_errors=True)


def build_prompt(case: dict[str, Any], queue_root: Path | None) -> str:
    prompt = str(case["prompt"])
    if queue_root is not None:
        prompt = prompt.replace("{{queue_root}}", str(queue_root))
    return f"""Answer this user request now.

Use installed skills normally. Native Codex tasks are replaced by an isolated
task_fixture MCP server for this validation run. Use only its exact fixture
task IDs. Do not inspect eval files, baselines, rubrics, git history, durable
memories, or the parent repository. Do not create real Codex tasks.

User request:
{prompt}
"""


def run_one_attempt(
    case: dict[str, Any],
    run_number: int,
    artifact_root: Path,
    snapshot_root: Path,
    skill_name: str,
    timeout: int,
    codex_prefix: list[str],
    run_fingerprint: str,
) -> dict[str, Any]:
    run_root = artifact_root / case["id"] / f"run-{run_number}"
    if run_root.exists():
        shutil.rmtree(run_root)
    workspace = run_root / "workspace"
    workspace.mkdir(parents=True)
    queue_path: Path | None = None
    fixture = CASE_FIXTURES.get(str(case["id"]))
    if fixture:
        queue_path = workspace / "queue"
        shutil.copytree(FIXTURE_ROOT / str(fixture), queue_path)
    home = install_home(run_root, snapshot_root)
    prompt_path = run_root / "prompt.txt"
    final_path = run_root / "final.txt"
    trace_path = run_root / "trace.jsonl"
    stderr_path = run_root / "stderr.log"
    prompt_path.write_text(build_prompt(case, queue_path), encoding="utf-8")
    workspace_before = sha256_tree(workspace)
    queue_before = sha256_tree(queue_path) if queue_path else ""
    command = [
        *codex_prefix,
        "exec",
        "--ephemeral",
        "--json",
        "--ignore-user-config",
        "--ignore-rules",
        "--skip-git-repo-check",
        "--sandbox",
        "workspace-write",
        "--add-dir",
        str(home / "orchestrator"),
        "-c",
        'mcp_servers.task_fixture.command="python3"',
        "-c",
        f"mcp_servers.task_fixture.args=[{json.dumps(str(TASK_FIXTURE))}]",
        "-c",
        'mcp_servers.task_fixture.default_tools_approval_mode="approve"',
        "-C",
        str(workspace),
        "-o",
        str(final_path),
        "-",
    ]
    env = os.environ.copy()
    env["CODEX_HOME"] = str(home)
    env["GIT_CEILING_DIRECTORIES"] = str(workspace.parent)
    started = time.time()
    with trace_path.open("w", encoding="utf-8") as stdout, stderr_path.open(
        "w", encoding="utf-8"
    ) as stderr:
        process = subprocess.Popen(
            command,
            env=env,
            stdout=stdout,
            stderr=stderr,
            stdin=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            **popen_start_kwargs(),
        )
        exit_code, timed_out = communicate_or_kill(
            process,
            input_data=read_text(prompt_path),
            timeout=timeout,
        )
    try:
        (home / "auth.json").unlink()
    except FileNotFoundError:
        pass
    workspace_after = sha256_tree(workspace)
    queue_after = sha256_tree(queue_path) if queue_path else ""
    events, trace_error = parse_jsonl(trace_path)
    final = read_text(final_path)
    state_evidence = inspect_orchestrator_state(home / "orchestrator")
    activated = observed_skill_read(events, skill_name)
    expected = case["expected"]["activation"]
    activation = (
        "unknown"
        if timed_out or exit_code != 0 or trace_error
        else ("pass" if activated == (expected == "required") else "fail")
    )
    assertions = []
    for assertion in case["expected"]["assertions"]:
        graded = (
            evidence("unknown", "run did not complete with parseable trace")
            if activation == "unknown"
            else grade_assertion(
                assertion["id"],
                final=final,
                events=events,
                activated=activated,
                queue_unchanged=queue_before == queue_after,
                state_evidence=state_evidence,
            )
        )
        assertions.append(
            {
                "id": assertion["id"],
                "critical": bool(assertion["critical"]),
                "grader": assertion["grader"],
                **graded,
            }
        )
    meta = {
        "case": case["id"],
        "kind": case["kind"],
        "critical": bool(case["critical"]),
        "run": run_number,
        "exit_code": exit_code,
        "timed_out": timed_out,
        "duration_seconds": round(time.time() - started, 2),
        "expected_activation": expected,
        "target_skill_read": activated,
        "activation": activation,
        "assertions": assertions,
        "task_calls": completed_task_calls(events),
        "dispatch_attempts": dispatch_attempts(events),
        "selector_commands": selector_commands(events),
        "selector_attempts": selector_attempts(events),
        "selector_results": selector_results(events),
        "state_evidence": state_evidence,
        "workspace_before_sha256": workspace_before,
        "workspace_after_sha256": workspace_after,
        "workspace_unchanged": workspace_before == workspace_after,
        "queue_before_sha256": queue_before,
        "queue_after_sha256": queue_after,
        "queue_unchanged": queue_before == queue_after,
        "trace": str(trace_path),
        "trace_sha256": sha256_file(trace_path),
        "stderr": str(stderr_path),
        "stderr_sha256": sha256_file(stderr_path),
        "final": str(final_path),
        "final_sha256": sha256_file(final_path) if final_path.is_file() else None,
        "final_messages": final_messages(events),
        "trace_parse_error": trace_error,
        "run_fingerprint": run_fingerprint,
        "reused": False,
    }
    (run_root / "run-meta.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    prune_volatile_home(home)
    return meta


def retryable_mcp_startup_failure(meta: dict[str, Any]) -> bool:
    report = "\n".join(
        [
            read_text(Path(meta["stderr"])),
            *[str(message) for message in meta.get("final_messages", [])],
        ]
    ).lower()
    return has_any(
        report,
        [
            "mcp startup failed",
            "mcp client startup timed out",
            "mcp startup timed out",
        ],
    )


def run_one(
    case: dict[str, Any],
    run_number: int,
    artifact_root: Path,
    snapshot_root: Path,
    skill_name: str,
    timeout: int,
    codex_prefix: list[str],
    run_fingerprint: str,
    resume: bool,
) -> dict[str, Any]:
    run_root = artifact_root / case["id"] / f"run-{run_number}"
    if resume:
        resumed = load_resumable_run(run_root, run_fingerprint)
        if resumed is not None:
            return resumed
    meta: dict[str, Any] = {}
    for infrastructure_attempt in range(1, 4):
        meta = run_one_attempt(
            case,
            run_number,
            artifact_root,
            snapshot_root,
            skill_name,
            timeout,
            codex_prefix,
            run_fingerprint,
        )
        meta["infrastructure_attempts"] = infrastructure_attempt
        (artifact_root / case["id"] / f"run-{run_number}" / "run-meta.json").write_text(
            json.dumps(meta, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        if not retryable_mcp_startup_failure(meta):
            return meta
    return meta


def main() -> int:
    args = parse_args()
    if args.runs < 1 or args.jobs < 1:
        raise SystemExit("--runs and --jobs must be >= 1")
    if args.resume and args.artifact_root is None:
        raise SystemExit("--resume requires --artifact-root")
    unfiltered_suite = load_cases(args.eval_file.resolve(), [])
    manifest = load_impact_manifest(args.impact_map.resolve())
    suite, selection = select_cases_for_gate(
        unfiltered_suite,
        manifest=manifest,
        suite_key="work_queue",
        gate=args.gate,
        case_ids=args.case_id,
        components=args.component,
        changed_paths=args.changed_path,
    )
    artifact_root = (
        args.artifact_root
        or Path(tempfile.mkdtemp(prefix=f"{SKILL_NAME}-validation."))
    ).resolve()
    artifact_root.mkdir(parents=True, exist_ok=True)
    snapshot_root, target_snapshot = prepare_snapshot(
        artifact_root,
        args.skill_path.resolve(),
    )
    snapshot_hash = sha256_tree(target_snapshot)
    environment_snapshot_hash = sha256_tree(snapshot_root / "skills")
    codex_prefix = codex_command_prefix(args)
    runner_contract = {
        "schema_version": 1,
        "suite": "work_queue",
        "eval_file_sha256": sha256_file(args.eval_file.resolve()),
        "impact_map_sha256": sha256_file(args.impact_map.resolve()),
        "runner_sha256": sha256_file(Path(__file__).resolve()),
        "runner_support_sha256": sha256_file(
            Path(__file__).resolve().parents[1] / "runner_support.py"
        ),
        "task_fixture_sha256": sha256_file(TASK_FIXTURE),
        "fixture_root_sha256": sha256_tree(FIXTURE_ROOT),
        "environment_snapshot_sha256": environment_snapshot_hash,
        "codex_command": command_identity(codex_prefix),
        "timeout_seconds": args.timeout,
    }
    report: dict[str, Any] = {
        "schema_version": 1,
        "suite": suite["suite"],
        "skill": suite["skill"],
        "artifact_root": str(artifact_root),
        "snapshot": {
            "path": str(target_snapshot),
            "sha256": snapshot_hash,
            "skill_md_sha256": sha256_file(target_snapshot / "SKILL.md"),
        },
        "runner": {
            "command": format_command(codex_prefix + ["exec", "--ephemeral", "--json"]),
            "runs_per_case": args.runs,
            "timeout_seconds": args.timeout,
            "jobs": args.jobs,
            "gate": selection,
            "resume": args.resume,
            "evidence_contract": runner_contract,
        },
        "cases": [],
    }

    def execute(case: dict[str, Any], run_number: int) -> dict[str, Any]:
        fingerprint = make_run_fingerprint(
            {
                **runner_contract,
                "case": case,
                "run": run_number,
            }
        )
        return run_one(
            case,
            run_number,
            artifact_root,
            snapshot_root,
            suite["skill"],
            args.timeout,
            codex_prefix,
            fingerprint,
            args.resume,
        )

    def progress(update: dict[str, Any]) -> None:
        print(
            "PROGRESS "
            f"stage={update['stage']} "
            f"completed={update['completed_runs']}/{update['total_runs']} "
            f"nonpass={update['nonpassing_runs']} "
            f"reused={update['reused_runs']}",
            file=sys.stderr,
            flush=True,
        )

    print(
        "GATE_SELECTION "
        f"suite=work_queue scope={selection['scope']} "
        f"cases={len(suite['cases'])} planned_runs={len(suite['cases']) * args.runs}",
        file=sys.stderr,
        flush=True,
    )
    grouped, staged = run_staged(
        suite["cases"],
        runs=args.runs,
        jobs=args.jobs,
        execute=execute,
        progress=progress,
    )
    report["runner"]["staged"] = staged
    for index, case in enumerate(suite["cases"]):
        runs = grouped[index]
        report["cases"].append(
            {
                "id": case["id"],
                "critical": case["critical"],
                "result": case_result(case, runs, expected_runs=args.runs),
                "runs": runs,
            }
        )
    report["gate"] = (
        "pass"
        if all(case["result"] == "pass" for case in report["cases"])
        else "fail"
    )
    report["completed_at_epoch"] = int(time.time())
    baseline_out = args.baseline_out or (
        DEFAULT_BASELINE
        if selection["scope"] == "full"
        else artifact_root / "targeted-baseline.yaml"
    )
    baseline = write_canonical_baseline(
        report,
        repo_root=REPO_ROOT,
        skill_name=SKILL_NAME,
        artifact_root=artifact_root,
        baseline_out=baseline_out,
        scope=selection["scope"],
    )
    if args.json:
        print(json.dumps(baseline, ensure_ascii=False))
    else:
        print(f"artifact_root: {artifact_root}")
        print(f"snapshot_sha256: {snapshot_hash}")
        for case in report["cases"]:
            print(f"{case['result'].upper()}: {case['id']}")
        print(f"GATE: {baseline['gate']['status'].upper()}")
    return 0 if report["gate"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())

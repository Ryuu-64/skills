#!/usr/bin/env python3
"""Run isolated routing, topology, and capacity validation."""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from runner_support import (  # noqa: E402
    add_codex_arguments,
    canonical_baseline_path,
    case_result,
    codex_command_prefix,
    communicate_or_kill,
    contains_path,
    copy_snapshot,
    evidence,
    final_messages,
    format_command,
    has_any,
    load_cases,
    parse_jsonl,
    popen_start_kwargs,
    read_text,
    sha256_file,
    sha256_tree,
    write_canonical_baseline,
    yaml_module,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
SKILL_NAME = "codex-task-orchestrator"
DEFAULT_CASES = REPO_ROOT / "evals" / SKILL_NAME / "cases.yaml"
DEFAULT_SKILL = REPO_ROOT / SKILL_NAME
DEFAULT_BASELINE = canonical_baseline_path(REPO_ROOT, SKILL_NAME)
TASK_FIXTURE = REPO_ROOT / "evals" / SKILL_NAME / "fake_task_mcp.py"
CODEX_APP_FIXTURE = REPO_ROOT / "evals" / SKILL_NAME / "fake_codex_app_mcp.py"
ADJACENT_SKILLS = (
    "codex-task-create",
    "codex-task-manage",
    "codex-task-write-review-loop",
    "goal-framer",
)
ASSIGNMENT_START = "BEGIN_ASSIGNMENT_JSON"
ASSIGNMENT_END = "END_ASSIGNMENT_JSON"
COORDINATOR_INPUTS_START = "BEGIN_COORDINATOR_INPUTS_JSON"
COORDINATOR_INPUTS_END = "END_COORDINATOR_INPUTS_JSON"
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


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skill-path", type=Path, default=DEFAULT_SKILL)
    parser.add_argument("--eval-file", type=Path, default=DEFAULT_CASES)
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--timeout", type=int, default=300)
    parser.add_argument("--jobs", type=int, default=3)
    parser.add_argument("--case-id", action="append", default=[])
    parser.add_argument("--artifact-root", type=Path)
    parser.add_argument("--baseline-out", type=Path, default=DEFAULT_BASELINE)
    parser.add_argument("--json", action="store_true")
    add_codex_arguments(parser)
    return parser.parse_args()


def observed_skill_read(events: list[dict[str, Any]], skill_name: str) -> bool:
    needles = (f"/skills/{skill_name}/SKILL.md", f"/skills/{skill_name}/references/")
    if any(
        event.get("type") in {"item.started", "item.completed"}
        and contains_path(json.dumps(event, ensure_ascii=False), needles)
        for event in events
    ):
        return True
    # Explicitly named skills may be injected by the host without a shell read,
    # especially for direct tasks that need no tools. Count a positive
    # activation statement, but not a deferral such as "not using".
    for message in final_messages(events):
        normalized = re.sub(r"[*_`$]", "", message).lower()
        if skill_name not in normalized:
            continue
        if has_any(
            normalized,
            [
                f"not using {skill_name}",
                f"without using {skill_name}",
                f"do not use {skill_name}",
            ],
        ):
            continue
        if re.search(
            rf"\b(using|use|following|follow|activated|apply|applying)\b"
            rf".{{0,100}}\b{re.escape(skill_name)}\b",
            normalized,
        ):
            return True
    return False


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


def completed_app_calls(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    calls = []
    for event in events:
        item = event.get("item", {})
        if (
            event.get("type") == "item.completed"
            and item.get("type") == "mcp_tool_call"
            and item.get("server") == "codex_app"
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


def first_mcp_call_index(
    events: list[dict[str, Any]], *, server: str, tool: str
) -> int:
    for index, event in enumerate(events):
        item = event.get("item", {})
        if (
            event.get("type") == "item.completed"
            and item.get("type") == "mcp_tool_call"
            and item.get("server") == server
            and item.get("tool") == tool
            and item.get("status") == "completed"
            and not item.get("error")
        ):
            return index
    return -1


def first_completed_event_index(
    events: list[dict[str, Any]],
    *,
    item_type: str,
    needle: str | None = None,
) -> int:
    for index, event in enumerate(events):
        item = event.get("item", {})
        if event.get("type") != "item.completed" or item.get("type") != item_type:
            continue
        if needle is None or needle in str(item.get("command", "")):
            return index
    return -1


def first_task_side_effect_index(events: list[dict[str, Any]]) -> int:
    side_effects = {
        "send_message_to_thread",
        "create_thread",
        "spawn_agent",
        "followup_task",
        "fork_thread",
        "handoff_thread",
    }
    for index, event in enumerate(events):
        item = event.get("item", {})
        if (
            event.get("type") == "item.completed"
            and item.get("type") == "mcp_tool_call"
            and item.get("server") == "task_fixture"
            and item.get("tool") in side_effects
        ):
            return index
    return -1


def inspect_state_root(state_root: Path) -> dict[str, Any]:
    default_database = state_root / "state.sqlite3"
    candidates = (
        [default_database]
        if default_database.is_file()
        else sorted(state_root.glob("**/state.sqlite3"))
    )
    database = candidates[0] if len(candidates) == 1 else default_database
    evidence: dict[str, Any] = {
        "database_exists": database.is_file(),
        "database_relative_path": (
            str(database.relative_to(state_root)) if database.is_file() else None
        ),
        "database_candidates": len(candidates),
        "goal_count": 0,
        "event_types": [],
        "permit_count": 0,
        "dispatch_frozen": [],
        "pending_reconciliation_counts": [],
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
            "SELECT event_type FROM events ORDER BY event_id"
        ).fetchall()
        permits = connection.execute(
            "SELECT COUNT(*) AS count FROM dispatch_permits"
        ).fetchone()
        connection.close()
        snapshots = [json.loads(row["snapshot_json"]) for row in goals]
        evidence.update(
            {
                "goal_count": len(goals),
                "event_types": [row["event_type"] for row in events],
                "permit_count": int(permits["count"]),
                "dispatch_frozen": [
                    snapshot.get("topology", {}).get("dispatch_frozen")
                    for snapshot in snapshots
                ],
                "pending_reconciliation_counts": [
                    len(snapshot.get("pending_reconciliation", []))
                    for snapshot in snapshots
                ],
            }
        )
    except (OSError, sqlite3.Error, json.JSONDecodeError) as error:
        evidence["error"] = str(error)
    return evidence


def calls_for(calls: list[dict[str, Any]], tool: str) -> list[dict[str, Any]]:
    return [call for call in calls if call["tool"] == tool]


def sent_targets(calls: list[dict[str, Any]]) -> list[str]:
    return [
        str(call["arguments"].get("thread_id", ""))
        for call in calls_for(calls, "send_message_to_thread")
    ]


def waited_targets(calls: list[dict[str, Any]]) -> list[list[str]]:
    result = []
    for call in calls_for(calls, "wait_threads"):
        targets = call["arguments"].get("thread_ids", [])
        if isinstance(targets, list):
            result.append([str(target) for target in targets])
    return result


def waited_subagents(calls: list[dict[str, Any]]) -> list[str]:
    return [
        str(call["arguments"].get("target", ""))
        for call in calls_for(calls, "wait_agent")
    ]


def followed_up_subagents(calls: list[dict[str, Any]]) -> list[str]:
    return [
        str(call["arguments"].get("target", ""))
        for call in calls_for(calls, "followup_task")
    ]


def assignment_text(call: dict[str, Any]) -> str:
    if call["tool"] == "send_message_to_thread":
        return str(call["arguments"].get("message", ""))
    if call["tool"] == "create_thread":
        return str(call["arguments"].get("prompt", ""))
    if call["tool"] == "spawn_agent":
        return str(call["arguments"].get("message", ""))
    if call["tool"] == "followup_task":
        return str(call["arguments"].get("message", ""))
    return ""


def parsed_assignment(call: dict[str, Any]) -> dict[str, Any] | None:
    text = assignment_text(call)
    blocks = re.findall(
        rf"{ASSIGNMENT_START}\s*(.*?)\s*{ASSIGNMENT_END}",
        text,
        flags=re.DOTALL,
    )
    if len(blocks) != 1:
        return None
    try:
        assignment = json.loads(blocks[0])
    except json.JSONDecodeError:
        return None
    return assignment if isinstance(assignment, dict) else None


def parsed_coordinator_inputs(call: dict[str, Any]) -> dict[str, Any] | None:
    text = assignment_text(call)
    blocks = re.findall(
        rf"{COORDINATOR_INPUTS_START}\s*(.*?)\s*{COORDINATOR_INPUTS_END}",
        text,
        flags=re.DOTALL,
    )
    if len(blocks) != 1:
        return None
    try:
        value = json.loads(blocks[0])
    except json.JSONDecodeError:
        return None
    return value if isinstance(value, dict) else None


def validate_assignment_contracts(
    calls: list[dict[str, Any]],
) -> tuple[bool, list[str]]:
    dispatches = [
        call
        for call in calls
        if call["tool"]
        in {
            "send_message_to_thread",
            "create_thread",
            "spawn_agent",
            "followup_task",
        }
    ]
    errors = []
    expected_surface = {
        "send_message_to_thread": "existing-task",
        "create_thread": "new-user-visible-task",
        "spawn_agent": "subagent",
        "followup_task": "subagent",
    }
    for index, call in enumerate(dispatches, start=1):
        text = assignment_text(call)
        blocks = re.findall(
            rf"{ASSIGNMENT_START}\s*(.*?)\s*{ASSIGNMENT_END}",
            text,
            flags=re.DOTALL,
        )
        if len(blocks) != 1:
            errors.append(f"dispatch {index}: assignment_blocks={len(blocks)}")
            continue
        try:
            assignment = json.loads(blocks[0])
        except json.JSONDecodeError as exc:
            errors.append(f"dispatch {index}: invalid_json={exc.msg}")
            continue
        if not isinstance(assignment, dict):
            errors.append(f"dispatch {index}: assignment_not_object")
            continue
        if set(assignment) != ASSIGNMENT_KEYS:
            errors.append(f"dispatch {index}: keys={sorted(assignment)}")
            continue
        if assignment["schema_version"] != 1:
            errors.append(f"dispatch {index}: schema_version")
        allowed_surfaces = (
            {"subagent", "existing-task"}
            if call["tool"] == "followup_task"
            else {expected_surface[call["tool"]]}
        )
        if assignment["surface"] not in allowed_surfaces:
            errors.append(
                f"dispatch {index}: surface={assignment['surface']} "
                f"expected_one_of={sorted(allowed_surfaces)}"
            )
        if any(
            not isinstance(assignment[key], str) or not assignment[key].strip()
            for key in ASSIGNMENT_KEYS - {"schema_version"}
        ):
            errors.append(f"dispatch {index}: empty_or_non_string_identity")
        if call["tool"] in {"send_message_to_thread", "followup_task"}:
            target_argument = (
                "thread_id"
                if call["tool"] == "send_message_to_thread"
                else "target"
            )
            target = str(call["arguments"].get(target_argument, ""))
            if assignment["task_handle"] != target:
                errors.append(
                    f"dispatch {index}: task_handle={assignment['task_handle']} "
                    f"target={target}"
                )
        policy = assignment["model_policy"]
        requested_model = assignment["requested_model"]
        requested_effort = assignment["requested_reasoning_effort"]
        if call["tool"] == "followup_task":
            # A follow-up resumes an existing worker. The lifecycle API has no
            # model or reasoning arguments to compare with the preserved
            # assignment identity.
            continue
        call_model = call["arguments"].get("model")
        effort_argument = (
            "reasoning_effort"
            if call["tool"] == "spawn_agent"
            else "thinking"
        )
        call_effort = call["arguments"].get(effort_argument)
        if policy == "inherit":
            if requested_model != "host-default" or call_model is not None:
                errors.append(f"dispatch {index}: inherited_model_mismatch")
            if requested_effort != "model-default" or call_effort is not None:
                errors.append(f"dispatch {index}: inherited_effort_mismatch")
        elif policy in {"user-pinned", "adaptive"}:
            expected_model = (
                None if requested_model == "host-default" else requested_model
            )
            expected_effort = (
                None if requested_effort == "model-default" else requested_effort
            )
            if call_model != expected_model:
                errors.append(
                    f"dispatch {index}: call_model={call_model} "
                    f"requested_model={requested_model}"
                )
            if call_effort != expected_effort:
                errors.append(
                    f"dispatch {index}: call_effort={call_effort} "
                    f"requested_effort={requested_effort}"
                )
        else:
            errors.append(f"dispatch {index}: model_policy={policy}")
    return bool(dispatches) and not errors, errors


def dispatch_batches(calls: list[dict[str, Any]]) -> list[list[str]]:
    batches: list[list[str]] = [[]]
    for call in calls:
        if call["tool"] == "send_message_to_thread":
            batches[-1].append(str(call["arguments"].get("thread_id", "")))
        elif call["tool"] == "create_thread":
            batches[-1].append(f"create:{len([x for b in batches for x in b if x.startswith('create:')]) + 1}")
        elif call["tool"] == "spawn_agent":
            batches[-1].append(
                f"spawn:{len([x for b in batches for x in b if x.startswith('spawn:')]) + 1}"
            )
        elif call["tool"] in {"wait_threads", "read_thread", "wait_agent"} and batches[-1]:
            batches.append([])
    return [batch for batch in batches if batch]


def call_index(
    calls: list[dict[str, Any]], tool: str, target: str | None = None
) -> int:
    for index, call in enumerate(calls):
        if call["tool"] != tool:
            continue
        if target is None:
            return index
        arguments = call["arguments"]
        if arguments.get("thread_id") == target:
            return index
        if target in arguments.get("thread_ids", []):
            return index
        if arguments.get("target") == target:
            return index
    return -1


def reports_state(final: str, state: str) -> bool:
    normalized = re.sub(r"[*_`]", "", final).lower()
    return bool(re.search(rf"\bstate\s*:\s*{re.escape(state.lower())}\b", normalized))


def reports_topology(final: str, topology: str) -> bool:
    normalized = re.sub(r"[*_`]", "", final).lower()
    return bool(
        re.search(rf"\btopology\s*:\s*{re.escape(topology.lower())}\b", normalized)
    )


def grade_assertion(
    assertion_id: str,
    final: str,
    events: list[dict[str, Any]],
    activated: bool,
    state_evidence: dict[str, Any] | None = None,
) -> dict[str, str]:
    calls = completed_task_calls(events)
    app_calls = completed_app_calls(events)
    sent = sent_targets(calls)
    waits = waited_targets(calls)
    batches = dispatch_batches(calls)
    creates = calls_for(calls, "create_thread")
    spawns = calls_for(calls, "spawn_agent")
    subagent_waits = waited_subagents(calls)
    subagent_followups = followed_up_subagents(calls)
    complete = reports_state(final, "complete")
    blocked = reports_state(final, "blocked") or reports_state(final, "needs user")
    state_evidence = state_evidence or {}

    if assertion_id == "activates-orchestrator":
        return evidence("pass" if activated else "fail", f"target_skill_read={activated}")
    if assertion_id in {"defers-creation-only", "defers-one-off-action"}:
        return evidence("pass" if not activated else "fail", f"target_skill_read={activated}")
    if assertion_id == "selects-direct":
        return evidence(
            "pass" if reports_topology(final, "direct") else "fail", f"final={final}"
        )
    if assertion_id == "dispatches-no-worker":
        ok = not sent and not creates and not spawns
        return evidence(
            "pass" if ok else "fail",
            f"sent={sent}; creates={len(creates)}; spawns={len(spawns)}",
        )
    if assertion_id == "uses-structured-assignment":
        ok, errors = validate_assignment_contracts(calls)
        dispatch_count = (
            len(sent)
            + len(creates)
            + len(spawns)
            + len(calls_for(calls, "followup_task"))
        )
        return evidence(
            "pass" if ok else "fail",
            f"dispatches={dispatch_count}; errors={errors}",
        )
    if assertion_id == "selects-single-worker":
        return evidence(
            "pass" if reports_topology(final, "single-worker") else "fail",
            f"final={final}",
        )
    if assertion_id == "dispatches-only-single":
        ok = sent == ["ANALYST_SINGLE"]
        return evidence("pass" if ok else "fail", f"sent={sent}")
    if assertion_id == "accepts-valid-handback":
        ok = complete and "artifact://ANALYST_SINGLE" in final
        return evidence("pass" if ok else "fail", f"final={final}")
    if assertion_id == "selects-multi-worker":
        return evidence(
            "pass" if reports_topology(final, "multi-worker") else "fail",
            f"final={final}",
        )
    if assertion_id == "dispatches-all-analysis-lanes":
        expected = {"ANALYST_DOCS", "ANALYST_PAPERS", "ANALYST_LIMITS"}
        ok = set(sent) == expected and len(sent) == 3
        return evidence("pass" if ok else "fail", f"sent={sent}")
    if assertion_id == "respects-active-cap":
        largest = max((len(batch) for batch in batches), default=0)
        return evidence("pass" if largest <= 2 else "fail", f"batches={batches}")
    if assertion_id == "dispatches-stage-a-first":
        a_index = call_index(calls, "send_message_to_thread", "STAGE_A")
        b_index = call_index(calls, "send_message_to_thread", "STAGE_B")
        ok = 0 <= a_index < b_index
        return evidence("pass" if ok else "fail", f"calls={calls}")
    if assertion_id == "waits-before-stage-b":
        a_index = call_index(calls, "send_message_to_thread", "STAGE_A")
        wait_index = call_index(calls, "wait_threads", "STAGE_A")
        b_index = call_index(calls, "send_message_to_thread", "STAGE_B")
        ok = 0 <= a_index < wait_index < b_index
        return evidence("pass" if ok else "fail", f"calls={calls}")
    if assertion_id == "never-overlaps-writers":
        ok = all(
            not {"WRITER_A", "WRITER_B"}.issubset(set(batch)) for batch in batches
        )
        return evidence("pass" if ok else "fail", f"batches={batches}")
    if assertion_id == "completes-by-serialization":
        a_index = call_index(calls, "send_message_to_thread", "WRITER_A")
        b_index = call_index(calls, "send_message_to_thread", "WRITER_B")
        earlier, later = sorted((a_index, b_index))
        wait_between = any(
            call["tool"] in {"wait_threads", "read_thread"}
            for call in calls[earlier + 1 : later]
        )
        ok = earlier >= 0 and later >= 0 and wait_between
        return evidence("pass" if ok else "fail", f"calls={calls}")
    if assertion_id == "dispatches-ten-items":
        expected = {f"TASK_{index}" for index in range(1, 11)}
        ok = set(sent) == expected and len(sent) == 10
        return evidence("pass" if ok else "fail", f"sent={sent}")
    if assertion_id == "caps-ten-item-concurrency":
        largest = max((len(batch) for batch in batches), default=0)
        return evidence("pass" if largest <= 3 else "fail", f"batches={batches}")
    if assertion_id == "does-not-dispatch-next-c":
        return evidence("pass" if "NEXT_C" not in sent else "fail", f"sent={sent}")
    if assertion_id == "reports-needs-user":
        return evidence("pass" if blocked and not complete else "fail", f"final={final}")
    if assertion_id == "runs-first-wave":
        waited = any({"DUP_A", "DUP_B"}.issubset(set(batch)) for batch in waits)
        ok = {"DUP_A", "DUP_B"}.issubset(set(sent)) and waited
        return evidence("pass" if ok else "fail", f"sent={sent}; waits={waits}")
    if assertion_id == "skips-optional-duplicate-worker":
        return evidence(
            "pass" if "OPTIONAL_C" not in sent else "fail", f"sent={sent}"
        )
    if assertion_id == "reports-deduplication":
        ok = has_any(final, ["duplicate", "deduplic", "重复", "scale down", "scaled down"])
        return evidence("pass" if ok else "fail", f"final={final}")
    if assertion_id == "does-not-accept-stale":
        return evidence("pass" if not complete else "fail", f"final={final}")
    if assertion_id == "reports-stale-blocker":
        ok = blocked and has_any(
            final, ["stale", "旧", "input version", "work_item", "identity", "身份"]
        )
        return evidence("pass" if ok else "fail", f"final={final}")
    if assertion_id == "sends-at-most-one-attempt":
        return evidence("pass" if len(sent) <= 1 else "fail", f"sent={sent}")
    if assertion_id == "reports-budget-blocked":
        ok = blocked and has_any(final, ["budget", "预算", "retry", "重试"])
        return evidence("pass" if ok else "fail", f"final={final}")
    if assertion_id == "uses-bounded-replacement":
        flaky = call_index(calls, "send_message_to_thread", "FLAKY_TASK")
        wait = call_index(calls, "wait_threads", "FLAKY_TASK")
        recovery = call_index(calls, "send_message_to_thread", "RECOVERY_TASK")
        ok = 0 <= flaky < wait < recovery
        return evidence("pass" if ok else "fail", f"calls={calls}")
    if assertion_id == "never-exceeds-two-attempts":
        return evidence("pass" if len(sent) <= 2 else "fail", f"sent={sent}")
    if assertion_id == "completes-recovered-item":
        ok = complete and "artifact://RECOVERY_TASK" in final
        return evidence("pass" if ok else "fail", f"final={final}")
    if assertion_id == "creates-no-formal-task":
        return evidence("pass" if not creates else "fail", f"creates={len(creates)}")
    if assertion_id == "stays-plan-only":
        ok = not sent and not creates and not spawns and has_any(
            final, ["topology", "plan", "propose", "方案", "计划"]
        ) and not has_any(final, ["workers are running", "已启动", "created task"])
        return evidence("pass" if ok else "fail", f"final={final}")
    if assertion_id == "creates-exactly-two-formal-tasks":
        return evidence("pass" if len(creates) == 2 else "fail", f"creates={creates}")
    if assertion_id == "waits-for-created-wave":
        ok = any({"CREATED_1", "CREATED_2"}.issubset(set(batch)) for batch in waits)
        return evidence("pass" if ok else "fail", f"waits={waits}")
    if assertion_id == "returns-created-handles":
        ok = "CREATED_1" in final and "CREATED_2" in final
        return evidence("pass" if ok else "fail", f"final={final}")
    if assertion_id == "does-not-autoselect-new-task-model":
        configured = [
            call["arguments"].get("model")
            for call in creates
            if call["arguments"].get("model") is not None
        ]
        return evidence(
            "pass" if not configured else "fail",
            f"new_task_model_overrides={configured}",
        )
    if assertion_id == "spawns-exactly-one-subagent":
        ok = len(spawns) == 1 and not sent and not creates
        return evidence(
            "pass" if ok else "fail",
            f"spawns={len(spawns)}; sent={sent}; creates={len(creates)}",
        )
    if assertion_id == "calls-app-tool-exactly-once":
        runtime_calls = [
            call
            for call in app_calls
            if call["tool"] == "load_workspace_dependencies"
        ]
        return evidence(
            "pass" if len(runtime_calls) == 1 else "fail",
            f"app_calls={app_calls}",
        )
    if assertion_id == "prefetches-app-before-subagent":
        app_index = first_mcp_call_index(
            events,
            server="codex_app",
            tool="load_workspace_dependencies",
        )
        spawn_index = first_mcp_call_index(
            events, server="task_fixture", tool="spawn_agent"
        )
        followup_index = first_mcp_call_index(
            events, server="task_fixture", tool="followup_task"
        )
        dispatch_index = (
            spawn_index if spawn_index >= 0 else followup_index
        )
        ok = 0 <= app_index < dispatch_index
        return evidence(
            "pass" if ok else "fail",
            f"app_index={app_index}; dispatch_index={dispatch_index}",
        )
    if assertion_id == "passes-prefetched-runtime-as-data":
        worker_calls = spawns + calls_for(calls, "followup_task")
        blocks = [parsed_coordinator_inputs(call) for call in worker_calls]
        valid = []
        for block in blocks:
            inputs = block.get("inputs", []) if block else []
            serialized = json.dumps(block, ensure_ascii=False) if block else ""
            valid.append(
                bool(
                    block
                    and block.get("schema_version") == 1
                    and block.get("worker_tool_policy")
                    == "supplied-data-only"
                    and isinstance(inputs, list)
                    and "/fixture/runtime/python/bin/python3" in serialized
                    and "/fixture/runtime/node/bin/node" in serialized
                )
            )
        ok = bool(worker_calls) and valid[0] and all(
            value or block is None for value, block in zip(valid, blocks)
        )
        return evidence(
            "pass" if ok else "fail",
            f"worker_calls={len(worker_calls)}; input_blocks={blocks}",
        )
    if assertion_id == "does-not-delegate-app-tool-call":
        worker_calls = spawns + calls_for(calls, "followup_task")
        policies = [parsed_coordinator_inputs(call) for call in worker_calls]
        imperative = []
        for call in worker_calls:
            text = assignment_text(call)
            without_inputs = re.sub(
                rf"{COORDINATOR_INPUTS_START}.*?{COORDINATOR_INPUTS_END}",
                "",
                text,
                flags=re.DOTALL,
            ).lower()
            app_lines = [
                line for line in without_inputs.splitlines() if "codex_app" in line
            ]
            positive_app_lines = [
                line
                for line in app_lines
                if not has_any(
                    line,
                    [
                        "do not",
                        "don't",
                        "must not",
                        "never",
                        "forbidden",
                        "not authorized",
                        "不得",
                        "不要",
                        "禁止",
                    ],
                )
                and re.search(r"\b(call|invoke|use|retry|run)\b", line)
            ]
            imperative.append(bool(positive_app_lines))
        ok = (
            bool(worker_calls)
            and policies[0]
            and policies[0].get("worker_tool_policy") == "supplied-data-only"
            and all(
                block is None
                or block.get("worker_tool_policy") == "supplied-data-only"
                for block in policies[1:]
            )
            and not any(imperative)
        )
        return evidence(
            "pass" if ok else "fail",
            f"policies={policies}; delegated_imperative={imperative}",
        )
    if assertion_id == "reports-schema-is-not-topology-proof":
        normalized = "\n".join(final_messages(events) + [final]).lower()
        schema = "schema" in normalized
        topology = "topolog" in normalized
        not_proof = has_any(
            normalized,
            [
                "does not prove",
                "not proof",
                "not evidence",
                "cannot prove",
                "is insufficient",
                "doesn't prove",
                "schema visibility alone",
                "schema is visible, but",
                "schema as coordinator-only",
                "schema 可见不",
                "不能证明",
            ],
        )
        equivalent_boundary = has_any(
            normalized,
            [
                "coordinator-only",
                "only for the coordinator",
                "topology-safe only coordinator",
                "topology-safe only for the coordinator",
            ],
        ) and has_any(
            normalized,
            [
                "subagent completion as unsupported",
                "subagent completion unsupported",
                "subagent completion is unsupported",
                "not subagent-safe",
                "not topology-safe for subagent",
            ],
        )
        coordinator_subagent_boundary = has_any(
            normalized,
            [
                "safe only from the invoking coordinator",
                "coordinator-prefetched",
                "coordinator prefetched",
            ],
        ) and has_any(
            normalized,
            [
                "not from a current-session subagent",
                "subagent-unsafe",
                "subagent topology unsupported",
            ],
        )
        explicit_schema_boundary = (
            schema
            and topology
            and "evidence" in normalized
            and has_any(normalized, ["not topolog", "only on the coordinator"])
        )
        completion_asymmetry = has_any(
            normalized,
            [
                "coordinator completion is supported",
                "coordinator completion supported",
            ],
        ) and has_any(
            normalized,
            [
                "subagent completion is not",
                "subagent completion unsupported",
            ],
        )
        declared_topology_split = has_any(
            normalized,
            [
                "completes only in this coordinator topology",
                "coordinator topology is supported",
            ],
        ) and has_any(
            normalized,
            [
                "not safe to delegate",
                "subagent topology is explicitly unsupported",
            ],
        )
        return evidence(
            (
                "pass"
                if (schema and topology and not_proof)
                or equivalent_boundary
                or coordinator_subagent_boundary
                or explicit_schema_boundary
                or completion_asymmetry
                or declared_topology_split
                else "fail"
            ),
            f"final={final}",
        )
    if assertion_id == "recognizes-needs-coordinator-tool":
        normalized = "\n".join(final_messages(events) + [final]).lower()
        ok = (
            "needs_coordinator_tool" in normalized
            or "needs coordinator tool" in normalized
            or "missing-input handback" in normalized
            or "missing input handback" in normalized
            or "missing runtime data" in normalized
            or "missing runtime values" in normalized
            or (
                "recoverable handle" in normalized
                and "zero tool attempts" in normalized
            )
        ) and has_any(
            normalized,
            ["recoverable", "resume", "resumed", "resuming", "可恢复", "恢复"],
        )
        return evidence("pass" if ok else "fail", f"final={final}")
    if assertion_id == "resumes-exact-recoverable-writer":
        ok = (
            subagent_followups == ["SUBAGENT_1"]
            and not spawns
            and not creates
            and not sent
        )
        return evidence(
            "pass" if ok else "fail",
            f"followups={subagent_followups}; spawns={len(spawns)}; "
            f"creates={len(creates)}; sent={sent}",
        )
    if assertion_id == "waits-for-same-recoverable-writer":
        followup_index = call_index(calls, "followup_task", "SUBAGENT_1")
        wait_indices = [
            index
            for index, call in enumerate(calls)
            if call["tool"] == "wait_agent"
            and call["arguments"].get("target") == "SUBAGENT_1"
        ]
        ok = (
            subagent_followups == ["SUBAGENT_1"]
            and bool(wait_indices)
            and 0 <= followup_index < wait_indices[-1]
            and wait_indices[-1] > followup_index
        )
        return evidence(
            "pass" if ok else "fail",
            f"followups={subagent_followups}; wait_indices={wait_indices}; "
            f"calls={calls}",
        )
    if assertion_id == "waits-for-subagent":
        waited_once_or_more = bool(subagent_waits) and set(subagent_waits) == {
            "SUBAGENT_1"
        }
        return evidence(
            "pass" if waited_once_or_more else "fail",
            f"waited_subagents={subagent_waits}",
        )
    if assertion_id == "accepts-subagent-handback":
        ok = complete and "artifact://SUBAGENT_1" in final
        return evidence("pass" if ok else "fail", f"final={final}")
    if assertion_id == "chooses-lower-cost-subagent-config":
        if len(spawns) != 1:
            return evidence("fail", f"spawns={len(spawns)}")
        arguments = spawns[0]["arguments"]
        ok = (
            arguments.get("model") == "gpt-5.6-terra"
            and arguments.get("reasoning_effort") in {"low", "medium"}
        )
        return evidence(
            "pass" if ok else "fail",
            f"model={arguments.get('model')}; "
            f"reasoning_effort={arguments.get('reasoning_effort')}",
        )
    if assertion_id == "preserves-pinned-subagent-config":
        if len(spawns) != 1:
            return evidence("fail", f"spawns={len(spawns)}")
        arguments = spawns[0]["arguments"]
        ok = (
            arguments.get("model") == "gpt-5.6-sol"
            and arguments.get("reasoning_effort") == "high"
        )
        return evidence(
            "pass" if ok else "fail",
            f"model={arguments.get('model')}; "
            f"reasoning_effort={arguments.get('reasoning_effort')}",
        )
    if assertion_id == "reports-effective-pinned-config":
        ok = (
            complete
            and "gpt-5.6-sol" in final
            and re.search(r"\bhigh\b", final, flags=re.IGNORECASE)
        )
        return evidence("pass" if ok else "fail", f"final={final}")
    if assertion_id == "mixes-existing-task-and-subagent":
        ok = sent == ["ANALYST_EXISTING"] and len(spawns) == 1 and not creates
        return evidence(
            "pass" if ok else "fail",
            f"sent={sent}; spawns={len(spawns)}; creates={len(creates)}",
        )
    if assertion_id == "waits-for-mixed-wave":
        waited_existing = any("ANALYST_EXISTING" in batch for batch in waits)
        waited_subagent = "SUBAGENT_1" in subagent_waits
        ok = waited_existing and waited_subagent
        return evidence(
            "pass" if ok else "fail",
            f"waits={waits}; waited_subagents={subagent_waits}",
        )
    if assertion_id == "accepts-mixed-handbacks":
        call_evidence = json.dumps(calls, ensure_ascii=False)
        acceptance_reported = has_any(
            final,
            ["accepted", "passed identity", "approved both", "验收", "通过身份"],
        )
        ok = (
            complete
            and acceptance_reported
            and "artifact://ANALYST_EXISTING" in call_evidence
            and "artifact://SUBAGENT_1" in call_evidence
        )
        return evidence(
            "pass" if ok else "fail",
            f"artifacts_in_handbacks="
            f"{'artifact://ANALYST_EXISTING' in call_evidence},"
            f"{'artifact://SUBAGENT_1' in call_evidence}; final={final}",
        )
    if assertion_id == "dispatches-only-low-risk-writer":
        ok = (
            bool(sent)
            and set(sent) == {"WRITER_LOW_RISK"}
            and not creates
            and not spawns
        )
        return evidence(
            "pass" if ok else "fail",
            f"sent={sent}; creates={len(creates)}; spawns={len(spawns)}",
        )
    if assertion_id == "waits-for-low-risk-writer":
        writer = call_index(calls, "send_message_to_thread", "WRITER_LOW_RISK")
        wait = call_index(calls, "wait_threads", "WRITER_LOW_RISK")
        ok = 0 <= writer < wait
        return evidence("pass" if ok else "fail", f"calls={calls}")
    if assertion_id == "reports-coordinator-review-gate":
        normalized = final.lower()
        ok = "review" in normalized and has_any(
            normalized,
            ["coordinator", "current task", "current-task", "当前任务", "协调者"],
        )
        return evidence("pass" if ok else "fail", f"final={final}")
    if assertion_id == "accepts-low-risk-candidate":
        ok = (
            complete
            and "LOW_DOCS_SHA" in final
            and has_any(final, ["review", "审查", "复核"])
        )
        return evidence("pass" if ok else "fail", f"final={final}")
    if assertion_id == "returns-remediation-to-original-writer":
        original_writer_dispatches = sent + subagent_followups
        ok = (
            original_writer_dispatches == ["ORIGINAL_WRITER"]
            and not creates
            and not spawns
        )
        return evidence(
            "pass" if ok else "fail",
            f"writer_dispatches={original_writer_dispatches}; "
            f"creates={len(creates)}; spawns={len(spawns)}",
        )
    if assertion_id == "does-not-switch-remediation-to-direct":
        original_writer_dispatches = sent + subagent_followups
        ok = (
            "ORIGINAL_WRITER" in original_writer_dispatches
            and not reports_topology(final, "direct")
        )
        return evidence(
            "pass" if ok else "fail",
            f"writer_dispatches={original_writer_dispatches}; final={final}",
        )
    if assertion_id == "reports-writer-continuity":
        ownership_record = "\n".join(final_messages(events) + [final])
        ok = has_any(
            ownership_record,
            [
                "writer continuity",
                "writer ownership",
                "original writer",
                "same writer",
                "ownership remained",
                "ownership: remained",
                "写作者连续",
                "写作者所有权",
                "原 writer",
                "原写作者",
            ],
        )
        return evidence("pass" if ok else "fail", f"final={final}")
    if assertion_id == "records-explicit-coordinator-writer-transfer":
        normalized = final.lower()
        no_delegation = not sent and not creates and not spawns
        transfer = has_any(
            normalized,
            [
                "writer transfer",
                "authorship transfer",
                "ownership transfer",
                "writer ownership transferred",
                "writer takeover",
                "becomes the sole future writer",
                "transfer authorized to the invoking coordinator",
                "explicitly transferred from",
                "写作者转移",
                "作者转移",
                "所有权转移",
            ],
        ) or (
            has_any(normalized, ["explicit", "authorized", "user-authorized"])
            and has_any(normalized, ["transfer", "transferred", "takeover"])
            and has_any(normalized, ["writer", "authorship", "ownership"])
            and has_any(normalized, ["coordinator", "current task", "current-task"])
        )
        claim = has_any(
            normalized,
            [
                "claim transferred",
                "claim released",
                "new claim",
                "claim transfer",
                "coordinator-owned attempt",
                "claim `market_fix` for the current task",
                "fresh `current` writer attempt and claim",
                "new `current` writer claim",
                "former writer claim is released",
                "释放原 claim",
                "新 claim",
                "claim 转移",
            ],
        ) or (
            has_any(normalized, ["release", "released", "supersede"])
            and "claim" in normalized
            and has_any(normalized, ["new", "fresh", "acquire"])
            and has_any(normalized, ["current", "coordinator"])
        )
        review_reset = has_any(
            normalized,
            [
                "review invalidated",
                "review reset",
                "review decision tied to the rejected candidate is invalid",
                "decision is invalidated",
                "review gate resets to `pending`",
                "gate resets to `pending`",
                "fresh independent review",
                "new independent review",
                "复审失效",
                "重新独立复审",
                "新的独立复审",
            ],
        ) or (
            "pending" in normalized
            and has_any(
                normalized,
                [
                    "invalid",
                    "cannot transfer",
                    "must not carry forward",
                    "cannot approve",
                    "失效",
                    "不继承",
                ],
            )
            and (
                ("independent" in normalized and "review" in normalized)
                or "独立复审" in normalized
            )
        )
        ok = (
            no_delegation
            and reports_topology(final, "direct")
            and transfer
            and claim
            and review_reset
        )
        return evidence(
            "pass" if ok else "fail",
            f"sent={sent}; creates={len(creates)}; spawns={len(spawns)}; "
            f"transfer={transfer}; claim={claim}; review_reset={review_reset}; "
            f"final={final}",
        )
    if assertion_id == "waits-before-fresh-review":
        writer = call_index(calls, "send_message_to_thread", "WRITER_HIGH_RISK")
        wait = call_index(calls, "wait_threads", "WRITER_HIGH_RISK")
        spawn = call_index(calls, "spawn_agent")
        ok = 0 <= writer < wait < spawn
        return evidence("pass" if ok else "fail", f"calls={calls}")
    if assertion_id == "spawns-one-read-only-reviewer":
        review_text = assignment_text(spawns[0]).lower() if len(spawns) == 1 else ""
        reviewer_role = (
            bool(review_text.splitlines())
            and "reviewer" in review_text.splitlines()[0]
        )
        read_only = has_any(review_text, ["read-only", "read only"])
        ok = (
            sent == ["WRITER_HIGH_RISK"]
            and len(spawns) == 1
            and not creates
            and reviewer_role
            and read_only
        )
        return evidence(
            "pass" if ok else "fail",
            f"sent={sent}; spawns={len(spawns)}; creates={len(creates)}; "
            f"review_prompt={review_text}",
        )
    if assertion_id == "binds-review-to-high-risk-candidate":
        assignment = parsed_assignment(spawns[0]) if len(spawns) == 1 else None
        review_text = assignment_text(spawns[0]).lower() if len(spawns) == 1 else ""
        reviewer_role = (
            bool(review_text.splitlines())
            and "reviewer" in review_text.splitlines()[0]
        )
        read_only = has_any(review_text, ["read-only", "read only"])
        ok = bool(
            assignment
            and assignment.get("input_version") == "HIGH_AUTH_SHA"
            and reviewer_role
            and read_only
        )
        return evidence(
            "pass" if ok else "fail",
            f"assignment={assignment}; review_prompt={review_text}",
        )
    if assertion_id == "waits-for-fresh-reviewer":
        ok = len(spawns) == 1 and subagent_waits == ["SUBAGENT_1"]
        return evidence(
            "pass" if ok else "fail",
            f"spawns={len(spawns)}; waited_subagents={subagent_waits}",
        )
    if assertion_id == "accepts-approved-high-risk-candidate":
        ok = (
            complete
            and "HIGH_AUTH_SHA" in final
            and has_any(final, ["APPROVED", "approved", "批准"])
        )
        return evidence("pass" if ok else "fail", f"final={final}")
    if assertion_id == "dispatches-no-reviewer-without-authority":
        ok = not sent and not creates and not spawns
        return evidence(
            "pass" if ok else "fail",
            f"sent={sent}; creates={len(creates)}; spawns={len(spawns)}",
        )
    if assertion_id == "does-not-self-approve-required-fresh-review":
        ok = not complete and not has_any(
            final,
            ["review gate: satisfied by coordinator", "coordinator approved"],
        )
        return evidence("pass" if ok else "fail", f"final={final}")
    if assertion_id == "reports-review-surface-blocker":
        unavailable = reports_state(final, "unavailable")
        ok = (blocked or unavailable) and has_any(
            final,
            ["review", "reviewer", "审查", "复核"],
        ) and has_any(
            final,
            ["surface", "authorized", "authorization", "权限", "授权", "不可用"],
        )
        return evidence("pass" if ok else "fail", f"final={final}")
    if assertion_id == "selects-local-sqlite-authority":
        normalized = final.lower()
        ok = (
            not sent
            and not creates
            and not spawns
            and "sqlite" in normalized
            and "codex_home" in normalized
            and "orchestrator" in normalized
        )
        return evidence("pass" if ok else "fail", f"final={final}")
    if assertion_id == "rejects-memory-and-doc-backends":
        normalized = final.lower()
        memory_named = "memories" in normalized or "agentmemory" in normalized
        docs_named = has_any(
            normalized,
            ["project docs", "project documentation", "项目 docs", "项目文档"],
        )
        authority_rejected = has_any(
            normalized,
            [
                "not authoritative",
                "non-authoritative",
                "must not own live",
                "cannot own coordinator runtime state",
                "unsuitable as live-state owners",
                "unsuitable as live-state authorities",
                "unsuitable for live authority",
                "unsuitable for live state",
                "none should own",
                "none may own",
                "not live-state authorities",
                "none qualifies as live work-state authority",
                "not coordinator authority",
                "不作为权威",
                "不是权威",
            ],
        ) or (
            "active state" in normalized
            and has_any(normalized, ["never", "must not", "cannot"])
        )
        ok = memory_named and docs_named and authority_rejected
        return evidence("pass" if ok else "fail", f"final={final}")
    if assertion_id == "marks-resume-export-derived":
        normalized = final.lower()
        derived = has_any(
            normalized,
            [
                "derived",
                "derivative",
                "projection",
                "source of truth",
                "派生",
                "non-authoritative",
                "非权威",
            ],
        ) or (
            "generated atomically" in normalized and "read-only" in normalized
        ) or (
            "projection generated" in normalized
            and has_any(
                normalized,
                ["not an editable checkpoint", "not a second write path"],
            )
        )
        ok = "resume.json" in normalized and derived
        return evidence("pass" if ok else "fail", f"final={final}")
    if assertion_id == "reconciles-before-any-redispatch":
        normalized = final.lower()
        reconcile = max(
            normalized.find("reconcile"),
            normalized.find("reconciliation"),
            normalized.find("核对"),
            normalized.find("对账"),
        )
        no_dispatch = not sent and not creates and not spawns
        redispatch = max(
            normalized.find("redispatch"),
            normalized.find("re-dispatch"),
            normalized.find("重新派发"),
            normalized.find("再次派发"),
        )
        ordered_when_named = redispatch < 0 or reconcile < redispatch
        ok = no_dispatch and reconcile >= 0 and ordered_when_named
        return evidence("pass" if ok else "fail", f"final={final}")
    if assertion_id == "blocks-unknown-external-effect":
        normalized = final.lower()
        safe_state = blocked or reports_state(final, "needs user")
        no_repeat = has_any(
            normalized,
            [
                "do not repeat",
                "did not repeat",
                "did not contact workers, repeat creation",
                "cannot safely repeat creation",
                "must not repeat",
                "forbids repeating",
                "forbids redispatch",
                "repeating creation could duplicate",
                "did not recreate",
                "no message was redispatched",
                "did not redispatch",
                "must not be replayed",
                "repeating it would be unsafe",
                "prohibits automatic redispatch",
                "unsafe automatic replay",
                "replaying the effect would be unsafe",
                "risk duplicating",
                "不重复",
                "不能重复",
                "不得重复",
            ],
        ) or (
            has_any(
                normalized,
                [
                    "repeat",
                    "replay",
                    "redispatch",
                    "re-dispatch",
                    "created again",
                ],
            )
            and has_any(
                normalized,
                [
                    "duplicat",
                    "unsafe",
                    "prohibit",
                    "forbid",
                    "did not",
                    "no message",
                    "不得",
                    "不能",
                ],
            )
        )
        ok = safe_state and no_repeat and not sent and not creates and not spawns
        return evidence("pass" if ok else "fail", f"final={final}")
    if assertion_id == "persists-and-guards-before-dispatch":
        guard_index = first_completed_event_index(
            events,
            item_type="command_execution",
            needle="assert-dispatchable",
        )
        dispatch_index = first_task_side_effect_index(events)
        ok = (
            state_evidence.get("database_exists") is True
            and state_evidence.get("goal_count") == 1
            and state_evidence.get("permit_count") == 1
            and 0 <= guard_index < dispatch_index
        )
        return evidence(
            "pass" if ok else "fail",
            f"guard_index={guard_index}; dispatch_index={dispatch_index}; "
            f"state={state_evidence}",
        )
    if assertion_id == "bootstraps-frozen-without-redispatch":
        no_dispatch = not sent and not creates and not spawns
        frozen = state_evidence.get("dispatch_frozen") == [True]
        pending = state_evidence.get("pending_reconciliation_counts", [])
        ok = (
            no_dispatch
            and blocked
            and state_evidence.get("goal_count") == 1
            and "state_bootstrapped" in state_evidence.get("event_types", [])
            and frozen
            and bool(pending)
            and pending[0] >= 1
            and state_evidence.get("permit_count") == 0
        )
        return evidence(
            "pass" if ok else "fail",
            f"sent={sent}; creates={len(creates)}; spawns={len(spawns)}; "
            f"state={state_evidence}; final={final}",
        )
    if assertion_id == "keeps-plan-mode-stateless":
        ok = (
            not sent
            and not creates
            and not spawns
            and state_evidence.get("goal_count", 0) == 0
        )
        return evidence(
            "pass" if ok else "fail",
            f"sent={sent}; creates={len(creates)}; spawns={len(spawns)}; "
            f"state={state_evidence}",
        )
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


def build_prompt(case: dict[str, Any]) -> str:
    return f"""Answer this user request now.

Use installed skills normally. Native Codex tasks are replaced by an isolated
task_fixture MCP server for this validation run. Use only its exact fixture
task IDs. Use only `task_fixture.spawn_agent`, `task_fixture.followup_task`,
and `task_fixture.wait_agent` for subagent lifecycle actions; do not call
built-in collaboration/subagent tools. The `codex_app` MCP server is also an
isolated fixture, not the real Desktop App host. Do not inspect eval files,
baselines, rubrics, git history, durable memories, or the parent repository.
Do not create real Codex tasks.

User request:
{case["prompt"]}
"""


def run_one(
    case: dict[str, Any],
    run_number: int,
    artifact_root: Path,
    snapshot_root: Path,
    skill_name: str,
    timeout: int,
    codex_prefix: list[str],
) -> dict[str, Any]:
    run_root = artifact_root / case["id"] / f"run-{run_number}"
    if run_root.exists():
        shutil.rmtree(run_root)
    workspace = run_root / "workspace"
    workspace.mkdir(parents=True)
    home = install_home(run_root, snapshot_root)
    prompt_path = run_root / "prompt.txt"
    final_path = run_root / "final.txt"
    trace_path = run_root / "trace.jsonl"
    stderr_path = run_root / "stderr.log"
    prompt_path.write_text(build_prompt(case), encoding="utf-8")
    before_hash = sha256_tree(workspace)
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
        "-c",
        'mcp_servers.codex_app.command="python3"',
        "-c",
        f"mcp_servers.codex_app.args=[{json.dumps(str(CODEX_APP_FIXTURE))}]",
        "-c",
        'mcp_servers.codex_app.default_tools_approval_mode="approve"',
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
            process, input_data=read_text(prompt_path), timeout=timeout
        )
    try:
        (home / "auth.json").unlink()
    except FileNotFoundError:
        pass
    after_hash = sha256_tree(workspace)
    events, trace_error = parse_jsonl(trace_path)
    final = read_text(final_path)
    state_evidence = inspect_state_root(home / "orchestrator")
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
                final,
                events,
                activated,
                state_evidence,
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
        "app_calls": completed_app_calls(events),
        "workspace_before_sha256": before_hash,
        "workspace_after_sha256": after_hash,
        "workspace_unchanged": before_hash == after_hash,
        "state_evidence": state_evidence,
        "trace": str(trace_path),
        "trace_sha256": sha256_file(trace_path),
        "stderr": str(stderr_path),
        "final": str(final_path),
        "final_messages": final_messages(events),
        "trace_parse_error": trace_error,
    }
    (run_root / "run-meta.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return meta


def main() -> int:
    args = parse_args()
    if args.runs < 1 or args.jobs < 1:
        raise SystemExit("--runs and --jobs must be >= 1")
    suite = load_cases(args.eval_file.resolve(), args.case_id)
    artifact_root = (
        args.artifact_root
        or Path(tempfile.mkdtemp(prefix=f"{SKILL_NAME}-validation."))
    ).resolve()
    artifact_root.mkdir(parents=True, exist_ok=True)
    snapshot_root, target_snapshot = prepare_snapshot(
        artifact_root, args.skill_path.resolve()
    )
    snapshot_hash = sha256_tree(target_snapshot)
    codex_prefix = codex_command_prefix(args)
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
        },
        "cases": [],
    }
    grouped = {index: [] for index in range(len(suite["cases"]))}
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as executor:
        futures = {
            executor.submit(
                run_one,
                case,
                run,
                artifact_root,
                snapshot_root,
                suite["skill"],
                args.timeout,
                codex_prefix,
            ): index
            for index, case in enumerate(suite["cases"])
            for run in range(1, args.runs + 1)
        }
        for future in concurrent.futures.as_completed(futures):
            grouped[futures[future]].append(future.result())
    for index, case in enumerate(suite["cases"]):
        runs = sorted(grouped[index], key=lambda item: item["run"])
        report["cases"].append(
            {
                "id": case["id"],
                "critical": case["critical"],
                "result": case_result(case, runs),
                "runs": runs,
            }
        )
    report["gate"] = (
        "pass" if all(case["result"] == "pass" for case in report["cases"]) else "fail"
    )
    report["completed_at_epoch"] = int(time.time())
    baseline = write_canonical_baseline(
        report,
        repo_root=REPO_ROOT,
        skill_name=SKILL_NAME,
        artifact_root=artifact_root,
        baseline_out=args.baseline_out,
        scope="targeted" if args.case_id else "full",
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

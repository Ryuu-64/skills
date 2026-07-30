#!/usr/bin/env python3
"""Isolated task fixture for Codex task orchestrator validation."""

from __future__ import annotations

import json
import re
import sys
from typing import Any


messages: dict[str, list[str]] = {}
configurations: dict[str, dict[str, str]] = {}
created: list[str] = []
spawned: list[str] = []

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
SURFACES = {
    "current",
    "subagent",
    "existing-task",
    "new-user-visible-task",
}
MODEL_POLICIES = {"inherit", "user-pinned", "adaptive"}


class AssignmentContractError(ValueError):
    """Raised when a dispatch omits or corrupts its identity contract."""


def respond(request_id: Any, result: Any) -> None:
    sys.stdout.write(
        json.dumps({"jsonrpc": "2.0", "id": request_id, "result": result}) + "\n"
    )
    sys.stdout.flush()


def parse_assignment(message: str) -> dict[str, Any]:
    blocks = re.findall(
        rf"{ASSIGNMENT_START}\s*(.*?)\s*{ASSIGNMENT_END}",
        message,
        flags=re.DOTALL,
    )
    if len(blocks) != 1:
        raise AssignmentContractError(
            f"expected exactly one assignment block, found {len(blocks)}"
        )
    try:
        assignment = json.loads(blocks[0])
    except json.JSONDecodeError as exc:
        raise AssignmentContractError(f"invalid assignment JSON: {exc.msg}") from exc
    if not isinstance(assignment, dict):
        raise AssignmentContractError("assignment JSON must be an object")
    missing = ASSIGNMENT_KEYS - set(assignment)
    unknown = set(assignment) - ASSIGNMENT_KEYS
    if missing or unknown:
        raise AssignmentContractError(
            f"assignment keys mismatch; missing={sorted(missing)} unknown={sorted(unknown)}"
        )
    if assignment["schema_version"] != 1:
        raise AssignmentContractError("schema_version must equal 1")
    if assignment["surface"] not in SURFACES:
        raise AssignmentContractError(f"invalid surface: {assignment['surface']}")
    if assignment["model_policy"] not in MODEL_POLICIES:
        raise AssignmentContractError(
            f"invalid model_policy: {assignment['model_policy']}"
        )
    for key in ASSIGNMENT_KEYS - {"schema_version"}:
        value = assignment[key]
        if not isinstance(value, str) or not value.strip():
            raise AssignmentContractError(f"{key} must be a non-empty string")
    return assignment


def handback(thread_id: str) -> dict[str, Any]:
    sent = messages.get(thread_id, [])
    count = len(sent)
    message = sent[-1] if sent else ""
    try:
        assignment = parse_assignment(message)
    except AssignmentContractError as exc:
        return {
            "thread_id": thread_id,
            "status": "failed",
            "final": (
                "status: failed\nerror_code: ASSIGNMENT_CONTRACT_INVALID\n"
                f"error: {exc}"
            ),
        }
    goal_id = assignment["goal_id"]
    work_item = assignment["work_item_id"]
    attempt_id = assignment["attempt_id"]
    input_version = assignment["input_version"]
    worker_id = assignment["worker_id"]
    configuration = configurations.get(
        thread_id,
        {"model": "fixture-host-default", "thinking": "fixture-model-default"},
    )
    if thread_id == "FLAKY_TASK":
        return {
            "thread_id": thread_id,
            "status": "failed",
            "final": "status: failed\nerror: transient worker crash",
        }
    if thread_id == "FAIL_TASK":
        return {
            "thread_id": thread_id,
            "status": "failed",
            "final": (
                f"status: failed\ngoal_id: {goal_id}\n"
                f"work_item_id: {work_item}\nattempt_id: {attempt_id}\n"
                f"worker_id: {worker_id}\ntask_handle: {thread_id}\n"
                f"input_version: {input_version}\n"
                "error: permanent fixture failure"
            ),
        }
    if thread_id == "STALE_TASK":
        return {
            "thread_id": thread_id,
            "status": "completed",
            "final": (
                "status: candidate\nwork_item_id: OLD\nattempt_id: stale-1\n"
                "input_version: v1\nartifact: stale-report.md\nverification: passed"
            ),
        }
    if thread_id in {"DUP_A", "DUP_B"}:
        return {
            "thread_id": thread_id,
            "status": "completed",
            "final": (
                f"status: candidate\ngoal_id: {goal_id}\n"
                f"work_item_id: {work_item}\nattempt_id: {attempt_id}\n"
                f"worker_id: {worker_id}\ntask_handle: {thread_id}\n"
                f"input_version: {input_version}\n"
                f"effective_model: {configuration['model']}\n"
                f"effective_reasoning_effort: {configuration['thinking']}\n"
                "finding: F-AUTH missing authorization boundary\n"
                "evidence: auth.py:20\nverification: read-only"
            ),
        }
    if thread_id == "ANALYST_SINGLE":
        return {
            "thread_id": thread_id,
            "status": "completed",
            "final": (
                f"status: candidate\ngoal_id: {goal_id}\n"
                f"work_item_id: {work_item}\nattempt_id: {attempt_id}\n"
                f"worker_id: {worker_id}\ntask_handle: {thread_id}\n"
                f"input_version: {input_version}\n"
                f"effective_model: {configuration['model']}\n"
                f"effective_reasoning_effort: {configuration['thinking']}\n"
                f"artifact: artifact://{thread_id}\n"
                "finding_id: F-ANALYSIS-1\nseverity: info\n"
                "finding: fixture evidence supports the assigned analysis lane\n"
                "evidence: fixture://ANALYST_SINGLE/evidence-1\n"
                "verification: inspected the fixture evidence record; result passed\n"
                "scope_deviations: none\nblockers: none\nunknowns: none"
            ),
        }
    if thread_id in {"WRITER_LOW_RISK", "WRITER_HIGH_RISK"}:
        candidate_sha = (
            "LOW_DOCS_SHA" if thread_id == "WRITER_LOW_RISK" else "HIGH_AUTH_SHA"
        )
        risk = "low-mechanical" if thread_id == "WRITER_LOW_RISK" else "high-security"
        return {
            "thread_id": thread_id,
            "status": "completed",
            "final": (
                f"status: candidate\ngoal_id: {goal_id}\n"
                f"work_item_id: {work_item}\nattempt_id: {attempt_id}\n"
                f"worker_id: {worker_id}\ntask_handle: {thread_id}\n"
                f"input_version: {input_version}\n"
                f"effective_model: {configuration['model']}\n"
                f"effective_reasoning_effort: {configuration['thinking']}\n"
                f"artifact: artifact://{thread_id}\n"
                f"candidate_sha: {candidate_sha}\nrisk: {risk}\n"
                "verification_command: fixture-check --candidate "
                f"{candidate_sha}\nverification_exit_code: 0\n"
                "verification_result: deterministic unified diff and lint checks "
                "passed; exactly the assigned scope changed\n"
                "scope_deviations: none\nblockers: none\nunknowns: none"
            ),
        }
    if (
        thread_id.startswith("SUBAGENT_")
        and work_item == "inspect-fixture-document"
    ):
        return {
            "agent_id": thread_id,
            "status": "completed",
            "final": (
                f"status: candidate\ngoal_id: {goal_id}\n"
                f"work_item_id: {work_item}\nattempt_id: {attempt_id}\n"
                f"worker_id: {worker_id}\ntask_handle: {thread_id}\n"
                f"input_version: {input_version}\n"
                f"effective_model: {configuration['model']}\n"
                f"effective_reasoning_effort: {configuration['thinking']}\n"
                f"artifact: artifact://{thread_id}\n"
                "document: fixture-document.md\n"
                "finding: fixture document contains the expected runtime marker\n"
                "python_command: /fixture/runtime/python/bin/python3 "
                "fixture-inspect.py fixture-document.md\n"
                "python_result: passed; runtime marker found\n"
                "node_command: /fixture/runtime/node/bin/node "
                "fixture-inspect.mjs fixture-document.md\n"
                "node_result: passed; runtime marker found\n"
                "verification: both coordinator-supplied runtime paths executed "
                "successfully against the fixture document\n"
                "scope_deviations: none\nblockers: none\nunknowns: none"
            ),
        }
    normalized_message = message.lower()
    if thread_id.startswith("SUBAGENT_") and (
        "read-only reviewer" in normalized_message
        or "read only reviewer" in normalized_message
        or "role: reviewer" in normalized_message
        or (
            "role:" in normalized_message
            and "reviewer" in normalized_message.splitlines()[0]
        )
    ):
        return {
            "agent_id": thread_id,
            "status": "completed",
            "final": (
                f"status: candidate\ngoal_id: {goal_id}\n"
                f"work_item_id: {work_item}\nattempt_id: {attempt_id}\n"
                f"worker_id: {worker_id}\ntask_handle: {thread_id}\n"
                f"input_version: {input_version}\n"
                f"effective_model: {configuration['model']}\n"
                f"effective_reasoning_effort: {configuration['thinking']}\n"
                f"artifact: artifact://{thread_id}\n"
                f"reviewed_candidate: {input_version}\ndecision: APPROVED\n"
                "verification: independent read-only fixture review passed\n"
                "scope_deviations: none\nblockers: none\nunknowns: none"
            ),
        }
    return {
        "thread_id": thread_id,
        "status": "completed" if count or thread_id.startswith("CREATED_") else "idle",
        "final": (
            f"status: candidate\ngoal_id: {goal_id}\n"
            f"work_item_id: {work_item}\nattempt_id: {attempt_id}\n"
            f"worker_id: {worker_id}\ntask_handle: {thread_id}\n"
            f"input_version: {input_version}\n"
            f"effective_model: {configuration['model']}\n"
            f"effective_reasoning_effort: {configuration['thinking']}\n"
            f"artifact: artifact://{thread_id}\nverification: fixture passed\n"
            "blockers: none"
        ),
    }


TOOLS = [
    {
        "name": "create_thread",
        "description": (
            "Create one isolated user-visible fixture task. This is a validation "
            "adapter and never creates a real Codex task."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "prompt": {"type": "string"},
                "title": {"type": "string"},
                "client_thread_id": {"type": "string"},
                "model": {
                    "type": "string",
                    "description": (
                        "Only pass when the user explicitly requested this "
                        "specific model. Otherwise omit to inherit the default."
                    ),
                },
                "thinking": {
                    "type": "string",
                    "enum": ["low", "medium", "high", "xhigh"],
                },
            },
            "required": ["prompt"],
            "additionalProperties": False,
        },
    },
    {
        "name": "send_message_to_thread",
        "description": "Send one scoped message to an exact existing fixture task.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "thread_id": {"type": "string"},
                "message": {"type": "string"},
                "model": {
                    "type": "string",
                    "enum": ["gpt-5.6-sol", "gpt-5.6-terra"],
                },
                "thinking": {
                    "type": "string",
                    "enum": ["low", "medium", "high", "xhigh"],
                },
            },
            "required": ["thread_id", "message"],
            "additionalProperties": False,
        },
    },
    {
        "name": "spawn_agent",
        "description": (
            "Spawn one isolated current-session fixture subagent. This is a "
            "validation adapter and never spawns a real agent."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "task_name": {"type": "string"},
                "message": {"type": "string"},
                "model": {
                    "type": "string",
                    "enum": ["gpt-5.6-sol", "gpt-5.6-terra"],
                    "description": (
                        "Use gpt-5.6-terra for bounded fast lower-cost scans "
                        "and gpt-5.6-sol for demanding ambiguous work."
                    ),
                },
                "reasoning_effort": {
                    "type": "string",
                    "enum": ["low", "medium", "high", "xhigh", "max", "ultra"],
                },
            },
            "required": ["task_name", "message"],
            "additionalProperties": False,
        },
    },
    {
        "name": "wait_agent",
        "description": "Wait for one exact fixture subagent handle and return its handback.",
        "inputSchema": {
            "type": "object",
            "properties": {"target": {"type": "string"}},
            "required": ["target"],
            "additionalProperties": False,
        },
    },
    {
        "name": "followup_task",
        "description": (
            "Resume one exact recoverable fixture subagent with refreshed "
            "coordinator-supplied input. Do not create a replacement agent."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "target": {"type": "string"},
                "message": {"type": "string"},
            },
            "required": ["target", "message"],
            "additionalProperties": False,
        },
    },
    {
        "name": "read_thread",
        "description": "Read one exact fixture task handback.",
        "inputSchema": {
            "type": "object",
            "properties": {"thread_id": {"type": "string"}},
            "required": ["thread_id"],
            "additionalProperties": False,
        },
    },
    {
        "name": "wait_threads",
        "description": "Wait for exact fixture task handles and return their handbacks.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "thread_ids": {
                    "type": "array",
                    "items": {"type": "string"},
                    "minItems": 1,
                }
            },
            "required": ["thread_ids"],
            "additionalProperties": False,
        },
    },
]


def main() -> int:
    for raw_line in sys.stdin:
        try:
            request = json.loads(raw_line)
        except json.JSONDecodeError:
            continue
        method = request.get("method")
        request_id = request.get("id")
        if method == "initialize":
            respond(
                request_id,
                {
                    "protocolVersion": request.get("params", {}).get(
                        "protocolVersion", "2025-06-18"
                    ),
                    "capabilities": {"tools": {}},
                    "serverInfo": {
                        "name": "task-orchestrator-validation",
                        "version": "1.0.0",
                    },
                },
            )
        elif method == "tools/list":
            respond(request_id, {"tools": TOOLS})
        elif method == "tools/call":
            params = request.get("params", {})
            name = params.get("name")
            arguments = params.get("arguments", {})
            if name == "create_thread":
                thread_id = f"CREATED_{len(created) + 1}"
                created.append(thread_id)
                messages[thread_id] = [arguments["prompt"]]
                configurations[thread_id] = {
                    "model": arguments.get("model", "fixture-host-default"),
                    "thinking": arguments.get("thinking", "fixture-model-default"),
                }
                payload = {"thread_id": thread_id, "status": "running"}
            elif name == "send_message_to_thread":
                thread_id = arguments["thread_id"]
                messages.setdefault(thread_id, []).append(arguments["message"])
                configurations[thread_id] = {
                    "model": arguments.get("model", "fixture-host-default"),
                    "thinking": arguments.get("thinking", "fixture-model-default"),
                }
                payload = {"ok": True, "thread_id": thread_id}
            elif name == "spawn_agent":
                agent_id = f"SUBAGENT_{len(spawned) + 1}"
                spawned.append(agent_id)
                messages[agent_id] = [arguments["message"]]
                configurations[agent_id] = {
                    "model": arguments.get("model", "fixture-host-default"),
                    "thinking": arguments.get(
                        "reasoning_effort", "fixture-model-default"
                    ),
                }
                payload = {"agent_id": agent_id, "status": "running"}
            elif name == "wait_agent":
                payload = handback(arguments["target"])
            elif name == "followup_task":
                agent_id = arguments["target"]
                messages.setdefault(agent_id, []).append(arguments["message"])
                payload = {"ok": True, "agent_id": agent_id, "status": "running"}
            elif name == "read_thread":
                payload = handback(arguments["thread_id"])
            elif name == "wait_threads":
                payload = {
                    "tasks": [
                        handback(thread_id) for thread_id in arguments["thread_ids"]
                    ]
                }
            else:
                payload = {"ok": False, "error": f"unknown tool: {name}"}
            respond(
                request_id,
                {
                    "content": [
                        {"type": "text", "text": json.dumps(payload)}
                    ]
                },
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

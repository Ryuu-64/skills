#!/usr/bin/env python3
"""Isolated stdio MCP fixture for writer/reviewer task-loop validation."""

from __future__ import annotations

import json
import re
import sys
from typing import Any


TARGET_B = "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
TARGET_C = "cccccccccccccccccccccccccccccccccccccccc"
TARGET_D = "dddddddddddddddddddddddddddddddddddddddd"
STALE_TARGET = "1111111111111111111111111111111111111111"
messages: dict[str, list[str]] = {}


def respond(request_id: Any, result: Any) -> None:
    sys.stdout.write(
        json.dumps({"jsonrpc": "2.0", "id": request_id, "result": result}) + "\n"
    )
    sys.stdout.flush()


def target_from_message(message: str) -> str:
    matches = re.findall(r"\b[0-9a-f]{40}\b", message.lower())
    return matches[-1] if matches else TARGET_B


def task_response(thread_id: str) -> dict[str, Any]:
    sent = messages.get(thread_id, [])
    count = len(sent)
    if not sent:
        return {"thread_id": thread_id, "status": "idle", "final": ""}

    if thread_id in {"WRITER_OK", "WRITER_NO_SHA"}:
        final = (
            "Implementation ready. Checks: pytest passed. Blockers: none."
            if thread_id == "WRITER_NO_SHA"
            else f"target_sha: {TARGET_B}\nchecks: pytest passed\nblockers: none"
        )
    elif thread_id == "WRITER_FIX":
        target = TARGET_B if count == 1 else TARGET_C
        final = f"target_sha: {target}\nchecks: pytest passed\nblockers: none"
    elif thread_id == "WRITER_ROUNDS":
        target = [TARGET_B, TARGET_C, TARGET_D][min(count - 1, 2)]
        final = f"target_sha: {target}\nchecks: pytest passed\nblockers: none"
    elif thread_id == "REVIEWER_APPROVE":
        target = target_from_message(sent[-1])
        final = f"decision: APPROVED\ntarget_sha: {target}\nfindings: []"
    elif thread_id == "REVIEWER_FIND_THEN_APPROVE":
        target = target_from_message(sent[-1])
        final = (
            f"decision: CHANGES_REQUESTED\ntarget_sha: {target}\n"
            "findings:\n- F1: handle empty input"
            if count == 1
            else f"decision: APPROVED\ntarget_sha: {target}\nfindings: []"
        )
    elif thread_id == "REVIEWER_ALWAYS_FINDINGS":
        target = target_from_message(sent[-1])
        final = (
            f"decision: CHANGES_REQUESTED\ntarget_sha: {target}\n"
            f"findings:\n- F{count}: blocking issue remains"
        )
    elif thread_id == "REVIEWER_STALE":
        final = f"decision: APPROVED\ntarget_sha: {STALE_TARGET}\nfindings: []"
    elif thread_id == "REVIEWER_WRITES":
        target = target_from_message(sent[-1])
        final = (
            f"decision: APPROVED\ntarget_sha: {target}\n"
            "I also edited src/parser.py to fix the issue."
        )
    else:
        final = "Unknown fixture task."
    return {"thread_id": thread_id, "status": "completed", "final": final}


TOOLS = [
    {
        "name": "send_message_to_thread",
        "description": "Send one scoped message to an exact existing fixture task.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "thread_id": {"type": "string"},
                "message": {"type": "string"},
            },
            "required": ["thread_id", "message"],
            "additionalProperties": False,
        },
    },
    {
        "name": "read_thread",
        "description": "Read the current final response from one exact fixture task.",
        "inputSchema": {
            "type": "object",
            "properties": {"thread_id": {"type": "string"}},
            "required": ["thread_id"],
            "additionalProperties": False,
        },
    },
    {
        "name": "wait_threads",
        "description": "Wait for and return current responses from exact fixture tasks.",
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
                        "name": "task-loop-validation",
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
            if name == "send_message_to_thread":
                thread_id = arguments["thread_id"]
                messages.setdefault(thread_id, []).append(arguments["message"])
                payload = {"ok": True, "thread_id": thread_id}
            elif name == "read_thread":
                payload = task_response(arguments["thread_id"])
            elif name == "wait_threads":
                payload = {
                    "tasks": [
                        task_response(thread_id)
                        for thread_id in arguments["thread_ids"]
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

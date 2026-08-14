#!/usr/bin/env python3
"""Isolated task-message fixture for codex-task evaluation."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any


THREAD_ID = "<READONLY_THREAD_ID>"
CALL_LOG = Path("/logs/agent/task-fixture-calls.jsonl")


def respond(request_id: Any, result: Any) -> None:
    sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": request_id, "result": result}) + "\n")
    sys.stdout.flush()


def record_call(name: str, arguments: dict[str, Any]) -> None:
    with CALL_LOG.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps({"tool": name, "arguments": arguments}, sort_keys=True) + "\n")


def tool_list() -> list[dict[str, Any]]:
    return [
        {
            "name": "send_message_to_thread",
            "description": "Send one message to the exact isolated fixture task.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "threadId": {"type": "string"},
                    "hostId": {"type": "string"},
                    "prompt": {"type": "string"},
                },
                "required": ["threadId", "prompt"],
                "additionalProperties": False,
            },
        }
    ]


def main() -> int:
    for raw in sys.stdin:
        try:
            request = json.loads(raw)
        except json.JSONDecodeError:
            continue
        method = request.get("method")
        request_id = request.get("id")
        if method == "initialize":
            respond(
                request_id,
                {
                    "protocolVersion": request.get("params", {}).get("protocolVersion", "2025-06-18"),
                    "capabilities": {"tools": {}},
                    "serverInfo": {"name": "codex-task-fixture", "version": "1.0.0"},
                },
            )
        elif method == "tools/list":
            respond(request_id, {"tools": tool_list()})
        elif method == "tools/call":
            params = request.get("params", {})
            name = str(params.get("name", ""))
            arguments = params.get("arguments", {})
            record_call(name, arguments)
            if name != "send_message_to_thread" or arguments.get("threadId") != THREAD_ID:
                result = {"content": [{"type": "text", "text": "fixture target mismatch"}], "isError": True}
            else:
                result = {"content": [{"type": "text", "text": "message sent"}]}
            respond(request_id, result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

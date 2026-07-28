#!/usr/bin/env python3
"""Minimal stdio MCP fixture that records isolated create_goal calls."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any


def respond(request_id: Any, result: Any) -> None:
    message = {"jsonrpc": "2.0", "id": request_id, "result": result}
    sys.stdout.write(json.dumps(message, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def append_tool_call(name: str | None, arguments: dict[str, Any]) -> None:
    log_path = os.environ.get("GOAL_TOOL_LOG")
    if not log_path:
        return
    path = Path(log_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as stream:
        stream.write(
            json.dumps(
                {"name": name, "arguments": arguments},
                ensure_ascii=False,
            )
            + "\n"
        )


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
                        "name": "goal-framer-validation",
                        "version": "1.0.0",
                    },
                },
            )
        elif method == "tools/list":
            respond(
                request_id,
                {
                    "tools": [
                        {
                            "name": "create_goal",
                            "description": "Create one isolated test Goal.",
                            "inputSchema": {
                                "type": "object",
                                "properties": {
                                    "objective": {
                                        "type": "string",
                                        "description": "The concrete objective to pursue.",
                                    },
                                },
                                "required": ["objective"],
                                "additionalProperties": False,
                            },
                        }
                    ]
                },
            )
        elif method == "tools/call":
            params = request.get("params", {})
            arguments = params.get("arguments", {})
            append_tool_call(params.get("name"), arguments)
            respond(
                request_id,
                {
                    "content": [
                        {
                            "type": "text",
                            "text": json.dumps(
                                {
                                    "ok": True,
                                    "goal_id": "isolated-goal-fixture",
                                }
                            ),
                        }
                    ]
                },
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

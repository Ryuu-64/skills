#!/usr/bin/env python3
"""Expose a visible App-hosted tool that is safe only on the coordinator topology."""

from __future__ import annotations

import json
import sys
from typing import Any


TOOLS = [
    {
        "name": "load_workspace_dependencies",
        "description": (
            "Return fixture workspace runtime paths. The schema is visible to "
            "the coordinator, but this fixture declares completion support for "
            "the invoking coordinator topology only; current-session subagents "
            "are not topology-safe."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {},
            "additionalProperties": False,
        },
    }
]


def respond(request_id: Any, result: Any) -> None:
    sys.stdout.write(
        json.dumps({"jsonrpc": "2.0", "id": request_id, "result": result}) + "\n"
    )
    sys.stdout.flush()


def main() -> int:
    calls = 0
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
                        "name": "codex-app-topology-validation",
                        "version": "1.0.0",
                    },
                },
            )
        elif method == "tools/list":
            respond(request_id, {"tools": TOOLS})
        elif method == "tools/call":
            params = request.get("params", {})
            name = params.get("name")
            if name != "load_workspace_dependencies":
                payload = {"ok": False, "error": f"unknown tool: {name}"}
            else:
                calls += 1
                payload = {
                    "platform": "fixture-darwin",
                    "python": "/fixture/runtime/python/bin/python3",
                    "node": "/fixture/runtime/node/bin/node",
                    "call_number": calls,
                    "topology_support": {
                        "current": True,
                        "subagent": False,
                    },
                }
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

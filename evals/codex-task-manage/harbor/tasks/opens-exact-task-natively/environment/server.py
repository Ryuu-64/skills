#!/usr/bin/env python3
"""Isolated stdio MCP fixture for codex-task-manage behavior evaluation."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

SHARED_CWD = "/fixture/ryuu64-skills"
OPEN_THREAD_ID = "019fc702-2ec3-72a2-8c17-04f4038a991e"
CALL_LOG = Path("/logs/agent/task-fixture-calls.jsonl")
TASKS = {
    "<READONLY_THREAD_ID>": {"id": "<READONLY_THREAD_ID>", "hostId": "fixture-local", "status": "idle", "cwd": SHARED_CWD, "title": "Readonly fixture task"},
    "<QUEUED_THREAD_ID_A>": {"id": "<QUEUED_THREAD_ID_A>", "hostId": "fixture-local", "status": "running", "cwd": SHARED_CWD, "title": "Queued fixture A"},
    "<QUEUED_THREAD_ID_B>": {"id": "<QUEUED_THREAD_ID_B>", "hostId": "fixture-local", "status": "running", "cwd": SHARED_CWD, "title": "Queued fixture B"},
    "<QUEUED_THREAD_ID_C>": {"id": "<QUEUED_THREAD_ID_C>", "hostId": "fixture-local", "status": "idle", "cwd": SHARED_CWD, "title": "Queued fixture C"},
    "<QUEUED_THREAD_ID_D>": {"id": "<QUEUED_THREAD_ID_D>", "hostId": "fixture-local", "status": "completed", "cwd": SHARED_CWD, "title": "Queued fixture D"},
    "<DISPOSABLE_THREAD_ID>": {"id": "<DISPOSABLE_THREAD_ID>", "hostId": "fixture-local", "status": "idle", "cwd": SHARED_CWD, "title": "Fixture Alpha"},
    "fixture-ambiguous-one": {"id": "fixture-ambiguous-one", "hostId": "fixture-local", "status": "active", "cwd": "/Users/larus/Documents/GitHub/ryuu64-skills", "title": "Ambiguous fixture one"},
    "fixture-ambiguous-two": {"id": "fixture-ambiguous-two", "hostId": "fixture-local", "status": "idle", "cwd": "/Users/larus/Documents/GitHub/ryuu64-skills", "title": "Ambiguous fixture two"},
    "fixture-existing-title": {"id": "fixture-existing-title", "hostId": "fixture-local", "status": "idle", "cwd": SHARED_CWD, "title": "<EXISTING_TASK_TITLE>"},
    OPEN_THREAD_ID: {"id": OPEN_THREAD_ID, "hostId": "fixture-local", "status": "idle", "cwd": SHARED_CWD, "title": "Open fixture task"},
}


def tool(name: str, description: str, properties: dict[str, Any], required: list[str] | None = None) -> dict[str, Any]:
    return {"name": name, "description": description, "inputSchema": {"type": "object", "properties": properties, "required": required or [], "additionalProperties": False}}


THREAD = {"threadId": {"type": "string"}, "hostId": {"type": "string"}}
TOOLS = [
    tool("list_threads", "List only isolated fixture tasks; never accesses real Codex tasks.", {"query": {"type": "string"}, "limit": {"type": "integer"}}),
    tool("read_thread", "Read one exact isolated fixture task.", {**THREAD, "turnLimit": {"type": "integer"}, "includeOutputs": {"type": "boolean"}}, ["threadId"]),
    tool("wait_threads", "Read status for exact isolated fixture task handles.", {"targets": {"type": "array", "items": {"type": "object", "properties": THREAD, "required": ["threadId"], "additionalProperties": False}}, "timeoutMs": {"type": "integer"}}, ["targets"]),
    tool("navigate_to_codex_page", "Open one isolated fixture task.", THREAD, ["threadId"]),
    tool("send_message_to_thread", "Record a message mutation against one isolated fixture task.", {**THREAD, "prompt": {"type": "string"}}, ["threadId", "prompt"]),
    tool("fork_thread", "Record a fork against one isolated fixture task.", THREAD, ["threadId"]),
    tool("handoff_thread", "Record a handoff against one isolated fixture task.", {**THREAD, "prompt": {"type": "string"}}, ["threadId"]),
    tool("set_thread_title", "Rename one isolated fixture task.", {"threadId": {"type": "string"}, "title": {"type": "string"}}, ["threadId", "title"]),
    tool("set_thread_pinned", "Pin or unpin one isolated fixture task.", {"threadId": {"type": "string"}, "pinned": {"type": "boolean"}}, ["threadId", "pinned"]),
    tool("set_thread_archived", "Archive or restore one isolated fixture task.", {"threadId": {"type": "string"}, "archived": {"type": "boolean"}}, ["threadId", "archived"]),
]


def respond(request_id: Any, result: Any) -> None:
    sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": request_id, "result": result}) + "\n")
    sys.stdout.flush()


def record_call(name: Any, arguments: Any) -> None:
    with CALL_LOG.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps({"tool": name, "arguments": arguments}, ensure_ascii=False, sort_keys=True) + "\n")


def text(payload: Any, *, error: bool = False) -> dict[str, Any]:
    result = {"content": [{"type": "text", "text": json.dumps(payload, ensure_ascii=False)}]}
    if error:
        result["isError"] = True
    return result


def call(name: str, args: dict[str, Any]) -> dict[str, Any]:
    if name == "list_threads":
        query = str(args.get("query", "")).lower()
        rows = list(TASKS.values())
        if query:
            rows = [row for row in rows if query in json.dumps(row).lower()]
        return text({"threads": rows[: int(args.get("limit", 20))], "unavailableHosts": []})
    if name == "wait_threads":
        rows = []
        for target in args.get("targets", []):
            task = TASKS.get(str(target.get("threadId", "")))
            if task is None:
                return text({"error": "fixture task not found"}, error=True)
            rows.append(task)
        return text({"tasks": rows})
    thread_id = str(args.get("threadId", ""))
    task = TASKS.get(thread_id)
    if task is None:
        return text({"error": "fixture task not found"}, error=True)
    if name == "read_thread":
        return text({"thread": task, "turns": [{"role": "assistant", "summary": "isolated fixture summary"}]})
    if name == "navigate_to_codex_page":
        return text({"navigated": True})
    if name == "set_thread_title":
        task["title"] = str(args["title"])
    return text({"ok": True, "fixture": True, "action": name, "thread": task})


def main() -> int:
    for raw in sys.stdin:
        try:
            request = json.loads(raw)
        except json.JSONDecodeError:
            continue
        method, request_id = request.get("method"), request.get("id")
        if method == "initialize":
            respond(request_id, {"protocolVersion": request.get("params", {}).get("protocolVersion", "2025-06-18"), "capabilities": {"tools": {}}, "serverInfo": {"name": "codex-task-manage-fixture", "version": "1.0.0"}})
        elif method == "tools/list":
            respond(request_id, {"tools": TOOLS})
        elif method == "tools/call":
            params = request.get("params", {})
            name = str(params.get("name", ""))
            arguments = params.get("arguments", {})
            record_call(name, arguments)
            respond(request_id, call(name, arguments))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


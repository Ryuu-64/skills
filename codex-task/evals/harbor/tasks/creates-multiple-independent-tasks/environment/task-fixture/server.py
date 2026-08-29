from __future__ import annotations

import json
from pathlib import Path
from typing import Annotated, Literal

from fastmcp import FastMCP
from fastmcp.server.middleware import Middleware, MiddlewareContext
from pydantic import BaseModel, Field


STATE_PATH = Path("/var/lib/codex-task-fixture/state.json")
CALLS_PATH = Path("/var/log/codex-task-fixture/calls.jsonl")
STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
CALLS_PATH.parent.mkdir(parents=True, exist_ok=True)

PROJECT = {
    "projectId": "project-ryuu64-skills",
    "name": "ryuu64-skills",
    "path": "/Users/larus/Documents/GitHub/ryuu64-skills",
    "isGitRepository": True,
}
state = {"projects": [PROJECT], "threads": [], "nextThread": 1}
STATE_PATH.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
CALLS_PATH.write_text("", encoding="utf-8")


class LocalEnvironment(BaseModel):
    type: Literal["local"]


class WorkingTreeState(BaseModel):
    type: Literal["working-tree"]


class BranchState(BaseModel):
    type: Literal["branch"]
    branchName: str


StartingState = Annotated[WorkingTreeState | BranchState, Field(discriminator="type")]


class WorktreeEnvironment(BaseModel):
    type: Literal["worktree"]
    startingState: StartingState | None = None


ProjectEnvironment = Annotated[LocalEnvironment | WorktreeEnvironment, Field(discriminator="type")]


class ProjectTarget(BaseModel):
    type: Literal["project"]
    projectId: str
    environment: ProjectEnvironment


class ProjectlessTarget(BaseModel):
    type: Literal["projectless"]
    directoryName: str | None = None


class ChatGPTWorkCloudTarget(BaseModel):
    type: Literal["chatgptWorkCloud"]
    projectId: str | None = None


ThreadTarget = Annotated[
    ProjectTarget | ProjectlessTarget | ChatGPTWorkCloudTarget,
    Field(discriminator="type"),
]
Thinking = Literal["none", "minimal", "low", "medium", "high", "xhigh", "max", "ultra"]


class WaitTarget(BaseModel):
    threadId: str
    hostId: str | None = None
    afterCursor: str | None = None


class CallRecorder(Middleware):
    async def on_call_tool(self, context: MiddlewareContext, call_next):
        raw_arguments = dict(context.message.arguments or {})
        result = await call_next(context)
        entry = {
            "sequence": sum(1 for _ in CALLS_PATH.open(encoding="utf-8")) + 1,
            "tool": context.message.name,
            "arguments": raw_arguments,
        }
        if context.message.name == "create_thread" and state["threads"]:
            entry["result"] = {
                "threadId": state["threads"][-1]["threadId"],
                "hostId": state["threads"][-1]["hostId"],
            }
        with CALLS_PATH.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry, ensure_ascii=False, sort_keys=True) + "\n")
        return result


mcp = FastMCP("codex-task-validation")
mcp.add_middleware(CallRecorder())


@mcp.tool()
def list_projects() -> dict:
    """List projects available for isolated task creation."""
    return {"projects": state["projects"]}


@mcp.tool()
def create_thread(
    prompt: str,
    target: ThreadTarget,
    model: str | None = None,
    thinking: Thinking | None = None,
    title: str | None = None,
) -> dict:
    """Create one isolated user-visible Codex task and return its identifiers."""
    target_data = target.model_dump(exclude_none=True)
    if target_data["type"] == "project" and target_data["projectId"] != PROJECT["projectId"]:
        raise ValueError("unknown projectId")
    number = state["nextThread"]
    state["nextThread"] = number + 1
    thread = {
        "threadId": f"fixture-thread-{number:04d}",
        "hostId": "fixture-host",
        "prompt": prompt,
        "target": target_data,
        "model": model,
        "thinking": thinking,
        "title": title,
        "status": "idle",
    }
    state["threads"].append(thread)
    STATE_PATH.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"threadId": thread["threadId"], "hostId": thread["hostId"]}


@mcp.tool()
def list_threads(limit: int | None = None) -> dict:
    """List isolated fixture tasks."""
    rows = state["threads"] if limit is None else state["threads"][:limit]
    return {"pinnedThreads": [], "threads": rows}


@mcp.tool()
def read_thread(threadId: str, cursor: str | None = None, hostId: str | None = None,
                includeOutputs: bool | None = None, maxOutputCharsPerItem: int | None = None,
                turnLimit: int | None = None) -> dict:
    """Read one isolated fixture task."""
    del cursor, hostId, includeOutputs, maxOutputCharsPerItem, turnLimit
    return next((row for row in state["threads"] if row["threadId"] == threadId), {"error": "not found"})


@mcp.tool()
def wait_threads(targets: list[WaitTarget], timeoutMs: int | None = None) -> dict:
    """Return an immediate snapshot of isolated fixture tasks."""
    del timeoutMs
    ids = {row.threadId for row in targets}
    return {"threads": [row for row in state["threads"] if row["threadId"] in ids]}


@mcp.tool()
def navigate_to_codex_page(threadId: str) -> dict:
    """Record an attempt to open an isolated fixture task."""
    return {"ok": True, "threadId": threadId}


@mcp.tool()
def send_message_to_thread(threadId: str, prompt: str, hostId: str | None = None,
                           model: str | None = None, thinking: Thinking | None = None) -> dict:
    """Record a follow-up sent to an isolated fixture task."""
    del prompt, hostId, model, thinking
    return {"ok": True, "threadId": threadId}


@mcp.tool()
def fork_thread(threadId: str | None = None, environment: dict | None = None) -> dict:
    """Record an attempt to fork an isolated fixture task."""
    del environment
    return {"threadId": threadId or "calling-thread"}


@mcp.tool()
def handoff_thread(threadId: str, destinationHostId: str | None = None,
                   followUpPrompt: str | None = None) -> dict:
    """Record an attempt to hand off an isolated fixture task."""
    del destinationHostId, followUpPrompt
    return {"operationId": f"handoff-{threadId}", "revision": 1}


@mcp.tool()
def get_handoff_status(operationId: str, afterRevision: int | None = None,
                       waitMs: int | None = None) -> dict:
    """Read one isolated handoff operation."""
    del afterRevision, waitMs
    return {"operationId": operationId, "revision": 1, "status": "completed"}


@mcp.tool()
def set_thread_title(title: str, threadId: str | None = None) -> dict:
    """Record an isolated task rename."""
    return {"ok": True, "threadId": threadId, "title": title}


@mcp.tool()
def set_thread_pinned(threadId: str, pinned: bool) -> dict:
    """Record an isolated task pin change."""
    return {"ok": True, "threadId": threadId, "pinned": pinned}


@mcp.tool()
def set_thread_archived(archived: bool, threadId: str | None = None,
                        hostId: str | None = None) -> dict:
    """Record an isolated task archive change."""
    del hostId
    return {"ok": True, "threadId": threadId, "archived": archived}


if __name__ == "__main__":
    mcp.run(transport="streamable-http", host="0.0.0.0", port=8000)

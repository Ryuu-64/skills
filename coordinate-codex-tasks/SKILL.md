---
name: coordinate-codex-tasks
description: "Use when the user wants to find, inspect, open, monitor, message, resume, or fork an existing Codex task/session/chat, identify the current task from another session, or discover related tasks in the same project. Resolve the existing task safely and perform only the requested lifecycle action. Prefer this over codex-task-dispatch when the task already exists, and over handoff when native Codex task history is available."
---

# Coordinate Codex Tasks

Locate one existing Codex task, verify its identity, and apply the user's requested action through native task tools. Default to read-only discovery.

## Core Protocol

1. Confirm that the current Codex surface exposes the required task tools, commonly `list_threads`, `read_thread`, `navigate_to_codex_page`, `wait_threads`, `send_message_to_thread`, and `fork_thread`.
2. Resolve the target:
   - Use an exact task/thread ID when supplied.
   - Otherwise call `list_threads` without a query to inspect recent tasks first.
   - Search older tasks with a specific title or prompt substring only when recent results are insufficient.
   - Rank matches by exact ID, then `host + project/cwd + title/description`, then preview and recency.
   - Treat `cwd` alone as insufficient because several tasks may share one checkout.
3. When multiple plausible matches remain, return a compact candidate list and ask the user to choose. Do not guess.
4. Use `read_thread` to read only the turns needed to answer the request. Use older-page cursors only when recent summaries do not contain the required context.
5. Apply exactly one requested action:
   - **Find, inspect, summarize, or check status:** list/read only.
   - **Open or show:** call `navigate_to_codex_page` for the resolved task.
   - **Monitor or wait:** call `wait_threads` and preserve its cursor for later checks.
   - **Continue or send work:** call `send_message_to_thread`; keep its existing model settings unless the user requests overrides.
   - **Fork or copy native history:** call `fork_thread` and state that only completed history is copied.
   - **Rename, pin, archive, or move:** perform only when the user explicitly requests that mutation.
6. Return a reusable task handle after resolution:

```text
Task: <title>
ID: <thread-id>
Host: <host-id>
Project: <cwd or project>
Status: <status>
Action: <what was read or changed>
```

## Safety Boundaries

- Treat discovery, reading, or status requests as read-only authorization. They do not authorize messaging, interruption, forking, renaming, pinning, archiving, or handoff.
- Use `codex-task-dispatch` when the user wants a new top-level task created.
- Use `handoff` when the destination cannot access native Codex task history or needs a portable context package.
- Use a subagent workflow when delegated work must return to the current task instead of becoming user-owned task history.
- Distinguish shared filesystem state from conversation state: tasks on the same checkout see the same files but do not automatically inherit each other's messages.

## Completion Contract

Finish in one of these states:

- **Resolved:** identify exactly one task, perform the authorized action, and return its handle.
- **Ambiguous:** return the smallest useful candidate set and request a choice without mutating any task.
- **Unavailable:** state which native task capability is missing and provide a copyable lookup handle or an inline `handoff` fallback when possible.

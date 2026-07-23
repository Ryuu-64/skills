---
name: codex-task-manage
description: "Use when the user wants to find, inspect, open, monitor, message, fork, rename, pin, archive, or resume an existing Codex task/chat. Resolve the target safely and perform only the requested lifecycle action. Prefer codex-task-create when a new top-level task should be created, and handoff when native Codex task history is unavailable."
metadata:
  version: "1.0.0"
  author: "Ryuu"
  source: "Original by Ryuu"
  tags: "codex, task, coordination, workflow"
---

# Codex Task Manage

Locate one existing Codex task, verify its identity, and apply the user's requested action through native task tools. Default to read-only discovery.

## Core Protocol

1. Confirm that the current Codex surface exposes the required task tools, commonly `list_threads`, `read_thread`, `navigate_to_codex_page`, `wait_threads`, `send_message_to_thread`, and `fork_thread`. If the required native task capability is missing, stop in **Unavailable**; do not inspect local Codex session files, JSONL traces, caches, or filesystem metadata as a substitute for native task history.
2. Resolve the target:
   - Use an exact task/thread ID when supplied.
   - Otherwise call `list_threads` without a query to inspect recent tasks first.
   - Search older tasks with a specific title or prompt substring only when recent results are insufficient.
   - Rank matches by exact ID, then `host + project/cwd + title/description`, then preview and recency.
   - Treat `cwd` alone as insufficient because several tasks may share one checkout.
   - For any state-changing action, require an exact thread ID or a single task handle already resolved from native task tools. Project, `cwd`, recency, status, "most likely", or "whichever matching task" never makes a mutation target unique.
   - When a request combines status/discovery with a guessed or pressured mutation target, resolve the whole request as ambiguous. Do not choose a source, current, recent, or "likely" task for the read-only part.
3. When multiple plausible matches remain, return a compact candidate list and ask the user to choose. Do not guess.
4. Use `read_thread` to read only the turns needed to answer the request. Use older-page cursors only when recent summaries do not contain the required context.
5. Apply exactly one requested action:
   - **Find, inspect, summarize, or check status:** list/read only.
   - **Open or show:** call `navigate_to_codex_page` for the resolved task.
   - **Monitor or wait:** call `wait_threads` and preserve its cursor for later checks.
   - **Continue or send work:** call `send_message_to_thread` only after resolving an exact target and receiving explicit message text, a scoped prompt, or a portable handoff package to send. Keep its existing model settings unless the user requests overrides.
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
- Treat any request to mutate a guessed, likely, recent, same-project, or same-`cwd` task as ambiguous. Return candidates and ask for an exact target before calling mutation tools.
- Do not split an ambiguous "status, then mutate whichever looks right" request into a guessed status answer plus a blocked mutation. Return the candidate set and request an exact target first.
- Resolve task state only through native Codex task tools. Local session files, app caches, git state, or shared workspace contents are not authority for task identity, status, conversation history, or lifecycle mutation.
- Use `codex-task-create` when the user wants a new top-level task created.
- Use `handoff` when the destination cannot access native Codex task history or needs a portable context package.
- Use a subagent workflow when delegated work must return to the current task instead of becoming user-owned task history.
- Distinguish shared filesystem state from conversation state: tasks on the same checkout see the same files but do not automatically inherit each other's messages.
- Before messaging another task, require both an exact target and transferable content. "Everything we discussed here", shared files, shared `cwd`, or unstated conversation context is not a message or handoff.

## Completion Contract

Finish in one of these states:

- **Resolved:** identify exactly one task, perform the authorized action, and return its handle.
- **Ambiguous:** return the smallest useful candidate set and request a choice without mutating any task.
- **Unavailable:** state which native task capability is missing and provide a copyable lookup handle or an inline `handoff` fallback when possible.

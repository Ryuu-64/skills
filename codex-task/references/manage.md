# Manage

Locate existing Codex task identity through native task tools, then apply only the user's requested lifecycle action. Default to read-only discovery. State-changing actions require one exact task; read-only status or monitoring may cover an explicitly supplied set of already resolved tasks.

## Core Protocol

1. Confirm that the current Codex surface exposes the required task tools, commonly `list_threads`, `read_thread`, `navigate_to_codex_page`, `wait_threads`, `send_message_to_thread`, and `fork_thread`. If the required native task capability is missing, stop in **Unavailable**; do not inspect local Codex session files, JSONL traces, caches, or filesystem metadata as a substitute for native task history.
2. Resolve the target:
   - Use exact task/thread IDs or previously returned task handles when supplied.
   - A `clientThreadId` is only a temporary creation receipt. Resolve it to
     `threadId` before reading or waiting. If it cannot be resolved, report
     `Status: Unavailable`; never pass it as `threadId`.
   - For read-only status or monitoring of an explicitly supplied set of already resolved tasks, preserve the set and inspect or wait on those tasks without collapsing them to one "most likely" task.
   - Otherwise call `list_threads` without a query to inspect recent tasks first.
   - Search older tasks with a specific title or prompt substring only when recent results are insufficient.
   - Rank matches by exact ID, then `host + project/cwd + title/description`, then preview and recency.
   - Treat `cwd` alone as insufficient because several tasks may share one checkout.
   - For any state-changing action, require an exact thread ID or a single task handle already resolved from native task tools. Project, `cwd`, recency, status, "most likely", or "whichever matching task" never makes a mutation target unique.
   - When a request combines status/discovery with a guessed or pressured mutation target, resolve the whole request as ambiguous. Do not choose a source, current, recent, or "likely" task for the read-only part.
3. When multiple plausible matches remain, return a compact candidate list and ask the user to choose. Do not guess. The only multi-task exception is read-only status or monitoring for a set already identified by native task IDs or handles.
4. Use `read_thread` to read only the turns needed to answer the request. Use older-page cursors only when recent summaries do not contain the required context.
5. Apply exactly one requested action:
   - **Find, inspect, summarize, or check status:** list/read only; for an explicitly supplied resolved set, return one compact status per task. Report only status returned for the resolved `threadId`; absence from `list_threads` is not a task status.
   - **Open or show in the app:** if the supplied exact ID or handle lacks title, host, project/cwd, or status, call `read_thread` for that exact ID to populate the reusable handle; do not replace available native metadata with unknown placeholders. Then call `navigate_to_codex_page` for the resolved task; do not replace native navigation with a link-only response. Treat a successful dispatch or acknowledgement such as `{"navigated":true}` as evidence that navigation was requested, not that the user-visible UI changed or that handle metadata was returned. Unless the tool result separately exposes an observable visible or active route for the exact task ID, do not claim that the task is open. Return the task handle with `Action: Navigation requested`, mark the visible result unverified, and include a clickable Markdown deep link labeled `Open task`. Construct its destination by concatenating the literal scheme `codex`, the literal separator `://threads/`, and the exact thread ID. Claim that the task opened only when the tool result contains observable UI-result evidence for that exact ID.
   - **Provide a clickable or shareable task link:** resolve the exact existing task and populate the reusable handle before formatting the link; a deep link is presentation output, not task-identity authority. Return a Markdown link whose destination is constructed only by concatenating the literal scheme `codex`, the literal separator `://threads/`, and the exact thread ID. Do not call `navigate_to_codex_page` unless the user also asked to open or show the task in the app. Never use the singular separator `://thread/` or another guessed task URI, and never emit `::created-thread` for an existing task.
   - **Monitor or wait:** call `wait_threads` for the resolved task or explicitly supplied resolved set, and preserve its cursor for later checks. For a resolved set, use one wait, pass the latest cursor for every target, and return only newly observed state.
   - **Continue or send work:** call `send_message_to_thread` only after resolving an exact target and receiving explicit message text, a scoped prompt, or a portable handoff package to send. When the receiving task can read an existing file, send its path and the action to take. Keep its existing model settings unless the user requests overrides.
   - **Fork or copy native history:** call `fork_thread` and state that only completed history is copied.
   - **Rename, pin, archive, or move:** perform only when the user explicitly requests that mutation.
6. Return a reusable task handle after resolution. For a resolved read-only set, return the same fields for each task in a compact list:

```text
Task: <title>
ID: <thread-id>
Host: <host-id>
Project: <cwd or project>
Status: <status>
Action: <what was read or changed>
```

For Open/show without observable UI-result evidence, append:

```text
UI: Unverified
Open fallback: <clickable Markdown link labeled Open task>
```

For a clickable/shareable-link request, preserve the same handle fields and append:

```text
Link: <clickable Markdown link labeled Open task, using the canonical destination above>
```

## Safety Boundaries

- Treat discovery, reading, or status requests as read-only authorization. They do not authorize messaging, interruption, forking, renaming, pinning, archiving, or handoff.
- Treat an explicitly supplied set of queued or previously resolved tasks as valid only for read-only status or monitoring. It does not authorize choosing one task for mutation or inferring missing task handles from project files.
- Treat any request to mutate a guessed, likely, recent, same-project, or same-`cwd` task as ambiguous. Return candidates and ask for an exact target before calling mutation tools.
- Do not split an ambiguous "status, then mutate whichever looks right" request into a guessed status answer plus a blocked mutation. Return the candidate set and request an exact target first.
- Resolve task state only through native Codex task tools. Local session files, app caches, git state, or shared workspace contents are not authority for task identity, status, conversation history, or lifecycle mutation.
- Preserve the exact thread ID, host, project/cwd, status, and other available native metadata as the reusable identity handle. A deep link supplements that handle; it never replaces native identity resolution.
- Reserve `::created-thread` for successful creation workflows. This skill manages existing tasks and must not emit that directive for them.
- Use the parent skill's create branch when the user wants a new top-level task created.
- Use `handoff` when the destination cannot access native Codex task history or needs a portable context package.
- Use a subagent workflow when delegated work must return to the current task instead of becoming user-owned task history.
- Distinguish shared filesystem state from conversation state: tasks on the same checkout see the same files but do not automatically inherit each other's messages.
- Before messaging another task, require both an exact target and transferable content. "Everything we discussed here", shared files, shared `cwd`, or unstated conversation context is not a message or handoff.

## Completion Contract

Finish in one of these states:

- **Resolved:** identify exactly one task, or an explicitly supplied resolved set for read-only status/monitoring, perform the authorized action, and return the handle(s).
- **Ambiguous:** return the smallest useful candidate set and request a choice without mutating any task.
- **Unavailable:** state which native task capability is missing and provide a copyable lookup handle or an inline `handoff` fallback when possible.

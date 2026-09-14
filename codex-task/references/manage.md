# Manage tasks

Locate the requested tasks, then perform the requested lifecycle action.

## Resolve the requested tasks

1. Use supplied formal IDs and host handles directly. For recovery of a prior
   dispatch, use the saved routing fields from its
   [Dispatch record](dispatch-record.md). Preserve an explicitly supplied set for
   read-only status or monitoring instead of choosing one member.
2. Without a formal ID, follow a native creation-status or receipt-resolution
   operation if one is exposed. Otherwise inspect `list_threads` once for the
   requested title and project. Use only parameters exposed by that tool: a
   recent-list window does not imply that older tasks are absent.
3. If the target is missing from that window and the original coordinator is
   identified, read it with `read_thread`, including available creation outputs.
   Follow its history cursors to locate the requested dispatch's formal ID. Use an
   activity field such as `agentThreadId` only when actually returned. Stop when
   the requested IDs are recovered, no next page remains, or the tool cannot
   return history content. Limit this recovery to the requested work items.
4. If still unresolved, use title search, task-list pagination, or archived-task
   listing only through a currently exposed native operation. Do not pass a
   history cursor to `list_threads` or invent a search parameter. Rechecking an
   unchanged recent window is not another recovery path.
5. After those native paths are exhausted, a local Codex state file is an
   authorized fallback only when the saved dispatch has an exact
   `clientThreadId` and the user explicitly permits reading local Codex task
   state. On Codex Desktop for Windows, search only that complete receipt in
   `%USERPROFILE%\.codex\.codex-global-state.json`. When the persisted mapping
   associates it with a
   `thread-client-id-v1:local%3A<formal-thread-id>` entry, decode the formal ID
   and treat it as a candidate. Do not enumerate unrelated task records or use
   this file as evidence of current task state.
6. Read each candidate by its formal `threadId` and available `hostId`. For a
   created or recovered candidate, compare its project and task content with
   the requested work. A title, shared `cwd`, recency, or status alone does not
   identify the task. Missing content leaves that match unverified; it does not
   prevent reporting metadata for an exact ID supplied by the user.
7. Return **Ambiguous** with the candidate differences if more than one task
   fits. A request to "read the likely one, then modify it" remains ambiguous
   as a whole. Each state-changing action needs one resolved exact target.
8. Return **Unavailable** if identity or the requested native operation remains
   inaccessible. For missing identities, list the work item, title, project,
   and receipt already known, and request the missing original task links
   together in the current conversation. State whether the gap was an absent
   list entry, exhausted history, empty history content, or a missing operation.

When creating a task or explicitly recovering a dispatch, update its record
with the native evidence and resulting creation state. An ordinary read-only
status request leaves that record unchanged.

## Perform the requested action

- **Find, inspect, summarize, or check status:** use native reads and report the
  returned status for each resolved task. Read only the history needed for the
  question.
- **Open in the app:** populate the task handle below, then call
  `navigate_to_codex_page`. An acknowledgement such as `{"navigated":true}`
  establishes that navigation was requested. Claim the task opened only if the
  tool also returns an observable visible route for that exact task; otherwise
  report `Action: Navigation requested` and `UI: Unverified`.
- **Provide a task link:** populate the handle and format its link as specified
  below. A link-only request does not call the navigation tool.
- **Monitor or wait:** use `wait_threads` for the resolved task or supplied set,
  preserving each returned cursor as `afterCursor` for the next wait. Report
  newly observed state.
- **Continue or send work:** call `send_message_to_thread` with the supplied
  message, scoped prompt, or portable handoff. If the receiver can read an
  existing file, send its path and the requested action. Shared files or a
  shared `cwd` do not transfer conversation history; "everything we discussed"
  is not a transferable message. Keep current model settings unless changed
  by the user.
- **Fork:** use `fork_thread`; only completed conversation history is copied.
- **Rename, pin, archive, move, or hand off:** use the corresponding native tool
  for the resolved target and report the actual returned action result.

## Return the task handle

For each resolved task, preserve available native metadata:

```text
Task: <native title>
ID: <thread-id>
Host: <host-id>
Project: <cwd or project>
Status: <native status>
Action: <what was read or changed>
```

For navigation or a requested task link, append a Markdown link whose destination
is `codex://threads/<formal-thread-id>`. Use `Open task` or a known role-specific
label. The link presents the resolved handle; it does not establish identity.
Existing-task actions do not emit the created-task UI directive.

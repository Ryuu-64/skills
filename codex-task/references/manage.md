# Manage tasks

Locate the requested tasks, then perform the requested lifecycle action.

## Resolve the requested tasks

If native task lookup cannot find the target conversation, search
`$CODEX_HOME/.codex-global-state.json`. Before changing a task, resolve one exact
target; if multiple candidates remain, ask the user to choose.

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

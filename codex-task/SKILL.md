---
name: codex-task
description: "Use when the user explicitly asks to create or manage user-visible Codex tasks. Resolve the exact task and perform only the requested lifecycle action."
metadata:
  version: "1.1.1"
  author: "Ryuu"
  source: "Original by Ryuu"
  tags: "codex, task, creation, lifecycle, coordination"
---

# Codex Task

Create or manage user-visible Codex tasks through native task tools.

## Route by action

For each requested action, read the references whose conditions apply:

| Condition | Read |
| --- | --- |
| The user explicitly requests a new top-level task | [Create tasks](references/create.md) |
| Operating on an existing task or confirming a newly created task | [Manage tasks](references/manage.md) |
| Creating a task or recovering a previous dispatch | [Dispatch record](references/dispatch-record.md) |

For mixed requests, perform the requested actions in the user's stated order.

- Use `goal-framer` only when a new task is too ambiguous to scope safely or
  the user explicitly requests a goal contract.
- Use `handoff` only for genuine continuation context that native history
  cannot supply. Use a current-session subagent when the result should return
  to the invoking task.

## Scope and authority

- Native task tools establish task identity, current state, and action results.
  The dispatch record preserves their receipts; it does not replace a current
  native read. Do not recover identity from private Codex session files, caches,
  JSONL traces, Git state, or UI automation.
- A creation request includes saving its receipt and read-only identity
  confirmation. Other lifecycle actions require the user's requested scope;
  finding a task does not authorize changing it.
- A missing task tool ends the affected operation with the evidence gap. Do not
  install tools, build an API bridge, or create a task or Issue to repair it.

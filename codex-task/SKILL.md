---
name: codex-task
description: "Use when the user explicitly asks to create or manage user-visible Codex tasks. Resolve the exact task and perform only the requested lifecycle action."
metadata:
  version: "1.0.0"
  author: "Ryuu"
  source: "Original by Ryuu"
  tags: "codex, task, creation, lifecycle, coordination"
---

# Codex Task

Create or manage user-visible Codex tasks through native task tools. This skill
owns task identity, creation, and lifecycle actions; it does not redefine goals,
turn every bootstrap into a handoff, or replace current-session subagents.

## Route by action

1. If the user explicitly asks to create a new top-level task, read
   [Create](references/create.md).
2. If the request targets one or more existing tasks, read
   [Manage](references/manage.md).
3. For a mixed request, apply both references in the user's stated order. Task
   creation does not authorize later lifecycle actions, and discovery does not
   authorize mutation.
4. Use `goal-framer` only when a new task is too ambiguous to scope safely or
   the user explicitly requests a goal contract.
5. Use `handoff` only for genuine continuation context that native history
   cannot supply. Use a current-session subagent when the result should return
   to the invoking task.

## Shared safety

- Use native task tools as the authority for identity, state, and receipts. Do
  not inspect local session files, caches, JSONL traces, or filesystem metadata
  as substitutes.
- Require explicit creation intent before creating a task.
- Require an exact task ID or previously resolved exact handle before any
  state-changing existing-task action.
- Perform only the requested action. Do not infer permission to wait, message,
  fork, rename, pin, archive, or create additional tasks.
- Never claim creation or mutation unless the native tool returned evidence for
  that exact action.

## References

- [Create](references/create.md)
- [Manage](references/manage.md)

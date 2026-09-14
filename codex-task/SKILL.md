---
name: codex-task
description: "Use when Codex needs to create or manage a user-visible task, whether the user asks directly or the current workflow requires it."
metadata:
  version: "1.1.2"
  author: "Ryuu"
  source: "Original by Ryuu"
  tags: "codex, task, creation, lifecycle, coordination"
---

# Codex Task

## Create a task

Create the task in the saved project by default. Use a worktree only when the user or the current workflow specifies one.

## Manage a task

If native task lookup cannot find the target conversation, search
`$CODEX_HOME/.codex-global-state.json`.

Format an existing task link as `codex://threads/<thread-id>`.

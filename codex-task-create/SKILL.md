---
name: codex-task-create
description: "Use only when the user explicitly asks to create a new user-visible Codex task/chat. Create it from a scoped handoff package and return its entry. Prefer codex-task-manage for existing tasks, handoff for portable context without task creation, and subagent-driven-development when work should return to the current session."
metadata:
  version: "1.0.0"
  author: "Ryuu"
  source: "Original by Ryuu"
  tags: "codex, task, handoff, workflow"
---

# Codex Task Create

Create one separate top-level Codex task that the user can open and continue directly. Treat the user's explicit request as authorization; do not ask for redundant confirmation.

## Core Protocol

1. Confirm the current Codex surface exposes a task-creation tool such as `create_thread`. If it does not, apply `handoff` in inline mode, return a copyable initial prompt, and state that no task was created.
2. Apply the installed `handoff` skill in inline mode. Preserve the goal, completion criteria, current state, constraints, references, next action, relevant skills, and unverified risks. Do not forward the raw transcript.
3. Choose the narrowest valid target:
   - Use a verified project target only when the work depends on that repository or its files; resolve it through the available project-discovery tool.
   - Use a projectless target for general research, writing, or other work without repository dependencies.
   - Use the saved project's local environment by default. Create a worktree only when the user asks for isolation or a worktree.
4. Create the task with the inline handoff package as its initial prompt. Preserve the user's configured model and reasoning defaults unless they explicitly request overrides.
5. Return the created task entry immediately so the user can continue there. Do not wait for, read, steer, or archive the new task unless the user also asks for that lifecycle action.

## Boundaries

- Continue an existing formal task with the thread messaging/resume capability instead of this skill.
- Fork a task only when the user wants completed conversation history copied into a branch.
- Delegate work whose result should return to the current task through a subagent workflow.
- Use automation or a heartbeat for scheduled or later follow-up work.
- Never report a task as created unless the creation tool returned a task or thread identifier.

## Completion Contract

Finish in exactly one state:

- **Created**: the formal task exists, received the initial prompt, and its entry is returned to the user.
- **Not created**: a reusable inline prompt is returned with the missing-capability or creation error stated clearly.

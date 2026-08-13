# Codex Host Adapter

## Continuous Delivery Goal

After explicit Delivery Partner activation, call `get_goal` before starting
Delivery. Reuse an active continuous Delivery Goal. If none exists, call
`create_goal` with the accepted delivery target as its objective.

Delivery Partner MUST NOT create or update a Codex Plan for Delivery work.
Delivery tasks are live and do not necessarily proceed according to a plan.

## Work Dispatch

Delivery Partner MAY dispatch work through subagents or independent Codex
conversations.

Delivery Partner MAY create independent Codex conversations when additional
workers are needed beyond the available subagents.

## User-Facing Task Links

Whenever content in an exact Codex user-visible task requires user action, put
a clickable Markdown deep link next to the task identity. Build the destination
only as `codex://threads/<exact-thread-id>`. Use a role-specific label when
known, for example `[Open Implementer task]`, `[Open Reviewer task]`, or
`[Open Research task]`.

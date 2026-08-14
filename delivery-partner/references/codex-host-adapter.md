# Codex Host Adapter

## Continuous Delivery Goal

After Delivery Partner is explicitly activated, the coordinator conversation
calls `get_goal`. It reuses the active Delivery Goal or, if none exists, creates
one for the accepted delivery target.

Delivery Partner MUST NOT create or update a Codex Plan for Delivery work.
Delivery tasks are live and do not necessarily proceed according to a plan.

## Work Dispatch

Delivery Partner MAY dispatch work through subagents or independent Codex
conversations.

Evaluate subagent availability and independent Codex task availability
separately.

Delivery Partner MAY create independent Codex conversations when additional
workers are needed beyond the available subagents.

## User-Facing Task Links

Whenever content in an exact Codex user-visible task requires user action, put
a clickable Markdown deep link next to the task identity. Build the destination
only as `codex://threads/<exact-thread-id>`. Use a role-specific label when
known, for example `[Open Implementer task]`, `[Open Reviewer task]`, or
`[Open Research task]`.

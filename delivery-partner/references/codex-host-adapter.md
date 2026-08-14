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

## Task Monitoring

Monitor resolved Codex tasks in one bounded `wait_threads` call whenever the
target count fits the tool limit. Preserve and reuse every target cursor.

Do not poll tasks individually, reread already delivered turns, or wake on
commentary. Report only a completed, attention-required, failed, or materially
changed state.

## Coordinator Continuation

Keep only active work, exact task handles, current candidates, blockers, and
next actions in the live coordinator state. Remove completed and superseded
history from the working summary.

When repeated context compaction causes state reconstruction, duplicated
reporting, or renewed full-history reads, prepare a compact continuation
checkpoint without the raw transcript.

Create a successor coordinator only when explicit task-creation authority
already exists. Otherwise continue safely in the current task and do not treat
compaction alone as task-creation authority.

The checkpoint contains only the accepted scope, active work and exact
assignees, current candidate identities, blockers, next actions, and
authoritative references.

## User-Facing Task Links

Whenever content in an exact Codex user-visible task requires user action, put
a clickable Markdown deep link next to the task identity. Build the destination
only as `codex://threads/<exact-thread-id>`. Use a role-specific label when
known, for example `[Open Implementer task]`, `[Open Reviewer task]`, or
`[Open Research task]`.

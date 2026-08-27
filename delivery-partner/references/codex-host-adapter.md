# Codex Host Adapter

## Continuous Delivery Goal

After Delivery Partner is explicitly activated, the coordinator conversation
calls `get_goal`. It reuses the active continuous Delivery Goal or, if none
exists, calls `create_goal` with exactly this objective, including its line
breaks and paragraph spacing:

```text
Continuously coordinate discovered repository delivery work through implementation, verification, review, integration, and completion.

Advance independent ready delivery items concurrently when conditions permit.
Keep every delivery item distinct.

This Goal is not scoped to any specific delivery item, Issue, PR, branch, or delivery destination.
Completing an individual delivery item does not complete this Goal.
```

Do not change, summarize, or interpolate the objective. In particular, do not
insert repository names, delivery-item identities, Issue or PR identifiers,
branches, destinations, assignments, ordering, dependencies, or completion
states.

Delivery Partner MUST NOT create or update a Codex Plan for Delivery work.
Delivery tasks are live and do not necessarily proceed according to a plan.

## Work Dispatch

Delivery Partner MUST create one independent user-visible Codex conversation
for every dispatched Implementer, Researcher, and Reviewer assignment. Create
the conversation with Codex's native task-creation capability and keep the exact
task ID returned by Codex.

## Task Monitoring

When monitoring multiple Codex tasks, include them in the same `wait_threads`
call and pass each task's latest cursor. Report only a completed,
attention-required, failed, or materially changed state.

## Coordinator Continuation

Keep only active work, exact task handles, current candidates, blockers, and
next actions in the live coordinator state. Remove completed and superseded
history from the working summary.

The checkpoint contains only active work and exact assignees, recorded work-item
authority, current candidate identities, blockers, next actions, and
authoritative references.

## User-Facing Task Links

Whenever content in an exact Codex user-visible task requires user action, put
a clickable Markdown deep link next to the task identity. Build the destination
only as `codex://threads/<exact-thread-id>`. Use a role-specific label when
known, for example `[Open Implementer task]`, `[Open Reviewer task]`, or
`[Open Research task]`.

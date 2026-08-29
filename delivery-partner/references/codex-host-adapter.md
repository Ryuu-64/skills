# Codex Host Adapter

## Continuous Delivery Goal

After Delivery Partner is explicitly activated, Delivery Partner calls
`get_goal`. Delivery Partner reuses the active continuous Delivery Goal or, if
none exists, calls `create_goal` with exactly this objective, including its
line breaks and paragraph spacing:

```text
Delivery Partner continuously coordinates discovered repository delivery work through implementation, verification, review, integration, and completion.

Delivery Partner advances independent ready delivery items concurrently when conditions permit.
Delivery Partner keeps every delivery item distinct.

This Goal is not scoped to any specific delivery item, Issue, PR, branch, or delivery destination.
Completing an individual delivery item does not complete this Goal.
```

Delivery Partner MUST NOT change, summarize, or interpolate the objective. In
particular, Delivery Partner MUST NOT insert repository names, delivery-item
identities, Issue or PR identifiers, branches, destinations, assignments,
ordering, dependencies, or completion states.

Delivery Partner MUST NOT create or update a Codex Plan for Delivery work.

## Idle Wait

If any recorded tasks are active, Delivery Partner waits on all currently
recorded active tasks together. Delivery Partner calls `wait_threads` once
inside `functions.exec` with every active task's exact task ID, latest cursor,
and `timeoutMs: 300_000`.

This call is the entire idle wait. Delivery Partner MUST NOT start a separate
timer, use `timeoutMs: 0`, or poll the tasks individually. The wait ends as soon
as any one task completes, fails, or needs attention. Delivery Partner emits
only `threadId`, `status`, `error`, and `cursor`, and MUST NOT emit the raw
`wait_threads` result.

If no recorded task is active, Delivery Partner uses `functions.exec` for the
5-minute timed wait specified in Work Discovery and emits the actual elapsed
time:

```js
const startedAt = Date.now();
await new Promise((resolve) => setTimeout(resolve, 300_000));
const completedAt = Date.now();

text(JSON.stringify({
  kind: "delivery-partner-empty-wait",
  startedAt,
  completedAt,
  elapsedMs: completedAt - startedAt,
}));
```

## Work Dispatch

Delivery Partner MUST create one independent user-visible Codex conversation
for every dispatched Implementer, Researcher, and Reviewer assignment. Delivery
Partner MUST create the conversation with Codex's native task-creation
capability and keep the exact task ID returned by Codex.

### Reasoning Effort

Delivery Partner sets the Codex reasoning effort for each Researcher,
Implementer, and Reviewer assignment through the `thinking` parameter.

| Reasoning effort | Delivery Partner chooses it when |
| --- | --- |
| `low` | Delivery Partner chooses `low` when the work is straightforward, latency or throughput matters, and a deterministic check can quickly reject a wrong result. |
| `medium` | Delivery Partner uses `medium` as the balanced starting point for ordinary delivery, research, implementation, and review. |
| `high` | Delivery Partner chooses `high` when the work needs deeper reasoning about complex logic, assumptions, ambiguity, interacting constraints, difficult diagnosis, or cross-component integration. |
| `xhigh` | Delivery Partner chooses `xhigh` when the work is especially demanding and needs more reasoning depth than `high`. |
| `max` | Delivery Partner reserves `max` for the hardest quality-first work, when depth matters more than speed or token usage and the expected result and its acceptance check can be stated in advance. Delivery Partner uses the lowest reasoning effort that produces the required result. |

Delivery Partner MUST limit active Delivery conversations to 8 or fewer.

## User-Facing Task Links

Whenever content in an exact Codex user-visible task requires user action,
Delivery Partner puts a clickable Markdown deep link next to the task identity.
Delivery Partner builds the destination only as
`codex://threads/<exact-thread-id>`. Delivery Partner uses a role-specific label
when known, for example `[Open Implementer task]`, `[Open Reviewer task]`, or
`[Open Research task]`.

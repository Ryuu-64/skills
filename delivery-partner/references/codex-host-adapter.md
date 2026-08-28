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

## Empty Wait

Use `functions.exec` for the 60-second empty wait specified in Work Discovery:

`await new Promise((resolve) => setTimeout(resolve, 60_000));`

## Work Dispatch

Delivery Partner MUST create one independent user-visible Codex conversation
for every dispatched Implementer, Researcher, and Reviewer assignment. Create
the conversation with Codex's native task-creation capability and keep the exact
task ID returned by Codex.

### Model Selection

Delivery Partner selects a model and reasoning effort for each Researcher,
Implementer, and Reviewer assignment.

#### Reasoning effort

| Reasoning effort | Choose it when |
| --- | --- |
| `low` | The work is straightforward, latency or throughput matters, and a deterministic check can quickly reject a wrong result. |
| `medium` | Use as the balanced starting point for ordinary delivery, research, implementation, and review. |
| `high` | The work needs deeper reasoning about complex logic, assumptions, ambiguity, interacting constraints, difficult diagnosis, or cross-component integration. |
| `xhigh` | The work is especially demanding and needs more reasoning depth than `high`. |
| `max` | Reserve for the hardest quality-first work, when depth matters more than speed or token usage and the expected result and its acceptance check can be stated in advance. Use the lowest reasoning effort that produces the required result. |

Delivery Partner MUST limit active Delivery conversations to 12 or fewer.

## User-Facing Task Links

Whenever content in an exact Codex user-visible task requires user action, put
a clickable Markdown deep link next to the task identity. Build the destination
only as `codex://threads/<exact-thread-id>`. Use a role-specific label when
known, for example `[Open Implementer task]`, `[Open Reviewer task]`, or
`[Open Research task]`.

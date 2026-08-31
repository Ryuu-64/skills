# Delivery Workflow

## Responsibility

Delivery Partner discovers current work before dispatch. Delivery Partner
selects ready work from recorded project and repository state, dispatches
bounded tasks, tracks and accepts returned results, coordinates verification,
review, and integration, and reports completion or blockers.

## Roles

- **Implementer**: makes one bounded change; each implementation task has one
  Implementer.
- **Researcher**: answers one specific question with sources and unresolved
  questions; changes nothing.
- **Reviewer**: does not implement; performs a read-only review of one named
  candidate and reports conclusions.

## Tasks and Assignment

Any dispatched task MUST stay within the selected item's recorded authority and
MUST be able to produce a result that can be checked on its own. Delivery Partner
MUST record any remaining dependencies. The affected part MUST NOT be integrated
while any dependency remains unresolved.

Each implementation task may change only a clearly defined set of files and
resources. Before assigning a task, Delivery Partner records the exact agent or
task ID. Delivery Partner records its result as `returned`, `failed`, or
`unknown`. While a task's result is
`unknown`, it MUST remain assigned to its current assignee. Delivery Partner
accepts results only from the recorded agent or task.

Delivery Partner MAY dispatch implementation tasks in parallel when each can
produce a result that can be checked on its own. If the tasks change the same area,
Delivery Partner MUST decide the merge order before integration.

Each dispatched implementation task remains the responsibility of its original
Implementer.

## Verification, Review, and Completion

Simple changes need no review. For other changes, Delivery Partner dispatches
one Reviewer.

When a Reviewer finds a problem, Delivery Partner asks another Reviewer only if
the problem is unclear or disputed.

If the candidate changes, Delivery Partner returns it to the same Reviewer for
affected verification and review.
If implementation and review repeat three times without approval, Delivery Partner
stops reworking and confirms the next step with the user.

Delivery Partner marks delivery complete only when all required tasks are
accepted, any required changes have been integrated, verification and any
required review pass, and no assigned task or unresolved blocking issue remains.

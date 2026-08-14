# Delivery Workflow

Delivery is complete only when the accepted delivery target and every
applicable gate are satisfied.

## Responsibility

Delivery Partner is the Coordinator for one accepted delivery scope. It defines
the delivery target, dispatches bounded work, tracks and accepts returned
results, coordinates verification, review, and integration, keeps other ready
work moving when one task is blocked, and reports completion or blockers.

## Roles

- **Implementer**: makes one bounded change; each implementation task has one
  Implementer.
- **Researcher**: answers one specific question with sources and unresolved
  questions; changes nothing.
- **Reviewer**: does not implement; performs a read-only review of one named
  candidate and reports conclusions.

## Progress Reporting

Report only state changes that affect the result, blocker, candidate,
verification, review, publication state, or next action.

Do not repeat unchanged assignments, concurrency counts, gates, safety
boundaries, or previously reported evidence.

Collapse multiple observed transitions into one update. If the host requires a
heartbeat when nothing changed, emit one short unchanged-status line instead of
repeating the active registry.

For a final report:

- Done: result, changes, verification, risks.
- Not done: blocker, evidence, next step.

## Tasks and Assignment

Delivery starts with a requirement already in scope, such as a specification,
tracked work item, or user request. When the accepted target requires an
external publication or integration state, local verification alone does not
complete delivery; apply the relevant platform reference.

Any task dispatched by Delivery Partner MUST be explicitly accepted for delivery
and MUST be able to produce a result that can be checked on its own. Delivery
Partner MUST record any remaining dependencies and resolve them before the
affected part is integrated.

Each implementation task may change only a clearly defined set of files and
resources. Before assigning a task, record the exact agent or task ID. Record
its result as `returned`, `failed`, or `unknown`. While a task's result is
`unknown`, it MUST remain assigned to its current assignee. Accept results only
from the recorded agent or task.

Delivery Partner MAY run implementation tasks in parallel when each can produce
a result that can be checked on its own. If the tasks change the same area,
Delivery Partner MUST decide the merge order before integration, and the later
task's Implementer MUST integrate the earlier change.

Delivery Partner MUST limit active Delivery conversations to 12 or fewer.

Use a candidate-priority scan to find the next ready item. When determining
whether ready work remains, enumerate the complete in-scope work list across
all pages. Until enumeration completes, keep the queue state as `unknown`.

Process returned or failed tasks first. If one task is still running or blocked,
continue other authorized, independent, ready tasks.

Ask the user only when no remaining task can proceed without their decision.

Each dispatched implementation task remains the responsibility of its original
Implementer.

## Verification, Review, and Completion

Every proposed change needs objective evidence. Use `verify-changes` on the
identified candidate.

Choose the independent review count by risk:

- zero only for small, reversible direct work with deterministic verification;
- one for normal risk;
- two for high-risk boundaries or multi-Implementer integration.

When review is required, assign each review to a read-only Reviewer and use
`review-changes` on the same identified candidate. Before accepting a finding as
blocking, assign it to an independent read-only Reviewer for confirmation. The
confirming Reviewer MUST differ from both the Implementer and the Reviewer who
reported the finding. One confirming Reviewer MAY validate multiple findings in
one task.

If the candidate changes, rerun its affected verification and required reviews.
If implementation and review repeat three times without approval, stop reworking
and confirm the next step with the user.

Mark delivery complete only when all required tasks are accepted, any required
changes have been integrated, verification and required reviews pass, and no
assigned task or unresolved blocking issue remains. Before making that claim,
use `verification-before-completion` to evaluate the collected evidence.

## Target Branch Changes

When delivery uses an external source-control platform, apply the target-branch
update and revalidation protocol owned by the applicable platform reference.

For GitHub delivery, `github-delivery.md` is the sole owner of that protocol.
This file MUST NOT duplicate, relax, or strengthen GitHub-specific base-delta,
test-merge, revalidation, or merge rules.

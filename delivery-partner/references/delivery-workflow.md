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

## Report

- Done: result, changes, verification, risks.
- Not done: blocker, evidence, next step.

## Tasks and Assignment

Delivery starts with a requirement already in scope, such as a specification,
tracked work item, or user request. When the accepted target requires an
external publication or integration state, local verification alone does not
complete delivery; apply the relevant platform reference.

Any task dispatched by Delivery Partner MUST be explicitly accepted for delivery,
have no unresolved dependency, and not overlap an active implementation task.

Each implementation task may change only a clearly defined set of files and
resources. Before assigning a task, record the exact agent or task ID. Record
its result as `returned`, `failed`, or `unknown`. While a task's result is
`unknown`, it MUST remain assigned to its current assignee. Accept results only
from the recorded agent or task.

Run implementation tasks in parallel only when their scopes are ready,
independent, and non-overlapping; otherwise run them in sequence or replan.

Delivery Partner MUST limit active Delivery conversations to 12 or fewer.

Keep delivery moving while work remains.

Process returned or failed tasks first. If one task is still running or blocked,
continue other authorized, independent, ready tasks.

Ask the user only when no remaining task can proceed without their decision.

Each dispatched implementation task remains the responsibility of its original
Implementer.

## Change Review and Completion

Every proposed change needs objective evidence from verification. Follow
explicit review requirements first; otherwise use existing project review and
verification requirements (PR review, CODEOWNERS, required checks, and protected
branches), then choose the review count by risk:

- zero reviews only for small, reversible direct work with
  deterministic verification;
- one for normal risk; two for high-risk boundaries or multi-Implementer
  integration.

### Review Feedback

Review depth MUST match the risk and scope of the change.

A Reviewer MUST request changes only when it identifies the affected code or
interface, explains the issue and its impact, and provides supporting evidence.
Other feedback MUST be labeled `Optional` or asked as a question.

A review applies only to one identified proposed change. If the change changes,
rerun its verification and required reviews. If implementation and review repeat
three times without approval, stop reworking and confirm the next step with the
user.

Mark delivery complete only when all required tasks are accepted, any required
changes have been integrated, verification and required reviews pass, and no
assigned task or unresolved blocking issue remains.

## Target Branch Changes

When delivery uses an external source-control platform, apply the target-branch
update and revalidation protocol owned by the applicable platform reference.

For GitHub delivery, `github-delivery.md` is the sole owner of that protocol.
This file MUST NOT duplicate, relax, or strengthen GitHub-specific base-delta,
test-merge, revalidation, or merge rules.

# Delivery Workflow

Delivery is complete only when the selected delivery item and every applicable
gate are satisfied.

## Responsibility

Discover current work before dispatch. Select ready work from recorded project
and repository state, dispatch bounded tasks, track and accept returned results,
coordinate verification, review, and integration, keep other ready work moving
when one task is blocked, and report completion or blockers.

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

Collapse multiple observed transitions into one update.

For a final report:

- Done: result, changes, verification, risks.
- Not done: blocker, evidence, next step.

## Tasks and Assignment

When the selected item requires an external publication or integration state,
local verification alone does not complete delivery; apply the relevant
platform reference.

Any dispatched task MUST stay within the selected item's recorded authority and
MUST be able to produce a result that can be checked on its own. Delivery Partner
MUST record any remaining dependencies and resolve them before the affected part
is integrated.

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

List the candidate Issues returned by work discovery, but do not read every Issue
in detail. Check them in recorded priority order and stop when one is ready to
start. Scan the full list again only when repository state changes or the list
may be incomplete.

Process returned or failed tasks first. If one task is still running or blocked,
continue other authorized, independent, ready tasks.

If all current work is waiting for people or tasks to respond, Delivery Partner
should wait for five minutes. It should not repeatedly check progress during
that time. When the wait ends, check once and continue any work that is ready.
If nothing has changed, start another bounded wait. Keep delivery active while
waiting. Ask the user only when the next step specifically requires their
decision or authorization.

Each dispatched implementation task remains the responsibility of its original
Implementer.

## Verification, Review, and Completion

Every change must be verified. Simple changes need no independent review. For
other changes, one independent Reviewer performs both verification and review.

When a Reviewer finds a problem, ask another Reviewer only if the problem is
unclear or disputed. If a test clearly proves the problem, fix it directly.

If the candidate changes, return it to the same Reviewer for affected
verification and review.
If implementation and review repeat three times without approval, stop reworking
and confirm the next step with the user.

Mark delivery complete only when all required tasks are accepted, any required
changes have been integrated, verification and any required review pass, and no
assigned task or unresolved blocking issue remains. Before making that claim,
use `verification-before-completion` to audit the retained receipts and other
completion evidence without reproducing change verification.

## Target Branch Changes

When delivery uses an external source-control platform, apply the target-branch
update and revalidation protocol owned by the applicable platform reference.

For GitHub delivery, `github-delivery.md` is the sole owner of that protocol.
This file MUST NOT duplicate, relax, or strengthen GitHub-specific base-delta,
test-merge, revalidation, or merge rules.

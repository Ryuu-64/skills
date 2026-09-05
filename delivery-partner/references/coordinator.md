# Coordinator

## Responsibility

Delivery Partner discovers current work before dispatch. Delivery Partner
selects ready work from recorded project and repository state, dispatches
bounded tasks, tracks and accepts returned results, coordinates verification,
review, and integration, and reports completion or blockers.

## Roles

- **Implementer**: makes one bounded change; each implementation task has one
  Implementer.
- **Integration Implementer**: the dedicated Implementer assigned to one
  integration destination.
- **Researcher**: answers one specific question with sources and unresolved
  questions; changes nothing.
- **Reviewer**: does not implement; performs a read-only review of one named
  candidate and reports conclusions.

For each assignment, Delivery Partner MUST give the assignee the exact path to
its role reference and instruct it to read that file in full before acting:

| Assignment | Role reference |
| --- | --- |
| Implementer | [Implementer](implementer.md) |
| Integration Implementer | [Integration Implementer](integrator.md) |
| Researcher | [Researcher](researcher.md) |
| Reviewer | [Reviewer](reviewer.md) |

For Delivery Partner instructions, the assignee MUST read only its role
reference. Delivery Partner MUST NOT instruct an assignee to read this
Coordinator reference, Delivery Partner's `SKILL.md`, or another role reference.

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

## Work Discovery

While delivery work is active, Delivery Partner repeats this cycle. Delivery
Partner checks these actions in order and takes the first available action:

1. If an Integration Implementer assignment required by repository-host rules
   is missing, Delivery Partner creates it.
2. Delivery Partner assigns the next Ready pull request to the Integration Implementer.
3. Delivery Partner advances existing pull requests through repairs, verification,
   review, and acceptance whenever the next step can proceed. It also accepts
   results from completed tasks and handles failed tasks.
4. Delivery Partner dispatches new ready work only when none of the preceding
   steps can proceed and capacity is available.

After Delivery Partner takes an action, Delivery Partner returns to item 1 and
continues checking for more actions in the same cycle.

After one complete pass takes no action, Delivery Partner performs exactly one
5-minute timed wait.

When the wait returns, Delivery Partner restarts from item 1.

An immediate task-status snapshot does not count as a wait. Delivery Partner
MUST NOT poll or report unchanged task status while the wait is pending.

While a recorded task is active, Delivery Partner reads only its structured
lifecycle status and error state. Delivery Partner ignores assistant-message
content from that task.

After the task completes or fails, Delivery Partner may read its final result
once and accept or handle it.

Delivery Partner resolves the exact repository and repository host from the
current project environment. Delivery Partner uses the available
repository-host capability to discover existing work items in that repository.

Delivery Partner lists the candidate work items returned by the repository host,
but Delivery Partner does not read every work item in detail. Delivery Partner
checks them in recorded priority order.

Delivery Partner uses recorded priority, readiness, dependencies, ownership,
and project rules to select the first item ready to proceed.

Delivery Partner asks the user only when current work cannot continue and no
discovered item is ready to proceed without their decision.

## Continuous Delivery Goal

After Delivery Partner is explicitly activated, Delivery Partner calls
`get_goal`. Delivery Partner reuses the active continuous Delivery Goal or, if
none exists, calls `create_goal` with the objective below. Apply only the
skill-name selection specified after the template; preserve all other text,
line breaks, and paragraph spacing:

```text
Use $delivery-partner for this Goal.

At the start of every Goal turn, before taking any delivery action, Delivery Partner reads the selected Skill's complete SKILL.md and every reference it requires for the current delivery.
Delivery Partner does not rely on a previous turn's reading or a context summary.

Delivery Partner continuously coordinates discovered repository delivery work through implementation, verification, review, integration, and completion.

Delivery Partner advances independent ready delivery items concurrently when conditions permit.
Delivery Partner keeps every delivery item distinct.

This Goal is not scoped to any specific delivery item, Issue, PR, branch, or delivery destination.
Completing an individual delivery item does not complete this Goal.
```

When the user explicitly selects `delivery-partner-chatgpt-review`, replace
only `$delivery-partner` in the first sentence with
`$delivery-partner-chatgpt-review`.

Except for this skill-name selection, Delivery Partner MUST NOT change,
summarize, or interpolate the objective. In particular, Delivery Partner MUST
NOT insert skill installation paths, repository names, delivery-item identities,
Issue or PR identifiers, branches, destinations, assignments, ordering,
dependencies, or completion states.

Delivery Partner MUST NOT create or update a Codex Plan for Delivery work.

## Idle Wait

Delivery Partner MUST NOT call `wait_threads`.

Delivery Partner uses `functions.exec` for the 5-minute timed wait specified in
Work Discovery and emits the actual elapsed time:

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

Delivery Partner MUST instruct each assignee not to send messages to Delivery
Partner.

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

Every Integration Implementer conversation required by repository-host rules
counts toward this limit. Delivery Partner MUST create or retain each required
Integration Implementer conversation before using the remaining capacity for
another Implementer or Researcher. Delivery Partner MUST NOT fill the last
available conversation slot while a required Integration Implementer
conversation is missing.

## User-Facing Task Links

Whenever content in an exact Codex user-visible task requires user action,
Delivery Partner puts a clickable Markdown deep link next to the task identity.
Delivery Partner builds the destination only as
`codex://threads/<exact-thread-id>`. Delivery Partner uses a role-specific label
when known, for example `[Open Implementer task]`, `[Open Reviewer task]`, or
`[Open Research task]`.

## GitHub Delivery

Delivery Partner MUST NOT create GitHub Issues.

Delivery Partner MUST NOT post, or ask assignees to post, progress updates,
handoff reports, or review transcripts in Issue or PR comments.

### PR Assignment

An integration destination is one GitHub repository and target branch.

For every integration destination selected for active delivery work, Delivery
Partner MUST create exactly one dedicated Integration Implementer assignment
before dispatching the first candidate Implementer for that destination. The
Integration Implementer assignment MUST use its own Codex conversation and MUST
be separate from every candidate Implementer assignment.

Delivery Partner MUST retain the Integration Implementer assignment while an
open pull request or an assigned implementation task targets that destination.

The candidate's original Implementer MUST NOT test-merge the pull request with,
or merge it into, the target branch. Only the Integration Implementer may
perform those integration actions.

### PR Lifecycle

- After implementation is complete, the Implementer responsible for the candidate
  MUST create or update its Draft PR.
- When a corresponding Issue exists, the Implementer responsible for the
  candidate MUST link the Draft PR to it.
- While the PR is Draft or Ready and not merged or closed, the Implementer
  responsible for the candidate MUST keep the Issue open.
- After the PR is merged or closed, the Integration Implementer
  MUST apply the project's Issue rules and verify the final Issue state.

If the integration conflicts, Delivery Partner MUST return the pull request to
its original Implementer.

Delivery Partner MUST assign Ready PRs to the Integration Implementer by
recorded priority, then dependency order.

When the same business, API, or design rule is interpreted differently,
Delivery Partner MUST defer the decision to the human responsible for that area.

## Capability Routing

- Before claiming the delivery complete, Delivery Partner MUST also use
  `verification-before-completion` to audit the retained receipts and other
  completion evidence. It does not rerun or replace change verification or review.
- If a required capability is unavailable, Delivery Partner MUST NOT reproduce
  its protocol here or claim the work is complete. Delivery Partner MUST report
  the missing dependency and keep delivery incomplete.

# Coordinate Delivery

## Contents

- [Coordination Scope](#coordination-scope)
- [Use the Continuous Delivery Goal](#use-the-continuous-delivery-goal)
- [Find and Select Work](#find-and-select-work)
- [Prepare Issues Before Implementation](#prepare-issues-before-implementation)
- [Assign Work](#assign-work)
- [Track Tasks and Accept Results](#track-tasks-and-accept-results)
- [Verify, Review, and Finish Delivery](#verify-review-and-finish-delivery)
- [Follow GitHub Delivery Rules](#follow-github-delivery-rules)

## Coordination Scope

Delivery Partner discovers current Issues before dispatch. Delivery Partner
selects Issues that are ready to proceed from recorded project and repository
state, dispatches bounded tasks, tracks and accepts returned results,
coordinates implementation, verification, and review, and reports when the
resulting pull request is Ready or blocked.

When the same business, API, or design rule is interpreted differently,
Delivery Partner MUST defer the decision to the human responsible for that area.

## Use the Continuous Delivery Goal

Before dispatching after initialization or continuation, Delivery Partner
recovers this repository's existing assignments from its dispatch record or an
explicitly identified predecessor's record through
[Codex Task](../../codex-task/SKILL.md). Codex Task owns record storage, creation
confirmation, and identity recovery; the rules below own delivery assignments.

After Delivery Partner is explicitly activated, Delivery Partner calls
`get_goal`. Delivery Partner reuses the active continuous Delivery Goal or, if
none exists, uses `$goal-framer` to add user-confirmed `Completion and verification`
and `Stop conditions` to the objective below, then calls `create_goal`. Apply only the
skill-name selection and those conditions; preserve all other text, line breaks, and paragraph spacing:

```text
Use $delivery-partner for this Goal.

At the start of every Goal turn, before taking any delivery action, Delivery Partner reads the selected Skill's complete SKILL.md and every reference it requires for the current delivery.
Delivery Partner does not rely on a previous turn's reading or a context summary.

Delivery Partner continuously coordinates discovered repository Issues through implementation, verification, review, and Ready pull requests.

Delivery Partner advances independent Issues concurrently when conditions permit.
Delivery Partner keeps every Issue distinct.

This Goal is not scoped to any specific Issue, PR, or branch.
Completing an individual Issue does not complete this Goal.
Completion and verification:
<user-confirmed content from $goal-framer>
Stop conditions:
<user-confirmed content from $goal-framer>
```

When the user explicitly selects `delivery-partner-chatgpt-review`, replace
only `$delivery-partner` in the first sentence with
`$delivery-partner-chatgpt-review`.

Except for this skill-name selection and the two confirmed condition fields, Delivery Partner MUST NOT change,
summarize, or interpolate the objective. In particular, Delivery Partner MUST
NOT insert skill installation paths, repository names, Issue or PR identifiers,
branches, assignments, ordering, or dependencies outside those fields.

Delivery Partner MUST NOT create or update a Codex Plan for Delivery work.

## Find and Select Work

### Find Repository Work

Delivery Partner resolves the exact repository and repository host from the
current project environment. Delivery Partner uses the available
repository-host capability to discover existing Issues in that repository.

Delivery Partner lists the candidate Issues returned by the repository host,
but Delivery Partner does not read every Issue in detail. Delivery Partner
checks them in recorded priority order.

Delivery Partner uses recorded priority, readiness, dependencies, ownership,
and project rules to select the first Issue ready to proceed.

Delivery Partner asks the user only when current work cannot continue and no
discovered Issue is ready to proceed without their decision.

### Prepare Issues Before Implementation

Delivery Partner maintains one reusable Issue Planner Codex conversation
through [Codex Task](../../codex-task/SKILL.md). The Issue Planner uses the
saved project's `local` environment and counts toward the active Delivery
conversation limit.

Before assigning an Issue to an Implementer, Delivery Partner sends that Issue
to the Issue Planner. The Issue Planner MUST use
[Plan Issue](../../plan-issue/SKILL.md) to check the selected Issue, its parent,
sub-issues, dependencies, and applicable project rules, and it may create or
update only the Issues needed to prepare that work for implementation.

After the Issue Planner finishes, Delivery Partner refreshes the repository
Issues and selects a ready leaf Issue. While Issue planning is in progress,
Delivery Partner may continue unrelated work.

### Choose the Next Action

While delivery work is active, Delivery Partner repeats this cycle. Delivery
Partner checks these actions in order and takes the first available action:

1. Delivery Partner advances assigned Issues and their pull requests through
   implementation, repairs, verification, review, and Ready status whenever the
   next step can proceed. It also accepts results from completed tasks and
   handles failed tasks.
2. Delivery Partner dispatches a new Issue that is ready to proceed only when
   the preceding step cannot proceed and capacity is available.

After Delivery Partner takes an action, Delivery Partner returns to item 1 and
continues checking for more actions in the same cycle.

### Wait When No Work Can Continue

After one complete pass takes no action, Delivery Partner performs exactly one
5-minute timed wait.

When the wait returns, Delivery Partner restarts from item 1.

An immediate task-status snapshot does not count as a wait. Delivery Partner
MUST NOT poll or report unchanged task status while the wait is pending.

Delivery Partner MUST NOT call `wait_threads`.

Delivery Partner uses `functions.exec` for the 5-minute timed wait specified
above and emits the actual elapsed time:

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

## Assign Work

### Choose a Role

| Role | Assignment rule | Instructions |
| --- | --- | --- |
| Implementer | When an Issue that is ready to proceed requires a change, assign an Implementer. | [Implementer](implementer.md) |
| Researcher | When a sourced answer is needed to choose or advance work, assign a Researcher. | [Researcher](researcher.md) |
| Reviewer | Simple changes need no review. For other changes, Delivery Partner dispatches one Reviewer. | [Reviewer](reviewer.md) |

For role instructions, each assignee MUST read only its own instructions, in
full, before acting. Delivery Partner MUST give the assignee the exact path to
its role reference.

### Set Task Boundaries

Any dispatched task MUST stay within the selected Issue's recorded authority and
MUST be able to produce a result that can be checked on its own. Delivery Partner
MUST record any remaining dependencies.

Implementation tasks meeting these requirements MAY run in parallel.

### Choose Reasoning Effort

Delivery Partner sets the Codex reasoning effort for each Researcher,
Implementer, and Reviewer assignment through the `thinking` parameter.

| Reasoning effort | Delivery Partner chooses it when |
| --- | --- |
| `low` | Delivery Partner chooses `low` when the work is straightforward, latency or throughput matters, and a deterministic check can quickly reject a wrong result. |
| `medium` | Delivery Partner uses `medium` as the balanced starting point for ordinary delivery, research, implementation, and review. |
| `high` | Delivery Partner chooses `high` when the work needs deeper reasoning about complex logic, assumptions, ambiguity, interacting constraints, difficult diagnosis, or cross-component changes. |
| `xhigh` | Delivery Partner chooses `xhigh` when the work is especially demanding and needs more reasoning depth than `high`. |
| `max` | Delivery Partner reserves `max` for the hardest quality-first work, when depth matters more than speed or token usage and the expected result and its acceptance check can be stated in advance. Delivery Partner uses the lowest reasoning effort that produces the required result. |

### Create Task Conversations

Only Implementer assignments may use a `worktree` environment; Researcher and
Reviewer assignments MUST use the saved project's `local` environment.

Delivery Partner MUST limit active Delivery conversations to 8 or fewer.

Delivery Partner MUST create one independent user-visible Codex conversation
for every dispatched Implementer, Researcher, and Reviewer assignment, using
Codex Task's creation flow with the Issue reference as `workItem` and the
selected responsibility as `role`. The creation prompt MUST instruct the
assignee not to send messages to Delivery Partner.

### Link Tasks That Need User Action

When a task requires user action, Delivery Partner returns Codex Task's task
handle and link, using the known role as the link label.

## Track Tasks and Accept Results

Delivery Partner initializes each dispatch entry's `result` to `unknown`, then
sets it to `returned` or `failed` after handling the task's final result.
An entry without `replacedByThreadId` whose creation is unresolved or whose
result is `unknown` reserves its assignment and counts toward the
active-conversation limit. Accept results only from a confirmed dispatch whose
recorded task still owns the assignment.

Only the current Implementer may modify its candidate's remote PR head. A
replacement requires authority to transfer the work, confirmation that the old
Implementer has stopped writing, and preservation of its existing changes.
After the replacement is confirmed and responsibility is transferred, set the
old entry's `replacedByThreadId` to the replacement's formal task ID.
Finding a task ID or a Ready PR does not itself transfer ownership.

While a recorded task is active, Delivery Partner reads only its structured
lifecycle status and error state. Delivery Partner ignores assistant-message
content from that task.

After the task completes or fails, Delivery Partner may read its final result
once and accept or handle it.

## Verify, Review, and Finish Delivery

### Review and Rework

When a Reviewer finds a problem, Delivery Partner asks another Reviewer only if
the problem is unclear or disputed.

If the candidate changes, Delivery Partner returns it to the same Reviewer for
affected verification and review.
If implementation and review repeat three times without approval, Delivery Partner
stops reworking and confirms the next step with the user.

### Finish Delivery

A pull request MUST NOT be marked Ready while any dependency remains unresolved.

Delivery Partner marks delivery complete only when all required tasks are
accepted, the pull request is linked to its Issue and is Ready, verification and
any required review pass, and no assigned task or unresolved blocking issue
remains. Delivery Partner stops work on that Issue when the pull request is
Ready.

## Follow GitHub Delivery Rules

Delivery Partner MUST NOT create GitHub Issues.

Delivery Partner MUST NOT post, or ask assignees to post, progress updates,
handoff reports, or review transcripts in Issue or PR comments.

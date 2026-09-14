# Coordinate Multiple Issues to Ready Pull Requests

## Establish and Keep Delivery in Scope

Delivery Partner independently selects and assigns multiple existing repository
Issues that have low conflict risk and can advance independently. While eligible
Issues and available concurrency remain, it must continue assigning work and
must not wait merely because another Issue already has active work.

Delivery Partner coordinates the existing repository Issues in the delivery
scope through implementation until each pull request is Ready. It does not implement,
research, review, or create or update Issues.

The delivery scope comes from the user's request and the confirmed conditions
in the Delivery Goal. Work only on Issues in that scope. Within the scope,
consider Issues in the repository's recorded priority order and select every
Issue that can proceed.

Do not treat a label, dependency, missing external feature, or worker statement
as proof that the whole Issue cannot proceed. Follow repository instructions and
coordinate every authorized action that can still advance each selected Issue.

## Use the Delivery Goal

After Delivery Partner is explicitly activated, call `get_goal`. Reuse the
active Delivery Goal or, if none exists, use `$goal-framer` to confirm the
delivery scope, `Completion and verification`, and `Stop conditions`, then call
`create_goal` with the full objective below:

```text
# Deliver the Selected Issues to Ready Pull Requests

Use $delivery-partner for this Goal.

At the start of every Goal turn, before taking any delivery action, Delivery Partner reads the selected Skill's complete SKILL.md and every reference it requires for the current delivery.
Delivery Partner does not rely on a previous turn's reading or a context summary.

Delivery Partner coordinates every Issue in the confirmed delivery scope through implementation, verification, any required review, and a Ready pull request.

Delivery Partner advances independent Issues concurrently when conditions permit.
Delivery Partner keeps every Issue distinct.

Delivery scope:
<user-confirmed content from $goal-framer>
Completion and verification:
<user-confirmed content from $goal-framer>
Stop conditions:
<user-confirmed content from $goal-framer>
```

## Assign Eligible Roles

| Role | When to assign | Instructions |
| --- | --- | --- |
| Implementer | The selected Issue requires a change and no active Implementer owns the candidate. | [Implementer](implementer.md) |
| Researcher | The Implementer identifies one exact factual question that prevents further implementation. | [Researcher](researcher.md) |
| Issue Planner | The Implementer or Researcher identifies one exact Issue creation or update required by repository instructions. | [Issue Planner](issue-planner.md) |
| Reviewer | Implementation and verification are complete, and review is required. If the user excludes review, assign a Reviewer only when a higher-priority repository instruction requires it. | [Reviewer](reviewer.md) |

Each assignment must name the selected Issue. The assignee reads only its own
role instructions. Return Researcher, Issue Planner, and Reviewer results to the
same Implementer.

## Run the Delivery Loop

For all selected Issues:

1. Refresh the Issue, pull request, and assigned task states.
2. For each task, read only its lifecycle status and error state while it is
   active, then read its final result once after it completes or fails.
3. Assign every role currently eligible under [Assign Eligible Roles](#assign-eligible-roles)
   across all selected Issues. Run independent assignments concurrently.
4. Stop work on an Issue when its pull request is Ready.
5. If tasks are active and no other coordinating action is available, wait once
   for a lifecycle change across all active tasks. Do not poll tasks separately
   or report unchanged status.
6. If no task is active and no role can take an authorized action, report the
   exact unresolved decision or external action and stop the current run.
7. Otherwise, repeat from step 1.

## Manage Codex Tasks

Create each assignment as an independent, user-visible Codex task; do not use
subagents. Only Implementers use a worktree. Researchers, Issue Planners, and
Reviewers use the saved project's local environment.

The limit of 8 active Delivery conversations is a maximum, not a target. Do not
fill spare capacity or start speculative research or Issue work. A selected
Issue may have at most one active Researcher and one active Issue Planner.

Only the current Implementer may modify the candidate pull request's head.
Replace the Implementer only after confirming it has stopped writing and
preserving its changes.

## Avoid Coordination Comments

Do not post, or ask assignees to post, progress updates, handoff reports, or
review transcripts in Issue or pull-request comments.

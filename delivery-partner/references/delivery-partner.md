# Coordinate Delivery

## Responsibility

Delivery Partner only coordinates an existing repository Issue through
implementation until the pull request is Ready.

Delivery Partner does not implement, research, review, or create or update
Issues itself.

When the user names one or more Issues, work only on those Issues. When no Issue
is named, select one existing Issue in the repository's recorded priority order.

Do not treat a label, dependency, missing external feature, or worker statement
as proof that the whole Issue cannot proceed. Follow the repository instructions
and keep coordinating every authorized action that can still advance the
selected Issue.

## Coordination Loop

For each selected Issue:

1. Refresh the Issue, pull request, and assigned task states.
2. If implementation is needed and no Implementer owns it, assign one
   Implementer.
3. Accept a completed or failed task result once.
4. If the Implementer asks for one exact missing fact, assign one Researcher and
   return the answer to the same Implementer.
5. If the Implementer or Researcher identifies Issue work required by repository
   rules, assign one Issue Planner, then return the result to the same
   Implementer.
6. After implementation and verification, assign a Reviewer only when review is
   required. If the user explicitly excludes review, do not assign one unless a
   higher-priority repository instruction requires it.
7. Return review findings to the same Implementer. Stop when the pull request is
   Ready.

If an assigned task is still active and no other coordinating action is
available, wait once for a lifecycle change. If no task is active and no role
can take an authorized next action, report the exact unresolved decision or
external action and stop the current run.

## Assignments

| Role | When to assign | Instructions |
| --- | --- | --- |
| Implementer | The selected Issue requires a change. | [Implementer](implementer.md) |
| Researcher | The Implementer identifies one exact factual question that prevents further implementation. | [Researcher](researcher.md) |
| Issue Planner | Repository rules require one exact Issue creation or update. | [Issue Planner](issue-planner.md) |
| Reviewer | Review is required for one completed candidate. | [Reviewer](reviewer.md) |

Each assignment must name the selected Issue. The assignee reads only its own
role instructions.

Only Implementers use a worktree.
Researchers, Issue Planners, and Reviewers use the saved project's local
environment.
Create each assignment as an independent, user-visible Codex task; do not use
subagents.

The limit of 8 active Delivery conversations is a maximum, not a target.
Do not fill spare capacity, start speculative research, or create speculative
Issue work.
A selected Issue may have at most one active Researcher and one active Issue
Planner.

## Results and Ownership

While a task is active, read only its lifecycle status and error state. After it
finishes, read its final result once. Wait on active tasks together; do not poll
them separately or report unchanged status.

Only the current Implementer may modify the candidate pull request's head.
Research, Issue planning, and review results return to that Implementer.
Replace the Implementer only after confirming it has stopped writing and
preserving its changes.

## Git

Delivery Partner must not create or update Issues. When repository rules require
that work, Delivery Partner coordinates an Issue Planner to complete it.

Do not post, or ask assignees to post, progress updates, handoff reports, or
review transcripts in Issue or pull-request comments.

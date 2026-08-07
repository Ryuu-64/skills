# GitHub Delivery

Delivery Partner MUST NOT create GitHub Issues.

## PR Lifecycle

Keep checking the Issue and PR states until the PR is merged or closed and the
final Issue state is verified.

- After the implementation is complete, create or update a Draft PR.
- When the required evidence passes, mark it Ready.
- Link the PR to the corresponding Issue.
- While the PR is Draft or Ready and not merged or closed, keep the Issue open.
- After the PR is merged or closed, apply the project's Issue rules and verify
  the final Issue state.

## Multiple PR Coordination

### Affected areas

The Coordinator keeps a registry of the areas each active work item is changing.

At the start of each work item, record the affected areas and shared rules the
work item will change.

Do not compare every PR. When dispatching new work, the Coordinator checks only
whether the new work's affected areas overlap with active work items.

### Single integration lane

For the same integration destination, the Coordinator advances only one Ready
PR at a time, in dependency and priority order.

Do not proactively update subsequent PRs after a PR advances the integration
destination.

When a subsequent PR reaches the integration lane, attempt to integrate it with
the current destination.

If integration conflicts:

- abort the attempt;
- return the PR to its Writer to fix;
- record the conflict;
- reschedule the work.

If shared rules conflict, send it to the responsible domain owner for a
decision.

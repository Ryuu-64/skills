# GitHub Delivery

Load this reference only when the work uses GitHub PRs or Issues.

Delivery Partner MUST NOT create GitHub Issues.

## PR Lifecycle

The work is complete only after the PR is merged or closed, and the related
Issue is closed. Keep checking the Issue and PR states until the PR is merged
or closed and the final Issue state is verified.

- After the code candidate is complete, create or update a Draft PR.
- When the required evidence passes, mark it Ready.
- Link the PR to the corresponding Issue.
- While the PR is Draft or Ready and not merged or closed, keep the Issue open.
- After the PR is merged or closed, apply the project's Issue rules and verify
  the final Issue state.

## Multiple PR Coordination

### Active claim registry

The Coordinator maintains a registry of what each active work item is changing.

At the start of each work item, declare `integration_claims`: the areas and
public rules the work item will change.

Do not compare every PR. When dispatching new work, the Coordinator checks only
whether its claims collide with claims from active work items.

### Single integration lane

For the same integration destination, the Coordinator advances only one Ready
PR at a time, in dependency and hotspot order.

Do not proactively update subsequent PRs after a PR advances the integration
destination.

When a subsequent PR reaches the integration lane, attempt to integrate it with
the current destination.

If integration conflicts:

- abort the attempt;
- return the PR to its Writer to fix;
- record the conflict; and
- reschedule the work.

If public rules conflict, send it to the responsible domain owner for a
decision.

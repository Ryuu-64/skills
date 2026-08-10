# GitHub Delivery

Delivery Partner MAY operate existing GitHub Issues, but MUST NOT create GitHub
Issues.

## Completion

When the accepted delivery target requires a merged PR or a closed Issue,
local verification alone does not complete delivery. Verify the required PR
and Issue states before reporting completion.

## PR Lifecycle

- After the implementation is complete, create or update a Draft PR.
- When the required evidence passes, mark it Ready.
- When a corresponding Issue exists, MUST link the PR to it.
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

### PRs by Target Branch

Merge only one PR into the same target branch at a time.

Process Ready PRs by dependency and priority. Before merging each PR, test-merge
it with the latest target branch: merge it directly if clean; otherwise return it
to its Implementer to fix and reschedule it.

When the same business, API, or design rule is interpreted differently, let the
human responsible for that area decide.

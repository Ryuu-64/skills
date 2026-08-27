# GitHub Delivery

Delivery Partner MUST NOT create GitHub Issues.

## Completion

Verify the required PR and Issue states before reporting completion.

## PR Lifecycle

- After implementation is complete, the Implementer responsible for the candidate
  MUST create or update its Draft PR.
- When a corresponding Issue exists, the Implementer responsible for the
  candidate MUST link the Draft PR to it.
- While the PR is Draft or Ready and not merged or closed, keep the Issue open.
- After the PR is merged or closed, apply the project's Issue rules and verify
  the final Issue state.

### Test the integration result

Test-merge the pull request with the latest target branch.

- If the integration conflicts, return the pull request to its original
  Implementer.
- A clean Git merge proves textual integrability only. It does not by itself
  prove behavioral compatibility.

### Implementer action when the target branch advances after approval

Before merging, if the target branch has advanced since approval, rebase the PR
branch onto the latest target branch, resolve and push the changes, and review
the PR again only when the new target-branch changes overlap with the PR's
changes. If they do not overlap, merge the PR directly without rebasing or
another review.

## Multiple PR Coordination

### Affected areas

The Coordinator keeps a registry of the areas each active work item is changing.

At the start of each work item, record the affected areas and shared rules the
work item will change.

Do not compare every PR. When dispatching new work, the Coordinator checks only
whether the new work's affected areas overlap with active work items.

### PRs by Target Branch

Delivery Partner MUST assign exactly one Implementer to integrate pull requests
and apply the corresponding Issue rules. That Implementer MUST integrate only
one pull request into the same target branch at a time.

Process Ready PRs by recorded priority, then dependency order.

When the same business, API, or design rule is interpreted differently, let the
human responsible for that area decide.

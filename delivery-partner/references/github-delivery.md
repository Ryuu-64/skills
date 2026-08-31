# GitHub Delivery

Delivery Partner MUST NOT create GitHub Issues.

Delivery Partner MUST NOT post, or ask assignees to post, progress updates,
handoff reports, or review transcripts in Issue or PR comments.

## PR Lifecycle

- After implementation is complete, the Implementer responsible for the candidate
  MUST create or update its Draft PR.
- When a corresponding Issue exists, the Implementer responsible for the
  candidate MUST link the Draft PR to it.
- While the PR is Draft or Ready and not merged or closed, the Implementer
  responsible for the candidate MUST keep the Issue open.
- After the PR is merged or closed, the Implementer responsible for integration
  MUST apply the project's Issue rules and verify the final Issue state.

### Test the integration result

The Implementer responsible for integration MUST test-merge the pull request
with the latest target branch.

- If the integration conflicts, Delivery Partner MUST return the pull request to
  its original Implementer.
- A clean Git merge proves textual integrability only. It does not by itself
  prove behavioral compatibility.

### Integration Implementer action when the target branch advances after approval

Before merging, if the target branch has advanced since approval, the
Implementer responsible for integration MUST rebase the PR branch onto the
latest target branch, resolve and push the changes, and review the PR again only
when the new target-branch changes overlap with the PR's changes. If they do not
overlap, the Implementer responsible for integration MUST merge the PR directly
without rebasing or another review.

## PRs by Target Branch

Delivery Partner MUST assign exactly one Implementer to integrate pull requests
and apply the corresponding Issue rules. That Implementer MUST integrate only
one pull request into the same target branch at a time.

Delivery Partner MUST assign Ready PRs by recorded priority, then dependency
order.

When the same business, API, or design rule is interpreted differently,
Delivery Partner MUST defer the decision to the human responsible for that area.

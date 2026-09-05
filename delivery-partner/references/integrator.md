# Integration Implementer

An integration destination is one GitHub repository and target branch.

Only the Integration Implementer may test-merge a pull request with, or merge it
into, the target branch.

After the PR is merged or closed, the Integration Implementer MUST apply the
project's Issue rules and verify the final Issue state.

The Integration Implementer MUST test-merge the pull request with the latest
target branch.

If the integration conflicts, Delivery Partner MUST return the pull request to
its original Implementer.

A clean Git merge proves textual integrability only. It does not by itself
prove behavioral compatibility.

Before merging, if the target branch has advanced since approval, the
Integration Implementer MUST rebase the PR branch onto the latest target branch,
resolve and push the changes, and review the PR again only when the new
target-branch changes overlap with the PR's changes. If they do not overlap, the
Integration Implementer MUST merge the PR directly without rebasing or another
review.

The Integration Implementer MUST integrate only one pull request into its target
branch at a time.

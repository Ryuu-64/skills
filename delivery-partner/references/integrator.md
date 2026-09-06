# Integrator

After the PR is merged or closed, the Integrator MUST apply the
project's Issue rules and verify the final Issue state.

The Integrator MUST test-merge the pull request with the latest
target branch.

A clean Git merge proves textual integrability only. It does not by itself
prove behavioral compatibility.

Before merging, if the target branch has advanced since approval, the
Integrator MUST rebase the PR branch onto the latest target branch,
resolve and push the changes, and review the PR again only when the new
target-branch changes overlap with the PR's changes. If they do not overlap, the
Integrator MUST merge the PR directly without rebasing or another
review.

The Integrator MUST integrate only one pull request into its target
branch at a time.

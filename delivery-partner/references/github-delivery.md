# GitHub Delivery

Load this reference only when the work uses GitHub PRs or Issues.

Bind the GitHub delivery destination as `local candidate`, `Draft PR`,
`Ready PR`, or `merged`.

- After the code candidate is complete, create or update a Draft PR.
- If a PR check or review fails, return the exact finding to the Writer for
  repair. After the candidate changes, rerun required checks and obtain fresh
  review of that exact candidate.
- When the required evidence passes, mark it Ready.
- Link the PR to the corresponding Issue.
- While the PR is Draft or Ready, keep the Issue open.
- After the PR is merged, apply the project's Issue rules and verify the final
  Issue state.

Use the project's base branch, branch protection, commit shape, and provider
mechanics.

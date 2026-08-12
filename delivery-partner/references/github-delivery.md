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

## Base Delta and Revalidation

Before merging a pull request, fetch the latest target branch and identify the
commits added since the base used for the most recent verification. This range
is the base delta.

Explicit project gates, accepted delivery requirements, branch protection, and
merge-queue requirements take precedence over the general judgment in this
section.

### Test the integration result

Test-merge the pull request with the latest target branch.

- If the integration conflicts, return the pull request to its original
  Implementer.
- If the integration is clean, continue by assessing the base delta.
- A clean Git merge proves textual integrability only. It does not by itself
  prove behavioral compatibility.

### Assess the base delta

Classify a base delta as non-impacting only when all of the following are true:

- the pull request head and reviewer-relevant diff are unchanged;
- the test-merge is clean;
- the base delta does not overlap the work item's affected areas or shared
  rules;
- the base delta does not change a shared interface, generated artifact, or
  data contract used by the candidate;
- the base delta does not change dependencies, build logic, test
  infrastructure, CI, runtime configuration, security boundaries, schemas, or
  migrations that could affect the candidate or its verification evidence;
- new or changed project instructions do not invalidate the candidate,
  verification, or publication method.

When the effect cannot be bounded reliably, classify it as unknown. Do not
infer non-impact merely from the absence of textual conflicts.

### Select verification by impact

When the base delta is non-impacting:

- retain the existing verification and review;
- do not update the pull request branch;
- do not rerun tests or repeat review;
- do not create a replacement pull request;
- merge directly while integration with the latest target branch remains
  clean.

When the base delta may affect the candidate, or its effect is unknown:

- return the candidate to its original Implementer for integration with the
  latest target branch;
- rerun verification proportional to the affected surface;
- repeat only the reviews invalidated by a change in the candidate or its
  compatibility;
- rerun the full suite only when a project gate requires it, the affected
  surface is broad, or the impact cannot be bounded.

If the pull request head or reviewer-relevant diff changes, rerun the affected
verification and required review.

### Published pull requests

Do not create a replacement pull request solely because the target branch
received a non-impacting commit. Create one only when the pull request head must
change and project policy does not permit the published branch to be updated
safely.

### Final pre-merge check

Immediately before merging, fetch the target branch again. If it advanced,
assess only the new base delta. A new non-impacting delta MUST NOT mechanically
trigger a rebuild, full-suite rerun, repeated review, or replacement pull
request.

When strict required checks or a merge queue is enabled, follow the enforced
platform behavior. Successful merge-queue validation against the latest target
branch may replace manual pull request branch updates.

## Multiple PR Coordination

### Affected areas

The Coordinator keeps a registry of the areas each active work item is changing.

At the start of each work item, record the affected areas and shared rules the
work item will change.

Do not compare every PR. When dispatching new work, the Coordinator checks only
whether the new work's affected areas overlap with active work items.

### PRs by Target Branch

Merge only one PR into the same target branch at a time.

Process Ready PRs by dependency and priority. Before merging each PR, apply the
base-delta and revalidation protocol above. Merge a clean, non-impacting result
directly; otherwise return it to its Implementer or follow the platform-enforced
queue or strict-check behavior.

When the same business, API, or design rule is interpreted differently, let the
human responsible for that area decide.

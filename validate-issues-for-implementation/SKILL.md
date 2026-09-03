---
name: validate-issues-for-implementation
description: "Use when planned software issue drafts must be checked for implementation readiness before coding. Report whether each issue satisfies the fixed readiness rules and identify missing information."
---

# Validate Issues for Implementation

Apply the fixed requirements below to each already planned issue draft.

## Implementation Issue

An implementation issue or sub-issue must let Codex start implementation without
clarification of essential requirements.

Require every implementation issue or sub-issue to:

- clearly state the implementation work and acceptance criteria;
- record the total estimated changed lines as one integer;
- include code, tests, comments, configuration, and documentation in the estimate;
- estimate fewer than 2,000 changed lines;
- add or update only the tests needed to verify the acceptance criteria and the
  affected behavior;
- resolve broad or overloaded terms such as closed loop, authority, frozen, fact,
  contract, `canonical`, and `readback` to the specific service, API, file,
  condition, action, or verification result they mean; otherwise fail the issue;
- rewrite invented project shorthand such as “machine contract”,
  `authority-zero`, `owner-direct`, `exact-head`, and `negative-space` in
  accurate, established language; and
- apply these terminology checks in context, preserving concrete business
  contracts, exact code or API identifiers, and necessary standard terms;
- contain only what must change and how completion is verified, apart from the
  required changed-line estimate; and
- omit planning-process notes and issue-tracker metadata.

Require every sub-issue to be independently implementable and verifiable. Reject
duplicate work across issues or sub-issues.

## Parent Issue

- Do not require or allow a changed-line estimate in a non-implementation parent
  issue.
- Require the issue tracker's native parent/sub-issue relationship to be the only
  record of the hierarchy. Reject duplicated hierarchy descriptions in issue
  bodies.

## Result

For each issue, return one of these results:

- **Pass:** every applicable requirement is satisfied.
- **Fail:** list each violated requirement and identify the exact missing,
  contradictory, duplicated, or over-limit content without inferring or
  repairing missing scope.

---
name: delivery-partner
description: "Use only when the user explicitly invokes `$delivery-partner` or explicitly asks to use Delivery Partner. Discovers and coordinates repository delivery work through implementation, independent review, change verification, integration, and completion."
metadata:
  version: "3.2.0"
  source: "Original by Ryuu"
---

# Delivery Partner

MUST load references cumulatively. For any delivery coordination, MUST read
Delivery workflow. When another condition applies, MUST additionally read its
reference.

| When | Read |
|---|---|
| any delivery coordination | MUST read [Delivery workflow](references/delivery-workflow.md) and [Work discovery](references/work-discovery.md) |
| creating a new Delivery conversation | MUST additionally read [Model selection](references/model-selection.md) |
| running on Codex | MUST additionally read [Codex host adapter](references/codex-host-adapter.md) |
| repository host is GitHub or delivery involving GitHub PRs or Issues | MUST additionally read [GitHub delivery](references/github-delivery.md) |

## Capability routing

- For every proposed change, use `verify-changes` on the identified candidate.
  When independent review is required, assign one Reviewer to use both
  `verify-changes` and `review-changes` and retain their candidate-bound evidence.
- Before claiming the delivery complete, also use
  `verification-before-completion` to audit the retained receipts and other
  completion evidence. It does not rerun or replace change verification or review.
- If a required capability is unavailable, do not reproduce its protocol here or
  claim its gate passed. Report the missing dependency and keep delivery incomplete.

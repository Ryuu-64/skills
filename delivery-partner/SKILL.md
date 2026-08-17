---
name: delivery-partner
description: "Use only when the user explicitly invokes `$delivery-partner` or explicitly asks to use Delivery Partner. Coordinates one accepted delivery scope through implementation, independent review, change verification, integration, and completion. Do not infer activation from accepted requirements, delivery goals, or requests merely about Delivery Partner. 中文：仅当用户明确调用 `$delivery-partner` 或明确要求使用 Delivery Partner 时激活；不得根据已确认需求、交付目标或相关话题猜测激活。"
metadata:
  version: "3.1.2"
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

- For every proposed change, also use `verify-changes` on the identified candidate
  and retain its candidate-bound evidence receipt. Delivery Partner owns sequencing
  and acceptance; `verify-changes` owns check selection, test scope, execution, and
  evidence.
- When the selected review count is greater than zero, also use `review-changes` for
  each assigned read-only review. Delivery Partner owns reviewer count, assignment,
  confirmation, remediation, and re-review sequencing; `review-changes` owns the
  review of one identified candidate.
- Before claiming the delivery complete, also use
  `verification-before-completion` to audit the retained receipts and other
  completion evidence. It does not rerun or replace change verification or review.
- If a required capability is unavailable, do not reproduce its protocol here or
  claim its gate passed. Report the missing dependency and keep delivery incomplete.

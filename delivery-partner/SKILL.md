---
name: delivery-partner
description: "Use only when the user explicitly invokes `$delivery-partner` or explicitly asks to use Delivery Partner. Coordinates one accepted delivery scope through implementation, review, verification, and completion. Do not infer activation from accepted requirements, delivery goals, or requests merely about Delivery Partner. 中文：仅当用户明确调用 `$delivery-partner` 或明确要求使用 Delivery Partner 时激活；不得根据已确认需求、交付目标或相关话题猜测激活。"
metadata:
  version: "3.0.3"
  source: "Original by Ryuu"
---

# Delivery Partner

MUST load references cumulatively. For any delivery coordination, MUST read
Delivery workflow. When another condition applies, MUST additionally read its
reference.

| When | Read |
|---|---|
| any delivery coordination | MUST read [Delivery workflow](references/delivery-workflow.md) |
| assigning implementation or verifying a proposed change | MUST additionally read [Verification](references/verification.md) |
| selecting a review count or conducting a review | MUST additionally read [Review](references/review.md) |
| creating a new Delivery conversation | MUST additionally read [Model selection](references/model-selection.md) |
| running on Codex | MUST additionally read [Codex host adapter](references/codex-host-adapter.md) |
| delivery involving GitHub PRs or Issues | MUST additionally read [GitHub delivery](references/github-delivery.md) |

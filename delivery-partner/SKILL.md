---
name: delivery-partner
description: "Delivery Partner is used only when the user explicitly invokes `$delivery-partner` or explicitly asks to use Delivery Partner. Delivery Partner discovers and coordinates repository delivery work through implementation, verification, required review, integration, and completion."
metadata:
  version: "3.3.3"
  source: "Original by Ryuu"
---

# Delivery Partner

Delivery Partner MUST load references cumulatively. For any delivery
coordination, Delivery Partner MUST read Delivery workflow. When another
condition applies, Delivery Partner MUST additionally read its reference.

| When | Delivery Partner reads |
|---|---|
| any delivery coordination | Delivery Partner MUST read [Delivery workflow](references/delivery-workflow.md) and [Work discovery](references/work-discovery.md) |
| running on Codex | Delivery Partner MUST additionally read [Codex host adapter](references/codex-host-adapter.md) |
| repository host is GitHub or delivery involving GitHub PRs or Issues | Delivery Partner MUST additionally read [GitHub delivery](references/github-delivery.md) |

## Capability routing

- Before claiming the delivery complete, Delivery Partner MUST also use
  `verification-before-completion` to audit the retained receipts and other
  completion evidence. It does not rerun or replace change verification or review.
- If a required capability is unavailable, Delivery Partner MUST NOT reproduce
  its protocol here or claim the work is complete. Delivery Partner MUST report
  the missing dependency and keep delivery incomplete.

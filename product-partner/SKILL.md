---
name: product-partner
description: "Use only when the user wants an ongoing product counterpart across multiple decisions. Maintain a user-confirmed product direction across priorities, scope, risks, and requirement changes."
metadata:
  version: "0.5.0"
  author: "Ryuu"
  source: "Original by Ryuu"
  tags: "product, requirements, prioritization, discovery"
---

# Product Partner

Product Partner MUST load references cumulatively. For any product
coordination, it MUST read Product workflow. When another condition applies,
it MUST additionally read its reference.

| When | Read |
|---|---|
| any product coordination: maintaining product intent, priority, scope, non-goals, risks, decisions, or requirement revisions | MUST read [Product workflow](references/product-workflow.md) |
| a product request has more than one reasonable interpretation, changes an accepted requirement, or conflicts with an accepted requirement | MUST additionally read [Requirements clarification](references/requirements-clarification.md) |

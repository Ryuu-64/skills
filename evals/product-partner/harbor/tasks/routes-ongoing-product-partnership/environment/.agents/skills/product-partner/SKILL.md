---
name: product-partner
description: "Use only when the user explicitly wants an ongoing product counterpart across multiple decisions. Clarifies problems, goals, value, business priority, scope, non-goals, risks, and user-confirmed requirement revisions. Prefer grill for a bounded plan or design challenge without continuing product requirements. 中文触发：长期一起确定产品问题、目标、价值、业务优先级、范围、非目标、风险与明确接受的需求版本。"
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

---
name: grill-then-docs
description: "Use when the user explicitly wants to stress-test a plan and then preserve stable conclusions in project documentation. Prefer this over grill when the user wants that combined workflow in one pass."
compatibility: "Requires codebase access for exploration and documentation updates"
metadata:
  version: "1.0.0"
  source: "Adapted from mattpocock/skills (MIT)"
  tags: "planning, design-review, domain-modeling, documentation"
---

这个 skill 是用户显式调用的组合入口：先用 `grill` 审清计划，再把稳定结论按项目文档结构写回正确位置。

审讯期间主动搜索仓库中已有的文档。

## 何时使用

- 用户明确想要“边审方案，边把稳定结论沉淀进项目文档”
- 用户明确要求把 `grill` 和项目文档同步当成同一轮组合流程执行

如果用户没有要求这种组合流程，就分别使用 `grill`、`project-docs-sync`、`project-docs-writing`。

## 工作流

所有操作即时执行，不攒批。

1. 遵循 `../grill/SKILL.md` 的审讯协议。
2. 审讯期间同步读取项目现有文档和记录决策。
3. 稳定结论涉及术语、定义或边界时，调用 `project-docs-writing` 收紧表达。
4. 稳定结论涉及文档落点、ADR、feature、architecture 或 review 记录时，调用 `project-docs-sync` 决定写到哪里并完成同步。

## 文档输出契约

在本轮审讯结束前，必须做一次文档检查。只有出现稳定结论时，才先写入项目文档再开始编码实现。

1. 术语、定义、边界是否有稳定更新？
2. 是否形成了值得记录的 ADR？
3. 是否形成了 feature / architecture / review 层的稳定结论？

最终回复必须汇报：

- 更新了哪些文档
- 新建了哪些文档
- 哪些本来可能要写，但这次没有写，以及原因

## Related

- `../grill/SKILL.md`
- `../project-docs-sync/SKILL.md`
- `../project-docs-writing/SKILL.md`

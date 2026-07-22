---
name: grill-then-docs
description: "Use when the user explicitly wants to challenge, review, or refine a plan and then preserve stable conclusions in project documentation. Prefer this over grill when the user wants that combined workflow in one pass."
metadata:
  version: "1.0.0"
  source: "Adapted from mattpocock/skills (MIT)"
  tags: "planning, design-review, domain-modeling, documentation"
---

这个 skill 是用户显式调用的组合入口：先用 `grill` 审查方案并收敛关键决策，再把计划过程和稳定结论按项目文档结构写回正确位置。

决策收敛期间主动搜索仓库中已有的文档。

## 何时使用

- 用户明确想要“边审方案，边把稳定结论沉淀进项目文档”
- 用户明确要求把 `grill` 和项目文档同步当成同一个组合流程执行

如果用户没有要求这种组合流程，就分别使用 `grill`、`durable-context-sync`、`durable-docs-writing`。

## 工作流

所有操作即时执行，不攒批。

1. 遵循 `../grill/SKILL.md` 的决策协议。
2. 决策收敛期间同步读取项目现有文档和记录决策。
3. `grill` 直接产生的计划、问题、候选、推荐、短期取舍和待确认细节，先写入 `docs/plan/`。
4. 只有经过提炼、可长期复用的功能事实，才进入 `docs/features/`。
5. 目标或所需上下文不明确时，调用 `durable-context-sync` 选择 repo 文档落点；它通过 `durable-docs-writing` 完成授权写回。
6. 目标已经明确时，直接调用 `durable-docs-writing` 写入全部正文，不只处理术语内容。

## 文档输出契约

准备结束决策收敛并写入文档前，必须做一次文档检查。出现计划记录或稳定结论时，先写入项目文档再开始编码实现。

1. 术语、定义、边界是否有稳定更新？
2. 是否形成了值得记录的 ADR？
3. 是否形成了应先写入 `docs/plan/` 的计划过程、开放问题或短期细节？
4. 是否形成了可从 `docs/plan/` 提炼到 feature / architecture / review 层的稳定结论？

最终回复必须汇报：

- 更新了哪些文档
- 新建了哪些文档
- 哪些本来可能要写，但这次没有写，以及原因

## Related

- `../grill/SKILL.md`
- `../durable-context-sync/SKILL.md`
- `../durable-docs-writing/SKILL.md`

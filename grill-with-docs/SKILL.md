---
name: grill-with-docs
description: "Use when the user wants to stress-test a plan against the project's language, existing docs, and documented decisions. Interrogates the design one branch at a time, then syncs stable terminology, ADR, feature, architecture, or review conclusions back into project docs. Prefer this over project-docs-sync when the main need is still interrogating the plan rather than merely syncing docs."
compatibility: "Requires codebase access for exploration and documentation updates"
metadata:
  version: "1.0.0"
  source: "Adapted from mattpocock/skills (MIT)"
  tags: "planning, design-review, domain-modeling, documentation"
---

狠狠审讯我关于这个计划的每一个方面，直到我们达成共识。遍历设计树的每一个分支，逐个解决决策之间的依赖关系。对每个问题，给出你的推荐答案。

一次只问一个问题，等我反馈后再继续。

如果某个问题可以通过探索代码库来回答，直接探索代码库，不要问我。

这个 skill 的工作方式很简单：

- 用 **docs-first** 决定项目事实写到哪里
- 用 **DDD** 决定术语和边界怎么建模

它的目标是把经过审讯后稳定下来的结论，按项目文档结构写回正确位置。

审讯期间主动搜索仓库中已有的文档。

## 审讯指南

所有操作即时执行，不攒批。

- 术语和边界冲突：调用 `project-docs-writing` 收紧术语、边界和文档表达。
- 文档落点和 ADR：调用 `project-docs-sync` 决定写到哪里并完成同步。
- 如果某个问题可以通过探索代码库回答，直接去代码里验证，不要把可验证问题留给用户。
- 一次只推进一个问题，直到当前分支得到清晰答案。

## 文档输出契约

在本轮审讯结束前，必须做一次文档检查：

- 稳定结论先写入项目文档，再开始编码实现。

1. 术语、定义、边界是否有稳定更新？
2. 是否形成了值得记录的 ADR？
3. 是否形成了 feature / architecture / review 层的稳定结论？

最终回复必须汇报：

- 更新了哪些文档
- 新建了哪些文档
- 哪些本来可能要写，但这次没有写，以及原因

## Related

- `../project-docs-sync/SKILL.md`
- `../project-docs-writing/SKILL.md`

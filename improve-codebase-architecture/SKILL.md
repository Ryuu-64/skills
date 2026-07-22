---
name: improve-codebase-architecture
description: "Use when the user wants architecture analysis, refactoring opportunities, tighter modules, or better testability. Prefer this over durable-context-sync or durable-docs-writing when the main need is refactoring direction rather than documentation placement or writing."
compatibility: "Requires codebase access and, when relevant, access to the project's existing documentation and recorded decisions"
metadata:
  version: "1.0.0"
  source: "Adapted from mattpocock/skills (MIT)"
  tags: "architecture, refactoring, code-quality, design"
---

# Improve Codebase Architecture

发现架构摩擦并提出深化机会：把浅模块变成深模块，让复杂度集中在更小、更稳定的接口背后。

## 语言纪律

所有建议必须使用 `references/LANGUAGE.md` 中的词汇：Module、Interface、Implementation、Depth、Seam、Adapter、Leverage、Locality。

此 skill 消费项目 docs 中的术语和已记录决策，但不拥有它们。分析依赖持久文档上下文时，先用 `durable-context-sync` 读取相关事实源。

## 核心判断

- 删除测试：删除某个模块后，复杂度是消失了，还是重新散落到调用者里？
- 接口就是测试面：调用者和测试应跨越同一个接缝。
- 一个适配器只是候选接缝；两个适配器才说明接缝真实存在。

## 最小流程

1. 读取相关代码和必要的项目文档。
2. 寻找摩擦点：概念跳转过多、浅模块、泄漏的接缝、难测路径、为测试而拆出的无局部性函数。
3. 对可疑模块应用删除测试。
4. 输出编号的深化机会列表，不先设计具体接口。
5. 用户选择候选后，进入审讯循环：约束、依赖、模块形态、接缝背后放什么、哪些测试保留。
6. 决策结晶时，目标不明则用 `durable-context-sync` 编排沉淀，目标明确则用 `durable-docs-writing` 写入稳定术语、模块命名、架构决策或拒绝理由。
7. 用户确认深化计划后，再进入实现。

## 候选输出契约

每个深化机会包含：

- **文件**：涉及的文件或模块。
- **问题**：当前形状造成的摩擦。
- **方案**：用平实语言描述的重构方向。
- **收益**：用 Leverage、Locality 和测试面解释收益。

如果候选与已记录决策冲突，只在摩擦值得重新审视 ADR 时提出，并明确标注。

## 实现协议

1. 尽可能先抽取新的 Interface / Seam。
2. 把 Implementation 移到新 Module 背后。
3. 更新调用者跨越新 Interface。
4. 运行测试；保留行为的测试不应因内部重构而改写。

## Related

- `references/LANGUAGE.md`
- `../durable-context-sync/SKILL.md`
- `../durable-docs-writing/SKILL.md`

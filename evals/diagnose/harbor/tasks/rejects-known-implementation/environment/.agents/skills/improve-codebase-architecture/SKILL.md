---
name: improve-codebase-architecture
description: "Use when the user asks to identify or refine architecture refactoring direction, module depth, seams, interfaces, or testability problems in a codebase. Produces prioritized architecture opportunities and, after explicit candidate selection and implementation authorization, a refactoring plan or implementation protocol. Prefer diagnose when a real bug, failure, or regression has an unknown root cause; tdd when delivering known behavior test-first; review-server-side-change-risk when reviewing server-side endpoint risk; and durable-context-sync or durable-docs-writing when the main need is documentation placement or writing."
compatibility: "Requires codebase access and, when relevant, access to the project's existing documentation and recorded decisions"
metadata:
  version: "1.0.0"
  source: "Adapted from mattpocock/skills (MIT)"
  tags: "architecture, refactoring, code-quality, design"
---

# Improve Codebase Architecture

发现架构摩擦并提出深化机会：把浅模块变成深模块，让复杂度集中在更小、更稳定的接口背后。

唯一职责：评估代码库结构并提出可选择的架构深化方向；默认不拥有 bug 根因诊断、TDD 交付、服务端风险审查或持久文档写作。

## 语言纪律

所有建议必须使用 `references/LANGUAGE.md` 中的词汇：Module、Interface、Implementation、Depth、Seam、Adapter、Leverage、Locality。

此 skill 消费项目 docs 中的术语和已记录决策，但不拥有它们。目标文档或事实源已知时，直接读取必要上下文；owner、事实源或写入目标不明时，先用 `durable-context-sync` 分流。

## 相邻边界

- 真实 bug、失败或性能回归的根因未知或存在争议时，用 `diagnose`，不要把架构可疑点当作根因。
- 用户要求按 red-green-refactor、测试优先或已知行为交付时，用 `tdd`；本 skill 只判断是否需要更清晰的 Interface / Seam。
- 服务端 HTTP 入口、API、webhook、callback、job 或状态变更的发布前风险审查，用 `review-server-side-change-risk`。
- 稳定结论需要决定持久落点时，用 `durable-context-sync`；目标文档和事实源明确且需要写作时，用 `durable-docs-writing`。

## 核心判断

- 删除测试：删除某个模块后，复杂度是消失了，还是重新散落到调用者里？
- 接口就是测试面：调用者和测试应跨越同一个接缝。
- 一个适配器只是候选接缝；两个适配器才说明接缝真实存在。

## 最小流程

1. 判断当前模式：机会扫描、候选深化，或已授权实现。
2. 读取相关代码和必要的项目文档。
3. 寻找摩擦点：概念跳转过多、浅模块、泄漏的接缝、难测路径、为测试而拆出的无局部性函数。
4. 对可疑模块应用删除测试。
5. 默认输出编号的深化机会列表并停止，不先设计具体 Interface，也不编辑代码。
6. 用户选择候选后，进入审讯循环：约束、依赖、Module 形态、Seam 背后放什么、哪些测试保留。
7. 用户确认深化计划并明确授权实现后，再进入实现；初始请求中的“重构一下”“让它更好测”不单独构成实现授权。
8. 决策结晶时，目标不明则用 `durable-context-sync` 编排沉淀，目标明确则用 `durable-docs-writing` 写入稳定术语、模块命名、架构决策或拒绝理由。

## 停止与升级

- 只要求“找机会”“审架构”“看看哪里难测”时，只输出机会列表并停止。
- 只有用户从机会列表中选定候选后，才展开候选深化计划。
- 只有用户在看到或接受深化计划后明确说“实现”“改代码”“apply the refactor”或同等授权，才编辑文件。
- 如果实现过程中发现真实 bug 根因未知，暂停重构并转 `diagnose`。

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

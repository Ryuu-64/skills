---
name: improve-codebase-architecture
description: "Use when the user wants to improve architecture, find refactoring opportunities, consolidate tightly-coupled modules, or make a codebase more testable and AI-navigable. Finds deepening opportunities informed by the project's existing terminology and recorded decisions. Prefer this over project-docs-sync and project-docs-writing when the main need is architecture analysis and refactoring direction rather than documentation work."
compatibility: "Requires codebase access and, when relevant, access to the project's existing documentation and recorded decisions"
metadata:
  version: "1.0.0"
  source: "Adapted from mattpocock/skills (MIT)"
  tags: "architecture, refactoring, code-quality, design"
---

## 目的

发现架构摩擦并提出 **深化机会（deepening opportunities）**——将浅模块变成深模块的重构，目标是可测试性和 AI 可导航性。

每个建议中精确使用以下术语。一致的语言就是目的——不要滑向"component"、"service"、"API"、"boundary"。完整定义见 [LANGUAGE.md](references/LANGUAGE.md)。

## 核心词汇（必须精确使用）

- **Module（模块）** — 任何有接口和实现的东西（函数、类、包、切片）。
- **Interface（接口）** — 调用者使用该模块需要知道的一切：类型、不变量、错误模式、顺序、配置。不只是类型签名。
- **Implementation（实现）** — 内部代码。
- **Depth（深度）** — 接口的杠杆：大量行为背后一个小接口。深 = 高杠杆。浅 = 接口几乎和实现一样复杂。
- **Seam（接缝）** — 接口所在的位置；一个不需要就地编辑就能改变行为的地方。用这个词，不用 "boundary"。
- **Adapter（适配器）** — 在接缝处满足接口的具体东西。
- **Leverage（杠杆）** — 调用者从深度中获得的好处。
- **Locality（局部性）** — 维护者从深度中获得的好处：变更、bug、知识集中在一处。

## 关键原则

- **删除测试：** 想象删除这个模块。如果复杂度消失了，它是个透传。如果复杂度重新出现在 N 个调用者中，它在发挥作用。
- **接口就是测试面。**
- **一个适配器 = 假设的接缝。两个适配器 = 真实的接缝。**

此 skill 以项目的已有术语和已记录决策为依据。它消费这些 docs 事实源，但不拥有它们。

## 流程

### 1. 探索

1. 如果当前分析依赖项目文档上下文，先调用 `project-docs-sync` 读取相关术语、架构文档和已记录决策。
2. 有机地遍历代码库，注意摩擦点：
   - 理解一个概念需要在很多小模块之间跳转。
   - 浅模块——接口几乎和实现一样复杂。
   - 纯粹为可测试性提取的函数，但真正的 bug 藏在它们如何被调用中（无局部性）。
   - 紧耦合的模块跨越接缝泄漏。
   - 未测试或难以通过当前接口测试的部分。
3. 对可疑的浅模块应用删除测试：删除它会让复杂度集中（好）还是只是移动（坏）？"是的，集中"是信号。

### 2. 呈现候选

呈现一个编号的深化机会列表。每个候选列出：

- **文件** — 涉及的文件/模块
- **问题** — 为什么当前架构造成摩擦
- **方案** — 用平实的语言描述变更
- **收益** — 用局部性、杠杆和测试改进来解释

**语言纪律：**
- 用项目现有术语表达领域概念。
- 用 LANGUAGE.md 的词汇表达架构。
- 如果某个候选与已记录决策冲突，只在摩擦值得重新审视 ADR 时才提出。明确标注。

**先不要提出具体的接口。** 结束时问："你想探索哪一个？"

### 3. 审讯循环

用户选择候选后，进行一次审讯对话来遍历设计树：约束、依赖、深化后模块的形态、新接缝背后放什么、哪些测试会保留。

**当决策结晶时，把文档沉淀当成显式步骤：**

1. **出现新的架构术语、模块命名或边界定义？** — 调用 `project-docs-sync` 决定应该同步到哪份项目文档；目标文档已明确但内容还不清楚时，再调用 `project-docs-writing`。
2. **对话中打磨了模糊的领域术语？** — 调用 `project-docs-writing` 把术语、边界和表述写清楚。
3. **用户以不可动摇的理由拒绝了某个候选？** — 只在对未来的探索者真正需要时提出 ADR；需要记录时，调用 `project-docs-sync` / `project-docs-writing` 完成沉淀。

### 4. 实现

用户确认深化计划后，建议实施：

1. 如果可能，先抽取新的接口/接缝。
2. 把实现移到新模块后面。
3. 更新调用者使用新接口。
4. 运行测试——它们应该在不修改的情况下通过（接口被保留）。
5. 提交。

## Related

- `../project-docs-sync/SKILL.md`
- `../project-docs-writing/SKILL.md`
- `references/LANGUAGE.md`

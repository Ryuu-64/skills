---
name: improve-codebase-architecture
description: "Use when the user wants to improve architecture, find refactoring opportunities, consolidate tightly-coupled modules, or make a codebase more testable and AI-navigable. Find deepening opportunities informed by the domain language in CONTEXT.md and the decisions in docs/adr/."
compatibility: "Requires codebase access, domain glossary (CONTEXT.md), and architecture decision records (docs/adr/)"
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

此 skill 以项目的领域模型为依据。领域术语表给好的接缝命名；ADR 记录了不应重新讨论的决策。

## 流程

### 1. 探索

1. 先读项目的领域术语表（CONTEXT.md）和相关 ADR。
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
- 用 CONTEXT.md 的词汇表达领域术语。
- 用 LANGUAGE.md 的词汇表达架构。
- 如果某个候选与现有 ADR 冲突，只在摩擦值得重新审视 ADR 时才提出。明确标注。

**先不要提出具体的接口。** 结束时问："你想探索哪一个？"

### 3. 审讯循环

用户选择候选后，进行一次审讯对话来遍历设计树：约束、依赖、深化后模块的形态、新接缝背后放什么、哪些测试会保留。

**副作用在决策结晶时即时发生：**

1. **用 CONTEXT.md 中没有的概念命名模块？** — 把术语加入 CONTEXT.md。如文件不存在则延迟创建。
2. **对话中打磨了模糊的领域术语？** — 当场更新 CONTEXT.md。
3. **用户以不可动摇的理由拒绝了某个候选？** — 提供 ADR："要我把它记录为 ADR 吗？这样未来的架构审查不会再提出。"只在对未来的探索者真正需要时提供。

### 4. 实现

用户确认深化计划后，建议实施：

1. 如果可能，先抽取新的接口/接缝。
2. 把实现移到新模块后面。
3. 更新调用者使用新接口。
4. 运行测试——它们应该在不修改的情况下通过（接口被保留）。
5. 提交。

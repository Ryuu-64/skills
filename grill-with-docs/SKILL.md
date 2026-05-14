---
name: grill-with-docs
description: "Use when the user wants to stress-test a plan against the project's language, existing docs, and documented decisions, and the session should update project documentation as conclusions stabilise. Sharpens terminology, challenges the plan against current reality, and writes agreed doc updates back into the repository. Prefer this over grill-me when the outcome should include terminology, ADR, feature, architecture, or review doc updates."
compatibility: "Requires codebase access for exploration and documentation updates"
metadata:
  version: "1.0.0"
  source: "Adapted from mattpocock/skills (MIT)"
  tags: "planning, design-review, domain-modeling, documentation"
---

狠狠审讯我关于这个计划的每一个方面，直到我们达成共识。遍历设计树的每一个分支，逐个解决决策之间的依赖关系。对每个问题，给出你的推荐答案。

一次只问一个问题，等我反馈后再继续。

如果某个问题可以通过探索代码库来回答，直接探索代码库，不要问我。

## Docs-First Rule

项目事实源默认写回项目仓库自己的 `docs/`，不是只停留在聊天记录或个人 wiki。

- 术语、定义、命名边界：优先写进项目文档体系里的 glossary / terminology 文档
- 已定案且值得记录的关键取舍：写进 `docs/decisions/adrs/`
- 稳定下来的功能流程、架构解释、评审结论：写进对应的 `docs/features/`、`docs/architecture/`、`docs/reviews/`
- 可复用的方法论和跨项目经验：才额外沉淀到个人 wiki

## 领域感知

审讯期间主动搜索仓库中已有的文档。

### 文档落点规则

1. 如果仓库已经有 `docs/references/terminology.md`、`glossary.md` 或等价术语文档，就更新它。
2. 如果仓库采用 `CONTEXT.md` / `CONTEXT-MAP.md` 风格，就沿用那套结构。
3. 如果两者都没有，默认创建 `docs/references/terminology.md`。
4. ADR 一律写到当前上下文对应的 `docs/decisions/adrs/`。
5. 除术语和 ADR 外，把稳定结果落到合适的项目文档位置：
   - 功能流程和规则 → `docs/features/`
   - 架构解释和设计取舍 → `docs/architecture/`
   - 审查结论 → `docs/reviews/`

文档结构示例和术语文档格式见 `references/`。

## 审讯指南

所有操作即时执行，不攒批。

### 用术语表挑战用户

当用户使用的术语与 `CONTEXT.md` 中已有定义冲突时，立刻指出。

> "你的术语表把 'cancellation' 定义为 X，但你现在的意思像是 Y——到底是哪个？"

### 打磨模糊语言

当出现模糊或过载的术语时，提出精确的规范替代词。

> "你说的 'account'——是指 Customer 还是 User？这是两个不同的东西。"

### 讨论具体场景

针对领域关系，构造具体的边界场景来压力测试和强制精确。

> "构造能探测边界情况的场景，迫使用户精确界定概念之间的边界。"

### 与代码交叉验证

当用户声称某件事是这样运作的，去代码里验证。发现矛盾立刻指出。

> "你的代码取消的是整个 Order，但你刚才说部分取消是可以的——哪个是对的？"

### 即时更新术语文档

术语一旦敲定，立刻更新当前项目的术语事实源：

- docs-first 仓库：更新 `docs/references/terminology.md`
- DDD / context-map 仓库：更新对应的 `CONTEXT.md`

格式见 [CONTEXT-FORMAT.md](references/CONTEXT-FORMAT.md)。

- **不要把术语文档绑定到实现细节。** 只包含对领域专家有意义的术语。

### 谨慎提供 ADR

仅当以下**三个条件全部满足**时才创建 Architecture Decision Record：

1. **难以回滚** — 以后改变主意成本很高。
2. **缺上下文会让人惊讶** — 未来的读者会问"他们为什么这么做？"
3. **真正的权衡结果** — 存在真实的替代方案，且因为特定原因选择了其中一个。

任一条件不满足就跳过 ADR。格式见 [ADR-FORMAT.md](references/ADR-FORMAT.md)。

## 文档输出契约

在本轮审讯结束前，必须做一次文档检查：

1. 本轮是否敲定了新术语、修正了旧术语、或消除了歧义？
   - 如果是：创建或更新术语文档
2. 本轮是否形成了满足三条件的架构决策？
   - 如果是：明确提议写 ADR；用户同意后创建到 `docs/decisions/adrs/`
3. 本轮是否形成了稳定的功能流程、架构解释或评审结论？
   - 如果是：把它落到 `docs/features/`、`docs/architecture/`、`docs/reviews/` 的对应位置
4. 本轮是否只是讨论，没有形成稳定结论？
   - 如果是：明确说明这次没有落文档，以及为什么没有

最终回复必须汇报：

- 更新了哪些文档
- 新建了哪些文档
- 哪些本来可能要写，但这次没有写，以及原因

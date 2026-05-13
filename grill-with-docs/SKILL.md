---
name: grill-with-docs
description: "Use when the user wants to stress-test a plan against their project's language and documented decisions. Grilling session that challenges the plan against the existing domain model, sharpens terminology, and updates documentation (CONTEXT.md, ADRs) inline as decisions crystallise."
compatibility: "Requires codebase access for exploration and documentation updates"
metadata:
  version: "1.0.0"
  source: "Adapted from mattpocock/skills (MIT)"
  tags: "planning, design-review, domain-modeling, documentation"
---

狠狠审讯我关于这个计划的每一个方面，直到我们达成共识。遍历设计树的每一个分支，逐个解决决策之间的依赖关系。对每个问题，给出你的推荐答案。

一次只问一个问题，等我反馈后再继续。

如果某个问题可以通过探索代码库来回答，直接探索代码库，不要问我。

## 领域感知

审讯期间主动搜索仓库中已有的文档。

### 文件结构

**单 Context 仓库：**

```
/
├── CONTEXT.md
├── docs/
│   └── adr/
│       ├── 0001-event-sourced-orders.md
│       └── 0002-postgres-for-write-model.md
└── src/
```

**多 Context 仓库（有 CONTEXT-MAP.md）：**

```
/
├── CONTEXT-MAP.md
├── docs/
│   └── adr/                          ← 系统级决策
├── src/
│   ├── ordering/
│   │   ├── CONTEXT.md
│   │   └── docs/adr/                 ← context 专属决策
│   └── billing/
│       ├── CONTEXT.md
│       └── docs/adr/
```

**延迟创建原则：** 只在有内容可写时才创建文件。没有 CONTEXT.md？等第一个术语被敲定后再创建。没有 `docs/adr/` 目录？等第一个 ADR 需要时再创建。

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

### 即时更新 CONTEXT.md

术语一旦敲定，立刻更新 `CONTEXT.md`（格式见 [CONTEXT-FORMAT.md](references/CONTEXT-FORMAT.md)）。

- **不要把 CONTEXT.md 绑定到实现细节。** 只包含对领域专家有意义的术语。

### 谨慎提供 ADR

仅当以下**三个条件全部满足**时才创建 Architecture Decision Record：

1. **难以回滚** — 以后改变主意成本很高。
2. **缺上下文会让人惊讶** — 未来的读者会问"他们为什么这么做？"
3. **真正的权衡结果** — 存在真实的替代方案，且因为特定原因选择了其中一个。

任一条件不满足就跳过 ADR。格式见 [ADR-FORMAT.md](references/ADR-FORMAT.md)。

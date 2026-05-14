# ADR 格式

ADR 存放在 `docs/decisions/adrs/`，使用顺序编号：`0001-slug.md`、`0002-slug.md`，以此类推。

延迟创建 `docs/decisions/adrs/` 目录——只在第一个 ADR 需要时才创建。

## 模板

```markdown
# ADR NNNN: 标题

**日期：** YYYY-MM-DD
**状态：** proposed | accepted | deprecated | superseded by ADR-NNNN

## Context

## Decision

## Consequences
```

## 就这么简单

一个 ADR 可以只有一段话。价值在于记录**决策已经做出**以及**为什么**——不在于填满所有小节。

## 可选小节

只在真正增值时才加入。大多数 ADR 不需要这些：

- **Alternatives considered** — 当存在真正的替代方案且拒绝理由值得记录时。
- **Risks** — 当决策引入了特定的、非显而易见的风险时。
- **Migration plan** — 当决策需要多步骤的迁移路径时。

## 编号

扫描 `docs/decisions/adrs/` 找到最高编号，加一。

## 什么时候提供 ADR

以下三个条件**必须全部满足**：

1. **难以回滚** — 以后改变主意成本很高。
2. **缺上下文会让人惊讶** — 未来的读者会问"他们为什么这么做？"
3. **真正的权衡结果** — 存在真实的替代方案，且因为特定原因选择了其中一个。

如果一个决策容易回滚，跳过——你会直接回滚。如果不足为奇，没人会好奇为什么。如果没有真正的替代方案，除了"我们做了显而易见的事"之外没什么可记录的。

## 什么算 ADR

- 选择 Postgres 而不是 Mongo 作为写入模型
- 决定事件溯源 aggregates 而不是 CRUD
- 承诺使用特定的 API 风格（REST vs GraphQL vs gRPC）
- 在特定边界引入队列或事件总线

## 什么不算 ADR

- 添加一个工具函数
- 重构函数签名
- 选择变量名
- 任何可以在一次 PR 中完全回滚的事情

# Docs-First

用 docs-first 解决“项目事实应该落在哪”。

## 默认结构

```text
docs/
  references/
  decisions/
    adrs/
  features/
  architecture/
  reviews/
```

## 落点规则

- 术语、命名边界、定义：`docs/references/terminology.md`
- 已定案的关键取舍：`docs/decisions/adrs/`
- 功能流程、规则、边界、状态相关稳定结论：`docs/features/`
- 架构解释、模块边界、设计取舍：`docs/architecture/`
- 评审结论、阶段性诊断、审查记录：`docs/reviews/`

## 决策原则

1. 先问这条信息将来主要是“给谁查”的。
2. 术语和定义优先归到 `references/`。
3. 已接受的架构决策优先归到 `decisions/adrs/`。
4. 功能级稳定事实不要塞进 ADR。
5. 过程产物和审查结论不要冒充永久设计文档。

## ADR

### 什么时候写

以下三个条件必须同时满足：

1. 难以回滚
2. 缺上下文会让未来读者惊讶
3. 是真实权衡后的结果，而不是显而易见的默认选择

### 放哪里

`docs/decisions/adrs/`

使用顺序编号：`0001-slug.md`、`0002-slug.md`，以此类推。目录不存在时，只在第一个 ADR 需要时创建。

### 最小模板

```markdown
# ADR NNNN: 标题

**日期：** YYYY-MM-DD
**状态：** proposed | accepted | deprecated | superseded by ADR-NNNN

## Context

## Decision

## Consequences
```

### 什么值得写成 ADR

- 选择 PostgreSQL 而不是 Mongo 作为写入模型
- 决定事件溯源 aggregates 而不是 CRUD
- 承诺使用特定 API 风格（REST vs GraphQL vs gRPC）
- 在特定边界引入队列或事件总线

### 什么不值得写成 ADR

- 添加一个工具函数
- 重构函数签名
- 选择变量名
- 一次 PR 内可以完全回滚的实现细节

## 不该做的事

- 把所有内容都塞进 `README.md`
- 把项目事实只留在个人 wiki 或聊天记录里
- 用 ADR 记录一次性实现细节
- 用术语文档替代功能文档或架构文档

## Related

- `../../project-docs-writing/references/DDD-MODELING.md`

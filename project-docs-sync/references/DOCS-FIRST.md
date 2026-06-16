# Docs-First

用 docs-first 解决“项目事实应该落在哪”。

## 默认结构

```text
docs/
  plan/
  references/
    conventions.md
    terminology.md
  decisions/
    adrs/
  features/
  architecture/
  reviews/
```

## 落点规则

- 术语、命名边界、定义：`docs/references/terminology.md`
- 跨模块开发约定、命名格式、文件格式、schema / config / DSL 书写规范：`docs/references/conventions.md`
- 方案审查、计划过程、开放问题、候选取舍、短期计划细节：`docs/plan/`
- 已定案的关键取舍：`docs/decisions/adrs/`
- 从计划过程提炼后的功能流程、规则、边界、状态相关长期事实：`docs/features/`
- 架构解释、模块边界、设计取舍：`docs/architecture/`
- 评审结论、阶段性诊断、审查记录：`docs/reviews/`

## 决策原则

1. 先问这条信息将来主要是“给谁查”的。
2. 术语和定义优先归到 `references/`。
3. 开发约定如果主要回答“代码、配置、schema、DSL 应该怎么写”，优先归到 `references/conventions.md`。
4. 已接受的架构决策优先归到 `decisions/adrs/`。
5. 方案审查过程和短期计划细节优先归到 `plan/`。
6. 功能级稳定事实不要塞进 ADR。
7. 过程产物和审查结论不要冒充永久设计文档。

## Plan

### 什么时候写

方案还在收敛中，内容主要服务当前实现或下一步决策，而不是长期功能查阅时，写 plan。

典型内容：

- 方案审查产生的问题、候选、推荐和拒绝理由
- 当前计划、待确认前提、开放问题、下一步行动
- 短期实现细节、阶段性取舍、尚未稳定的边界

### 放哪里

默认放 `docs/plan/`。目录不存在时，只在有计划内容需要落地时创建。

### 不要放进 features

以下内容先留在 `docs/plan/`，不要直接写进 `docs/features/`：

- 还在讨论中的候选方案
- 只服务当前迭代的小细节
- 没有从聊天过程提炼成稳定规则的记录
- 将来读者不需要长期复用的流水账

只有当 plan 内容被提炼成稳定功能流程、业务规则、状态边界或长期约束时，才搬进 `docs/features/`。

## Conventions

### 什么时候写

稳定结论主要约束开发者写法，而不是定义业务词汇、解释功能流程或记录一次架构取舍时，写 conventions。

典型内容：

- 文件后缀、目录命名、代码生成产物命名
- schema、YAML、JSON、配置文件、DSL 的字段命名和格式
- 跨模块共享的编码约定、测试命名约定、导入顺序约定
- 需要未来开发者反复查阅的项目本地规则

### 放哪里

默认放 `docs/references/conventions.md`。

当 conventions 已经按主题膨胀到单文件难以扫描时，才拆成 `docs/references/conventions/{topic}.md`，并在 `docs/references/conventions.md` 保留索引。

### 不要放进 conventions

- 业务术语、领域定义、命名边界：放 `docs/references/terminology.md`
- 功能流程、业务规则、状态变化：稳定后放 `docs/features/`；还在计划中先放 `docs/plan/`
- 难以回滚且缺上下文会令人惊讶的关键取舍：放 `docs/decisions/adrs/`
- 某次 review、审查、诊断的阶段性结论：放 `docs/reviews/`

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

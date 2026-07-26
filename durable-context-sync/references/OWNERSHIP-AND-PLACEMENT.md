# Ownership and Placement

用 Owner-first 解决“持久信息由谁拥有、应该落在哪”。

## 顶层分流

| 信息类型 | 权威 owner | 默认落点 |
| --- | --- | --- |
| 单仓功能、架构、约定、术语和决策 | 对应 repo | owner 仓库已有的权威文档入口；没有时再用 `docs/` |
| 跨仓关系、本机工程索引、用户偏好、Codex 长期上下文 | 用户本地上下文 | `~/.codex/memories/` |
| 面向公开读者的长文 | 文章作者或发布渠道 | 交给 `article-writing` |
| session 续接材料 | 当前工作 session | 交给 `handoff` |

用户明确指定目标时，按其要求执行；目标明显违背信息 owner 时，先提示漂移、重复或团队不可见风险。

## 落点顺序

1. 只读取识别 owner 和现有文档入口所需的仓库指引、索引或候选文件。
2. 已有文档能服务同一读者和问题时，沿用其目录、术语与组织方式。
3. 判断文档形态和粒度：目标必须匹配当前读者任务，不能只因为“能写进去”就混入不同形态的内容。工程文档形态与拆分信号见 `../../durable-docs-writing/references/ENGINEERING-DOC-SHAPES.md`。
4. 不创建与现有事实源平行的新目录或重复正文。
5. 只有 owner 仓库没有合适入口时，才采用下方默认结构。

## 单一事实源

- 单仓项目事实写入 owner repo；需要跨仓发现时，memory 只写简短索引、owner 路径和用途。
- memories 保存用户级、本机级、跨仓或没有单仓 owner 的长期上下文。
- 同一正文不默认双写；需要多入口时，其他入口链接权威事实源。
- owner 不明确时，先根据未来维护者和主要读者判断；仍无法归属的本地长期上下文进入 memories。

## Repo Docs

## 后备默认结构

以下结构只在 owner 仓库没有既有文档约定或合适入口时使用。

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
- 操作、发布、迁移、恢复、排障步骤：优先沿用现有 runbook / ops 区域；没有时使用 `docs/runbooks/`
- 评审结论、阶段性诊断、审查记录：`docs/reviews/`

## 决策原则

1. 先问这条信息将来主要是“给谁查”的。
2. 术语和定义优先归到 `references/`。
3. 开发约定如果主要回答“代码、配置、schema、DSL 应该怎么写”，优先归到 `docs/references/conventions.md`。
4. 已接受的架构决策优先归到 `decisions/adrs/`。
5. 方案审查过程和短期计划细节优先归到 `plan/`。
6. 功能级稳定事实不要塞进 ADR。
7. 过程产物和审查结论不要冒充永久设计文档。
8. README 主要作为入口和导航；长流程、架构解释、运行手册和多决策设计不要长期堆在 README。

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

## 事实源纪律

- `README.md` 作为入口和索引，不承载所有项目事实。
- 项目事实以 owner repo 为事实源，不只留在个人 wiki、memory 或聊天记录中。
- ADR 只记录满足 ADR 门槛的关键取舍。
- 术语、功能和架构分别进入匹配其读者问题的文档。

## Related

- `../../durable-docs-writing/references/DDD-MODELING.md`
- `../../durable-docs-writing/references/ENGINEERING-DOC-SHAPES.md`

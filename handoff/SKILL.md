---
name: handoff
description: "Do not activate for a package whose sole purpose is bootstrapping new work with no continuation relationship, even if it is called a cross-session handoff or persisted record; prefer goal-framer and codex-task-create. Use only when the user explicitly requests, or an entry skill has established the need for, continuation context for unfinished current-session work, including a split into multiple continuation packages or an explicitly needed portable artifact. Within a genuine unfinished-work continuation, also use to reject attempts to turn task state or a handoff into canonical project documentation. Prefer native task history or inline transfer when sufficient, and produce a file only for explicit persistence or when the destination lacks native history and genuinely needs one."
metadata:
  version: "1.3.0"
  source: "Adapted from mattpocock/skills (MIT)"
  tags: "productivity, handoff, context, session"
---

# Handoff

为同一项未完成工作生成一份让新 Agent 能接续现场的交接包。新工作仅仅要在另一个 task、session 或 agent 中执行，不足以激活本 skill；这种情况应使用目标合约和任务创建能力。

默认优先复用目标可访问的 native task history；只补充历史无法表达的现场变化。没有可共享的 native history 时，inline transfer 足够就直接返回内容。只有用户明确要求持久化，或目标无法访问 native history 且 inline 不足、确实需要 portable artifact 时，才创建文件。只有已经确认产物是 handoff，且确实存在至少两条独立续接轨道时，才生成多份 handoff。

## 最小流程

1. 确认请求是在续接当前未完成工作，而不是启动一项新的独立工作。
2. 判断接手方能否访问同一份 native task history；能访问时以它为主，只传递必要增量。
3. 记录下个 session 要继续的既定目标；用户传了参数时，以参数作为交接焦点。
4. 总结当前状态、已完成工作、未完成工作和阻塞。
5. 引用已有产出物，不重复复制或重新定义 PRD、plan、ADR、issue、commit 或 diff。
6. 记录关键路径、相关文件、命令输出结论和未验证风险。
7. 建议下个 session 应该使用的 skill。
8. 选择最轻的充分载体：native history 增量、inline 内容，或满足下方条件的 portable 文件。

## 持久化门禁

- 用户未明确要求持久化，且 native history 或 inline 足够时，不创建文件。
- 用户明确要求 portable 文件，或目标无法访问 native history 且 inline 不足时，创建新的临时 Markdown；写前确认目标不存在，避免覆盖。
- 用户明确要求把 handoff 持久化到项目中时，先确认 owner、目标位置和生命周期。任一项不明确，先路由到 `durable-context-sync`；落点解决前不写项目文件。
- 项目内 handoff 必须明确标为 transient continuation record，而不是 canonical project truth，并记录 owner、更新时间以及 archive、expiry 或 deletion 条件；正文只链接 authoritative PRD、plan、ADR、issue、commit、diff 或任务记录。
- 遵循项目已经确认的临时记录或 archive 约定，不假定存在通用的 planning、handoff 或 docs 目录。稳定结论应回到其事实 owner，不由本 skill 改写为长期项目文档。

本 skill 不创建、等待或管理 Codex 任务，也不充当 memory、project tracker 或通用 docs writer。

## 按需参考

已确认本次产物是 handoff，且至少有两条候选续接轨道时，读取 `references/parallel-splitting.md`。不要因为请求中出现“并行”“多个 agent”或“独立 session”就直接读取；正式 task 创建和当前会话 subagent 编排不属于本 reference。

## 边界

- 为新的独立工作定义目标：使用 `goal-framer`。
- 从目标合约或明确初始 prompt 创建正式 Codex task：使用 `codex-task-create`。
- 用户把新工作的 bootstrap 称为 handoff，不会改变上述边界；明确没有续接关系时不激活本 skill。
- 继续或读取已有 Codex task：使用 native task history 和 `codex-task-manage`。
- 项目持久化的 owner、落点或生命周期不明确：先使用 `durable-context-sync`。
- 把结果带回当前会话的并行执行：使用平台 subagent / delegation 能力。
- 只有需要传递当前未完成工作的现场状态时，才使用本 skill。

## 输出契约

交接内容包含：

- **目标**：下个 session 要继续完成的既定目标。
- **当前状态**：已经做了什么，仓库/分支/文件处于什么状态。
- **关键上下文**：必须知道的约束、决策和术语。
- **引用**：相关文件路径、URL、commit、PR、计划或文档。
- **下一步**：按执行顺序列出可操作任务。
- **建议技能**：下个 Agent 应加载哪些 skill。

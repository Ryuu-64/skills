---
name: handoff
description: "Use only when the user explicitly requests, or an entry skill has established the need for, a portable continuation handoff for unfinished current-session work, including a split into multiple continuation packages or persisted handoff notes. Produces continuation context without redefining the goal or creating Codex tasks. Do not activate merely because new work will run in another task or session; prefer goal-framer for a new execution contract and codex-task-create for task creation."
metadata:
  version: "1.2.0"
  source: "Adapted from mattpocock/skills (MIT)"
  tags: "productivity, handoff, context, session"
---

# Handoff

为同一项未完成工作生成一份让新 Agent 能接续现场的交接包。新工作仅仅要在另一个 task、session 或 agent 中执行，不足以激活本 skill；这种情况应使用目标合约和任务创建能力。

默认保存到新的临时 Markdown 文件；当用户或入口 skill 要求 inline 时，直接返回交接内容，不写文件。只有已经确认产物是 handoff，且确实存在至少两条独立续接轨道时，才生成多份 handoff。

## 最小流程

1. 确认请求是在续接当前未完成工作，而不是启动一项新的独立工作。
2. 记录下个 session 要继续的既定目标；用户传了参数时，以参数作为交接焦点。
3. 总结当前状态、已完成工作、未完成工作和阻塞。
4. 引用已有产出物，不重复复制 PRD、plan、ADR、issue、commit 或 diff。
5. 记录关键路径、相关文件、命令输出结论和未验证风险。
6. 建议下个 session 应该使用的 skill。
7. 按请求输出 inline 内容或 Markdown 文档；写文件前确认目标不存在，避免覆盖。

用户要求项目内持久保存时，先识别项目现有 docs 结构，再写入合适的 planning handoff 目录。本 skill 不创建、等待或管理 Codex 任务。

## 按需参考

已确认本次产物是 handoff，且至少有两条候选续接轨道时，读取 `references/parallel-splitting.md`。不要因为请求中出现“并行”“多个 agent”或“独立 session”就直接读取；正式 task 创建和当前会话 subagent 编排不属于本 reference。

## 边界

- 为新的独立工作定义目标：使用 `goal-framer`。
- 从目标合约或明确初始 prompt 创建正式 Codex task：使用 `codex-task-create`。
- 把结果带回当前会话的并行执行：使用平台 subagent / delegation 能力。
- 只有需要传递当前未完成工作的现场状态时，才使用本 skill。

## 输出契约

交接文档包含：

- **目标**：下个 session 要继续完成的既定目标。
- **当前状态**：已经做了什么，仓库/分支/文件处于什么状态。
- **关键上下文**：必须知道的约束、决策和术语。
- **引用**：相关文件路径、URL、commit、PR、计划或文档。
- **下一步**：按执行顺序列出可操作任务。
- **建议技能**：下个 Agent 应加载哪些 skill。

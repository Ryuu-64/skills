---
name: handoff
description: "Use when the user wants a portable handoff package or document for another agent session, explicitly split follow-up work into independent handoff tracks, or preserve handoff notes in project docs. Compact the current conversation into inline or Markdown handoff material without creating or messaging Codex tasks. Prefer codex-task-dispatch when the requested outcome includes actually creating a new top-level Codex task."
metadata:
  version: "1.0.0"
  source: "Adapted from mattpocock/skills (MIT)"
  tags: "productivity, handoff, context, session"
---

# Handoff

生成一份让全新 Agent 能接续当前工作的交接包。默认保存到新的临时 Markdown 文件；当用户或入口 skill 要求 inline 时，直接返回交接内容，不写文件。只有用户明确要求并行拆分时，才生成多份 handoff。

## 最小流程

1. 明确下个 session 要继续的目标；用户传了参数时，以参数作为焦点。
2. 总结当前状态、已完成工作、未完成工作和阻塞。
3. 引用已有产出物，不重复复制 PRD、plan、ADR、issue、commit 或 diff。
4. 记录关键路径、相关文件、命令输出结论和未验证风险。
5. 建议下个 session 应该使用的 skill。
6. 按请求输出 inline 内容或 Markdown 文档；写文件前确认目标不存在，避免覆盖。

用户要求项目内持久保存时，先识别项目现有 docs 结构，再写入合适的 planning handoff 目录。本 skill 不创建、等待或管理 Codex 任务。

## 按需参考

用户明确要求并行拆分、拆成多份 handoff 或分给多个 agent 时，读取 `references/parallel-splitting.md`。

## 输出契约

交接文档包含：

- **目标**：下个 session 要完成什么。
- **当前状态**：已经做了什么，仓库/分支/文件处于什么状态。
- **关键上下文**：必须知道的约束、决策和术语。
- **引用**：相关文件路径、URL、commit、PR、计划或文档。
- **下一步**：按执行顺序列出可操作任务。
- **建议技能**：下个 Agent 应加载哪些 skill。

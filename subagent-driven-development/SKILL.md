---
name: subagent-driven-development
description: "Use when executing an already-approved implementation plan with independent tasks in the current session, or when a batch plan has multiple independent files/subsystems and Codex should proactively propose subagent delegation. Dispatches a fresh subagent per task after user authorization, with spec compliance review before code quality review after each task. Prefer this over handoff when the work stays in the current session."
compatibility: "Requires subagent/delegation capability. Not available on all platforms — check before using."
metadata:
  version: "1.0.1"
  source: "Adapted from obra/superpowers (MIT)"
  tags: "workflow, delegation, quality, engineering"
---

# Subagent-Driven Development

按已批准的实现计划执行：每个任务派一个全新的实现子 Agent；每个任务完成后先做规格合规审查，再做代码质量审查。

## 何时使用

主动建议入口：

- 当任务已有用户批准的分批/实现计划，且下一批包含多个相对独立的文件、模块、子系统或验收点时，主动向用户建议使用 subagent 并行/委托处理。
- 在 Codex 中，除非用户已经在当前线程授予持续使用 subagent 的许可，否则只建议并等待确认；确认后再派生子 Agent。
- 用户确认一次“这批/这个计划可以用 subagent”后，可按本 skill 的连续执行规则推进，不必在同一计划的每个任务之间重复询问。

只在同时满足这些条件时使用：

1. 已有实现计划。
2. 计划中的任务基本独立。
3. 工作留在当前会话内。
4. 当前平台有子 Agent / 委托能力。
5. 当前平台规则允许委托；在 Codex 中，用户必须明确确认使用 sub-agent / delegation / parallel agent work，或已在当前线程授予持续许可。

如果任务紧耦合，手动执行。跨会话交接时用 `handoff`。

## 核心协议

- 一次只推进一个实现任务。
- 给子 Agent 的消息必须包含任务全文、边界、上下文和验收标准。
- 子 Agent 返回成功不算完成；两阶段审查通过才算完成。
- 规格合规审查先于代码质量审查。
- 审查发现问题时，回到同一个实现子 Agent 修复，再复审。
- 当前任务存在开放问题时，不进入下一个任务。

## 最小流程

1. 读取计划，一次性提取全部任务和必要上下文。
2. 为当前任务派发实现子 Agent。
3. 处理子 Agent 的 `NEEDS_CONTEXT` / `BLOCKED` / `DONE_WITH_CONCERNS` 状态。
4. 实现完成后，派发规格合规审查子 Agent。
5. 规格通过后，派发代码质量审查子 Agent。
6. 任一审查发现问题，都让实现子 Agent 修复并重新审查。
7. 当前任务通过两阶段审查后标记完成，再进入下一个任务。
8. 全部任务完成后做整体审查和收尾验证。

## 连续执行

用户批准计划后持续推进，不在任务之间反复征求许可。只在这些情况停下：

- 出现无法自行消除的阻塞。
- 存在真正阻止继续推进的歧义。
- 所有任务已完成。

## Related

- `references/task-states.md`
- `references/review-loop.md`
- `references/anti-patterns.md`
- `references/platform-prerequisites.md`
- `references/model-selection.md`
- `references/example-workflow.md`

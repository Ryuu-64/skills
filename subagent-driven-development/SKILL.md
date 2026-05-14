---
name: subagent-driven-development
description: "Use when executing an already-approved implementation plan with tasks that can be handled independently inside the current session. Dispatches a fresh subagent per task and runs spec review before code-quality review. Prefer this over handoff or manual execution when the work is decomposed but still belongs in one ongoing session."
compatibility: "Requires subagent/delegation capability. Not available on all platforms — check before using."
metadata:
  version: "1.0.0"
  source: "Adapted from obra/superpowers (MIT)"
  tags: "workflow, delegation, quality, engineering"
---

# Subagent-Driven Development

按计划执行：每个任务派一个全新子 Agent，任务完成后先做规格合规审查，再做代码质量审查。

核心原则：

- 每个任务都用全新子 Agent，避免上下文污染。
- 委托前把任务文本和必要上下文一次给全，不要让子 Agent 自己去拼计划。
- 每个任务必须经过两阶段审查：先规格，再质量。
- 用户已经批准计划后，持续执行直到全部完成；只有真正阻塞时才停下来。

## 何时使用

决策流程：

1. 有实现计划？→ 没有 → 先手动执行或头脑风暴
2. 任务基本独立？→ 不是（紧耦合）→ 手动执行
3. 在当前会话中？→ 不是（跨会话）→ 用并行会话执行
4. → 是 → Subagent-Driven Development

## 最小流程

1. 读取计划，提取全部任务及其完整上下文。
2. 逐任务派发实现子 Agent。
3. 实现完成后派发规格审查子 Agent。
4. 规格通过后派发代码质量审查子 Agent。
5. 任一审查发现问题，都回到实现子 Agent 修复，再重新审查。
6. 每个任务通过两阶段审查后再标记完成。
7. 全部任务结束后做一次整体审查，再结束分支工作。

## 执行规则

- 一次只推进一个实现任务，不并行派发多个写代码的子 Agent。
- 委托消息里必须包含任务全文、边界、上下文和验收标准。
- 规格审查通过前，不进入代码质量审查。
- 任何开放问题都不能带到下一个任务。
- 子 Agent 报告成功不算完成，只有审查通过才算完成。

## 失败处理

- 子 Agent 需要上下文：补上下文后重新派发，不要让它自己猜。
- 子 Agent 被阻塞：改变条件后再重试，例如补上下文、换更强模型、拆小任务。
- 审查发现问题：由实现子 Agent 修复，再由审查子 Agent 复审。
- 如果阻塞来自计划本身而不是实现细节，向用户上报。

## 前提条件

此 Skill 需要以下能力：
- 子 Agent / 任务委托机制
- 实现计划（每个任务有明确的规格说明）
- VCS 访问（用于提交和 diff 检查）

不同 Agent 平台的委托机制不同。在 Hermes 中使用 `delegate_task`（如可用），在 Claude Code 中使用 Task tool，在 Codex 中使用 sub-agent。

## Related

- `references/model-selection.md`
- `references/task-states.md`
- `references/review-loop.md`
- `references/example-workflow.md`
- `references/anti-patterns.md`

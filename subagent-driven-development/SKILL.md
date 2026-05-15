---
name: subagent-driven-development
description: "Use when executing an already-approved implementation plan with independent tasks in the current session. Dispatches a fresh subagent per task, with spec compliance review before code quality review after each task. Prefer this over handoff when the work stays in the current session."
compatibility: "Requires subagent/delegation capability. Not available on all platforms — check before using."
metadata:
  version: "1.0.0"
  source: "Adapted from obra/superpowers (MIT)"
  tags: "workflow, delegation, quality, engineering"
---

# Subagent-Driven Development

按计划执行：每个任务派一个全新的子 Agent；每个任务完成后都先做规格合规审查，再做代码质量审查。

为什么用子 Agent：

你把任务委托给具备隔离上下文的专门 Agent。你需要精确构造它们的指令和上下文，让它们只聚焦当前任务并成功交付。它们不应该继承你当前会话的上下文或历史；你要亲手提供完成任务所需的一切。这也能把你自己的上下文留给协调、审查和集成工作。

核心原则：每个任务都用全新子 Agent + 每个任务后都做两阶段审查（先规格，后质量） = 更高质量、更快迭代。

连续执行：用户一旦批准计划，就持续执行，不要在任务之间停下来征求许可或做无意义的进度请示。只有三种情况可以停下：
- 出现你无法自行消除的阻塞
- 存在真正阻止继续推进的歧义
- 所有任务都已完成

## 何时使用

决策流程：

1. 有实现计划？→ 没有 → 先手动执行或头脑风暴
2. 任务基本独立？→ 不是（紧耦合）→ 手动执行
3. 在当前会话中？→ 不是（跨会话）→ 用并行会话工作流
4. → 是 → Subagent-Driven Development

相对并行会话工作流，这个 skill 的区别是：
- 留在当前会话内，不切换上下文
- 每个任务都用全新子 Agent，避免上下文污染
- 每个任务后自动进入两阶段审查
- 可以连续推进，不需要每个任务都等人类确认

## 最小流程

1. 读取计划，一次性提取全部任务的完整文本和必要上下文。
2. 为当前任务派发实现子 Agent，直接提供任务全文、上下文和验收标准。
3. 子 Agent 如有问题，先回答并补上下文，再让它继续。
4. 实现完成后，派发规格合规审查子 Agent。
5. 规格审查通过后，派发代码质量审查子 Agent。
6. 任一审查发现问题，都回到同一个实现子 Agent 修复，再重新审查。
7. 当前任务通过两阶段审查后才标记完成，再进入下一个任务。
8. 全部任务结束后，再做一次整体审查并完成收尾。

## 执行规则

- 一次只推进一个实现任务，不并行派发多个写代码的子 Agent。
- 委托消息里必须包含任务全文、边界、上下文和验收标准，不要让子 Agent 自己去读计划再拼上下文。
- 规格审查通过前，不进入代码质量审查。
- 任何开放问题都不能带到下一个任务。
- 子 Agent 报告成功不算完成，只有审查通过才算完成。
- 子 Agent 的自审不能替代正式审查。

## 失败处理

- 子 Agent 需要上下文：补足缺失信息后重新派发，不要让它自己猜。
- 子 Agent 被阻塞：改变条件后再重试，例如补上下文、换更强模型、拆小任务。
- 审查发现问题：由实现子 Agent 修复，再由审查子 Agent 复审。
- 如果阻塞来自计划本身而不是实现细节，向用户上报。

## 红旗

绝不要：

- 跳过规格审查或代码质量审查
- 在审查还有开放问题时继续往下推进
- 并行派发多个实现子 Agent
- 让子 Agent 自己去读计划文件，而不是直接给它任务全文
- 省略场景上下文，让子 Agent 不知道任务在整体里的位置
- 忽略子 Agent 的问题，催它在信息不完整时开工
- 在规格审查未通过前就开始代码质量审查
- 在当前任务仍有开放问题时切到下一个任务

如果子 Agent 提问题：

- 清楚、完整地回答
- 必要时补更多上下文
- 回答完再让它继续

如果审查发现问题：

- 由同一个实现子 Agent 修复
- 由同一个审查角色重新审查
- 重复直到通过，不跳过复审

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

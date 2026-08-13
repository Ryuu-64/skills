---
name: tdd
description: "Use when the user wants test-first implementation of a feature or fix, explicitly asks for TDD/red-green-refactor, or needs behavior coverage designed before coding. Runs a red-green-refactor loop with public-interface tests. Prefer diagnose when root cause is unknown, verification-before-completion when tests are only evidence for a status claim, and review-server-side-change-risk when judging server-side endpoint risk."
metadata:
  version: "1.3.0"
  source: "Adapted from mattpocock/skills (MIT)"
  tags: "testing, tdd, code-quality, workflow"
---

# TDD

用 red-green-refactor 循环交付行为变化。本 skill 负责测试先行的实现循环和行为覆盖规划；不负责未知根因诊断、仅为完成声明补测试证据，或服务端风险审查。

必须累积加载 references。任何 TDD 实现都必须先读核心循环；满足其他条件时，再逐项追加对应 reference。

| 条件 | 读取 |
|---|---|
| 任何 TDD 实现 | 必须读取[核心循环](references/core-cycle.md) |
| 规划较大功能、业务规则覆盖、边界、状态或失败路径 | 必须追加读取[业务规则覆盖](references/business-rule-coverage.md) |
| 无法确定下一个小型端到端行为，或工作正滑向测试与实现的水平批处理 | 必须追加读取[垂直切片](references/vertical-slices.md) |
| 测试 seam 不清楚、测试依赖实现细节，或行为未变但重构导致测试失败 | 必须追加读取[好测试与坏测试](references/tests.md) |
| 需要隔离依赖或选择 test double | 必须追加读取[Mock](references/mocking.md) |
| 稳定接口不清楚，或设计难以测试 | 必须追加读取[接口设计](references/interface-design.md) |
| 模块边界过浅或暴露过多实现 | 必须追加读取[深模块](references/deep-modules.md) |
| 所有目标行为均为 GREEN，且有必要清理实现 | 必须追加读取[重构](references/refactoring.md) |

---
name: grill
description: "Use when the user wants to stress-test a plan, design, or implementation approach through one-question-at-a-time interrogation. Prefer this over grill-with-docs when the outcome does not need project documentation updates."
compatibility: "Requires codebase access when claims can be verified locally"
metadata:
  version: "1.0.0"
  source: "Adapted from mattpocock/skills (MIT)"
  tags: "planning, design-review, interrogation"
---

狠狠审讯我关于这个计划的每一个方面，直到我们达成共识。遍历设计树的每一个分支，逐个解决决策之间的依赖关系。

## 审讯协议

所有操作即时执行，不攒批。

- 先找当前计划里最影响方向的未决问题。
- 一次只推进一个问题，直到当前分支得到清晰答案。
- 每个问题必须包含你的推荐答案和理由。
- 可由代码库、现有文档、配置或测试回答的问题，直接验证。
- 用户回答后，更新当前结论，再进入下一个最关键问题。

## 输出

审讯结束时，给出：

- 已确认的决策
- 仍未解决的风险
- 推荐的下一步

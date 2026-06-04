---
name: grill
description: "Use when the user wants to challenge, review, or refine a plan, design, or implementation approach by resolving one decision point at a time with options, tradeoff analysis, and a recommended default. Prefer this over grill-then-docs when the user does not want the combined docs workflow."
metadata:
  version: "1.0.0"
  source: "Adapted from mattpocock/skills (MIT)"
  tags: "planning, design-review, decision-analysis"
---

审查方案，直到关键决策达成共识。每次回复只推进一个决策点，并给出这个决策点的候选、取舍、推荐和一个确认问题。

## 决策协议

所有操作即时执行，不攒批。

- 先选出当前最影响方向的一个未决决策点。
- 只输出这个决策点；其他后续问题只在内部排队，等用户回答后再推进。
- 一次只推进一个决策点，直到当前分支得到清晰答案。
- 每个决策点都必须给出一个默认推荐；证据不足时，给出带条件的临时推荐，并说明需要用户确认的前提。
- 可由代码库、现有文档、配置或测试回答的问题，直接验证。
- 用户回答后，更新当前结论，再进入下一个最关键问题。

## 单轮输出契约

每次回复必须只包含当前一个决策点，并按这个顺序输出：

1. 决策点：一句话说明现在要决定什么。
2. 候选：给出多个互斥选项；如果只有一个合理选项，说明为什么其他选项不成立。
3. 取舍：分析每个选项的收益、代价、风险或依赖。
4. 推荐：明确推荐一个默认选项，说明它为什么优于其他候选，并逐个说明为什么不选其他候选；不能只说“都可以”。
5. 问题：只问一个确认或选择问题，格式优先为“我建议选 A；你接受 A，还是改选 B/C？”

问题不能只是一句开放式追问，也不能只列候选让用户自己选。它必须带着候选、分析和推荐出现。不要在同一次回复里列出下一批 grill 问题。

## 输出

当用户表示结束、方案已足够收敛，或继续追问收益很低时，给出：

- 已确认的决策
- 仍未解决的风险
- 推荐的下一步

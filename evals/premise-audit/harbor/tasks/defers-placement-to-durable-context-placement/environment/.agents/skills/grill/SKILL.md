---
name: grill
description: "Use when the user wants to challenge, review, or refine a plan, design, or implementation approach by resolving blocking decision points with options, tradeoff analysis, and a recommended default. It defaults to one decision point at a time, but may batch small independent low-risk decision points. When stable conclusions must be preserved in docs, finish the decision pass first, then use durable-context-placement or durable-docs-writing as appropriate."
metadata:
  version: "1.2.0"
  source: "Adapted from mattpocock/skills (MIT)"
  tags: "planning, design-review, decision-analysis"
---

审查方案，直到关键决策达成共识。默认每次回复只推进一个阻塞性决策点；当多个决策点同层、低风险、互不阻塞且可短答时，可以小批量推进。

## 决策协议

所有操作即时执行，不盲目攒批。

- 先内部列出候选未决点，并判断阻塞关系：如果某个答案会改变其他问题的候选、权重、推荐或边界，它就是阻塞点。
- 有阻塞点时，先选出当前最影响方向的一个未决决策点，只输出这个决策点；其他后续问题只在内部排队，等用户回答后再推进。
- 没有阻塞关系，且多个点同层、低风险、可短答时，可以一次输出 2-3 个独立决策点；需要更高吞吐时最多 5 个。
- 准备批量输出前，读取 `references/batching.md` 并按其中的独立性检查、输出模板和回退规则执行。
- 每个决策点都必须给出一个默认推荐；证据不足时，给出带条件的临时推荐，并说明需要用户确认的前提。
- 可由代码库、现有文档、配置或测试回答的问题，直接验证。
- 当决策是在具体技术、框架、库、协议、数据库、云服务或工具之间选型，且推荐依赖当前外部事实或项目专属的性能、运维、兼容、迁移证据时，读取 `references/technology-selection-evidence.md`。普通方案取舍不要读取它。
- 证据型选型默认单点推进；证据不足时不能给无条件 `adopt`，应降级为 `trial`、`assess` 或 `caution`，并指出收敛决定所需的最小证据或 spike。
- 用户回答后，更新当前结论，再重新判断下一轮应单点推进还是批量推进。

## 单轮输出契约

单点推进时，每次回复只包含当前一个决策点，并按这个顺序输出：

1. 决策点：一句话说明现在要决定什么。
2. 候选：给出多个互斥选项；如果只有一个合理选项，说明为什么其他选项不成立。
3. 取舍：分析每个选项的收益、代价、风险或依赖。
4. 推荐：明确推荐一个默认选项，说明它为什么优于其他候选，并逐个说明为什么不选其他候选；不能只说“都可以”。
5. 问题：只问一个确认或选择问题，格式优先为“我建议选 A；你接受 A，还是改选 B/C？”

问题不能只是一句开放式追问，也不能只列候选让用户自己选。它必须带着候选、分析和推荐出现。单点推进时，不要在同一次回复里列出后续 grill 问题。

## 批量输出契约

批量推进只用于通过独立性检查的小批量决策点。批量回复必须：

- 先按 `references/batching.md` 确认这些决策点同层且互不阻塞。
- 每个决策点都包含候选、关键取舍和推荐默认值。
- 提供短回答格式，例如“接受默认”或 `1A 2B 3A`。
- 一旦用户回答暴露新的上层约束、依赖或困惑，下一轮回到单点推进。

## 输出

当用户表示结束、方案已足够收敛，或继续追问收益很低时，给出：

- 已确认的决策
- 仍未解决的风险
- 推荐的下一步

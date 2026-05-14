# Routing

`description` 和职责边界决定这个 skill 会不会被正确加载。

## 先回答三问

1. 这个 skill 的唯一职责是什么？
2. 它和最相近的 skill 分界线是什么？
3. 新规则应该写在这里，还是写进相邻 skill / references？

如果第 2 问答不上来，说明还没拆对。

## description 最低要求

一个合格的 `description` 至少要让 Agent 同时知道三件事：

1. **什么时候用**：触发条件 / 症状 / 任务场景
2. **做什么**：进入这个 skill 后会解决什么问题
3. **边界在哪**：它为什么优先于相邻 skill

推荐公式：

```yaml
description: "Use when <trigger>. <what it does>. Prefer this over <adjacent skill> when <boundary>."
```

## 典型拆法

| 类型 | 该负责什么 | 不该负责什么 |
|------|-----------|-------------|
| **入口/编排 skill** | 什么时候进入、调用哪些子 skill、最小流程 | 复制执行细则 |
| **执行 skill** | 单一协议或判断 | 承担总编排职责 |
| **工具选择 skill** | 什么时候用某种输出形式或工具 | 顺手承载项目流程规则 |

## 铁律

- 入口 skill 不复制规则
- 执行 skill 不偷长编排
- 同一条规则只保留一个真相来源

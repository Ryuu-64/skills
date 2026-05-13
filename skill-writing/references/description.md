# Description

`description` 是 Agent 判断是否加载 skill 的主入口。

## 最低要求

一个合格的 `description` 至少要让 Agent 同时知道三件事：

1. **什么时候用** — 触发条件 / 症状 / 任务场景
2. **做什么** — 进入这个 skill 后会解决什么问题
3. **边界在哪** — 它为什么优先于相邻 skill

## 推荐公式

```yaml
description: "Use when <trigger>. <what it does>. Prefer this over <adjacent skill> when <boundary>."
```

## 对比示例

```yaml
# ❌ BAD：太宽泛，只写主题
description: "For research and writing."

# ❌ BAD：知道主题，不知道触发和边界
description: "Use when maintaining a knowledge base."

# ✅ GOOD：触发 + 动作
description: "Use when new information must be verified against current external sources. Verifies claims with independent evidence and labels the result."

# ✅ BETTER：触发 + 动作 + 边界
description: "Use when a task depends on recent or unstable external facts. Verifies claims with current sources and labels the output. Prefer this over curate-wiki when the main uncertainty is factual correctness rather than where to store the result."
```

## 额外原则

- 以 `Use when...` 开头
- 只写触发条件，不总结整个工作流
- 写症状和场景，不只写主题名
- 需要时显式写出和相邻 skill 的边界

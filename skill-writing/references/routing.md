# Routing

职责决定“该不该存在”，`description` 决定“会不会被加载”。先定边界，再写措辞。

## 四个输入

1. **唯一职责**：这个 skill 只改变哪类 Agent 行为？
2. **正例**：用户会怎样提出应激活的请求？
3. **负例**：哪些相似请求不应激活？应去哪个相邻 skill？
4. **产出**：激活后提供什么判断、协议或结果？

答不出负例，说明边界未拆清。

## description 最低要求

```yaml
description: "Use when <trigger>. <action or outcome>. Prefer <adjacent skill> when <necessary boundary>."
```

- **trigger**：用户意图、任务状态或症状；不要只列主题词。
- **action/outcome**：本 skill 加载后解决什么。
- **boundary**：仅在相邻 skill 容易混淆时加入。
- **workflow**：留在正文，不进入 description。

## Routing cases

至少写：

- 2 个应激活的真实表达；
- 2 个不应激活但词汇相近的表达；
- 每个相邻 skill 各 1 个边界案例；
- description 或职责变化后，把这些案例纳入 eval suite。

只有命中正例不够。漏触与误触都算 routing 回归。

## 常见分界

| 类型 | 负责 | 不负责 |
|---|---|---|
| 设计/质量 skill | 职责、routing、协议、验证证据 | 初始化、生成平台文件 |
| 脚手架/生成 skill | 目录、资源、metadata、模板 | 替用户决定质量边界 |
| 编排 skill | 进入条件、子流程选择、最小顺序 | 复制执行 skill 的细则 |
| 执行 skill | 单一协议或判断 | 承担总编排 |

同一条规则只保留一个真相来源。边界用职责表达，不用“目录里有没有某个文件”表达。

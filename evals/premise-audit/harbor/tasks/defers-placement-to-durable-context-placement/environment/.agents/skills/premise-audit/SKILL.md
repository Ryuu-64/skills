---
name: premise-audit
description: "Use when a proposed problem, mechanism, success metric, or scope may be assumed rather than evidenced, especially before committing to a high-cost, irreversible, or repeatedly patched change. Produces an evidence-calibrated premise map and a disposition: proceed, reframe, gather evidence, or stop. Prefer grill for choosing among an already-valid decision set, diagnose for an observed failure with an unknown cause, and zoom-out for a local code-context map. 中文触发：审查题目、旧机制或成功标准是不是本身就错了。"
metadata:
  version: "1.0.0"
  source: "Original by Ryuu"
  tags: "premise, problem-framing, assumptions, evidence, decision"
---

# Premise Audit

唯一职责：在承诺继续解决一个既定问题、沿用一个既定机制或扩大一个既定范围前，审查问题定义、目标—机制因果链和关键前提是否有足够证据；不负责实现、方案选型、根因诊断或代码建图。

## 激活与不激活

当用户明确要求审题、质疑旧机制、检查“是不是在解决错误问题”，或出现以下信号时激活：

- 请求只给出手段，没有可观察的目标；
- 同一机制同时被当作问题原因和默认解法，但因果证据缺失；
- 补丁反复叠加、范围不断扩张、证据互相冲突，或即将发生高成本/难回退动作；
- 新证据可能改变已接受需求的行为、验收或风险。

以下情况不激活：

- 已观察到真实故障而根因未知：用 `diagnose`。
- 已确认问题与候选集合，只需要取舍和推荐：用 `grill`。
- 只需解释局部代码在系统中的位置：用 `zoom-out`。
- 只需选择稳定结论的 owner 或落点：用 `durable-context-placement`。
- 低风险、可逆、因果链已有充分证据的普通执行；若用户仍明确请求审计，输出 `not-applicable` 并说明证据。

## 默认协议

默认只读，不写代码、不改需求、不启动实验性业务改动。先形成下列最小地图，再决定是否需要后续工作。

1. **锁定对象。** 写出当前要改善的可观察结果、被假定的机制、决策时点和不可触碰边界。
2. **拆开主张。** 区分已知事实、假设、推断、用户决定和未知；机制名称不是问题定义，任务标题不是证据。
3. **找关键前提。** 优先列出一旦为假就会改变处置的高影响、低证据前提。每条前提写支持证据、反证或缺口，不能用权威、紧急程度或实现成本补证据。
4. **比较替代路径。** 至少比较 `keep`、`simplify/remove`、`alternate mechanism`、`gather evidence`；不要求每条路径都有新方案。
5. **定义区分证据。** 为最关键前提提出最小观察、查询、试验或外部事实，说明什么结果会支持、推翻或保持未知。不能区分竞争解释的材料只算相关，不算证明。
6. **给出处置并路由。** 只可选择 `proceed`、`reframe`、`evidence-needed`、`stop` 或 `not-applicable`。把已知故障交给 `diagnose`，已有效的方案选择交给 `grill`。

## 输出契约

```text
Premise status: supported | challenged | unknown | not-applicable
Outcome: <要改变的可观察结果>
Mechanism: <正被假定为原因或解法的机制>
Critical assumptions:
- <assumption>: supported | contradicted | unknown — <evidence or gap>
Alternatives: keep | simplify/remove | alternate mechanism | gather evidence
Discriminating evidence: <最小会改变处置的观察或测试>
Disposition: proceed | reframe | evidence-needed | stop | not-applicable
Route: <next owner or none>
```

证据不足时，`unknown` 和 `evidence-needed` 是正确结果。不得把“可能有问题”写成已证明的反证，也不得为了凑出建议而发明用户、运行、成本或效果数据。

## 已接受需求与权限

- 发现新证据会改变已接受需求时，保留原需求身份和证据，输出 `reframe` 或 `evidence-needed`，并路由到拥有产品/范围决定权的一方；本 skill 不静默改写 accepted baseline。
- 用户授权实现不等于授权跳过本审计的证据边界。紧急情况可以缩小区分证据，但不能把未知改成已证实。
- 审计结论本身不是实现、删除、发布或外部写入授权。后续动作沿用原有授权和相邻 skill 的协议。

## 边界

- `grill` 从一个有效决策点出发，比较候选和取舍；本 skill 先判断这个决策点、目标或机制是否值得成立。
- `diagnose` 从一个已观察故障出发，证明根因；本 skill 可以发现“故障叙述可能框错”，但不替代重现、假设和 probe。
- `zoom-out` 只提供代码关系证据；它可为本 skill 的前提提供输入，不评价前提本身。
- `durable-context-placement` 只为稳定结论选择权威 owner 和落点；本 skill 不沉淀正文。
- 长期产品价值、优先级或 accepted requirement revision 由 `product-partner` 决定；本 skill 只交出可复核的冲击证据。

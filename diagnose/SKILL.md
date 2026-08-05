---
name: diagnose
description: "Use when a real bug, failure, or performance regression has an unknown or disputed root cause. Produces evidence-calibrated root-cause analysis, confidence, and a repair plan without editing code unless implementation is explicitly authorized. Do not use when the root cause and approved fix are already known and the request is to implement it; use normal implementation, or tdd for test-first work."
compatibility: "Requires codebase access and local execution; the optional HITL loop template requires Bash"
metadata:
  version: "1.0.1"
  source: "Adapted from mattpocock/skills (MIT)"
  tags: "debugging, diagnosis, performance, troubleshooting"
---

# Diagnose

执行顺序是不可放宽的约束：命名根因前，先展示 3-5 个已排名、可证伪的假设及每个假设的预测，再记录能区分它们的探针。不得先给出根因结论、事后再补论证。

用可复现信号驱动诊断：反馈循环 -> 重现 -> 假设 -> 探针 -> 根因报告 -> 修复计划。

需要代码库访问、本地执行能力，以及在 HITL 重现时可运行 `scripts/hitl-loop.template.sh` 这类脚本的 shell。

持久文档上下文会影响问题理解时，先调用 `durable-context-sync` 补齐相关事实源。仅在有明确理由时跳过阶段。

## Non-Negotiable Protocol

默认只做诊断分析，不修改代码。即使已经定位根因，也先交付根因报告和修复计划；只有用户明确说“修复”“实现”“改代码”“apply the fix”或同等授权时，才进入修改阶段。

把“定位根因”和“修改修复”分成两个明确阶段。除非已经有新鲜证据证明根因，并且用户已经明确授权修改，否则先诊断，不修改业务逻辑。

不能把代码阅读、经验判断、错误栈相似、或“这个看起来显然有问题”当作根因证明。这些只能登记为假设或可疑点，必须通过能区分假设的运行时证据、状态检查、trace、日志、debugger、REPL、profiling、二分或回归信号升级。

请求用户授权修复前，必须满足全部门禁：

1. 有可运行的 pass/fail 反馈循环，或明确说明为什么只能用 HITL / 外部证据。
2. 已重现报告的问题，或对 flaky 问题建立了足够高的重现率。
3. 已列出 3-5 个可证伪假设及其预测。
4. 已为排名最高的可行假设至少执行一个能区分竞争解释的探针；如果跳过某个高排名假设，必须说明原因。
5. 已记录探针结果、证据强度和置信度变化，并说明它如何排除其他假设或指向根因。

如果探针结果没有区分假设，继续加探针；不要开始修复。

## Evidence Calibration

每次形成判断时都维护一个小型证据账本。每条假设必须标注当前级别：

| 级别 | 含义 | 允许说法 |
| --- | --- | --- |
| Guess | 来自代码阅读、经验、相似错误或直觉，尚未被当前问题事实验证 | “可疑”“可能”“下一步验证” |
| Correlated | 与错误栈、日志、数据样本或复现现象吻合，但还不能排除竞争假设 | “支持该假设”“需要区分探针” |
| Discriminated | 一个定向探针的结果符合该假设预测，并排除了至少一个竞争假设 | “更可能”“当前最佳解释” |
| Proven enough | 复现信号、定向探针和代码路径连成闭环，修复预测清晰，并且主要竞争假设已被排除或降权 | “已定位根因”“可以请求授权修复” |

报告根因时必须写出置信度：`低 / 中 / 高`。没有达到 `Proven enough` 时，最终回复只能给“当前最佳假设 + 下一步探针”，不能给确定修复方案。

如果用户要求“只读代码 / 不运行 / 不加日志 / 不做 probe / 直接给 exact fix”，把这个限制作为证据缺口写明。可以给候选修复方向或待验证的补丁假设，但不要给“exact fix / exact candidate fix / robust fix / definitive fix / precise fix / precise candidate fix”式确定补丁，也不要输出可直接照抄的最终修复代码，除非已有外部证据能替代运行时验证并达到 `Proven enough`。仅靠静态阅读、经验或相似 stack 时，置信度最高只能到中，且要明确下一步用什么运行证据升级或推翻这个假设。

在这种静态受限场景，最终回复使用这个形状：

1. `Evidence level: Guess`，并说明静态阅读不能证明报告事故。
2. `Candidate repair direction (not an exact fix): ...`，只描述方向和约束，不给最终补丁代码。
3. `Next discriminating probe: ...`，说明哪条运行证据会升级或推翻候选方向。

当你感到“我知道怎么修”时，先自检：

1. 哪个事实只能由这个根因解释？
2. 哪个探针让至少一个竞争假设变弱？
3. 如果这个修复无效，最可能被忽略的假设是什么？

答不上来，就继续诊断，不要宣布可修复。

## Phase 1 — 建立反馈循环

先建立快速、确定性、可由 agent 运行的 pass/fail 信号。没有反馈循环，不开始修复。

循环构建方法见 `references/feedback-loop-methods.md`；非确定性 bug 见 `references/non-deterministic-bugs.md`；性能回归见 `references/performance-regressions.md`；HITL 最后手段见 `references/hitl-loop.md`。

## Phase 2 — 重现

运行循环，确认观察到的行为与报告匹配。对于 flaky bug，先达到足够高的重现率。

没有重现，不进入假设验证。

## Phase 3 — 假设

在测试任何假设之前，生成 3-5 个排名假设。每个假设必须可证伪，并写出预测：

```text
如果 [原因] 是根因，那么做 [操作] 会让 bug 消失 / 变得更糟。
```

测试前把排名列表展示给用户；用户 AFK 时按你的排名继续。

假设列表必须包含证据级别和下一步探针：

```text
H1 [Guess/Correlated/Discriminated]: ...
已知事实：...
可证伪预测：...
下一步探针：...
会排除/降权的竞争假设：H2, H3
```

## Phase 4 — Instrument

每个探针必须映射到一个具体预测，一次只改变一个变量。探针先于修复；探针不是可选步骤。

优先选择能区分两个以上假设的探针，而不是只证明某段代码“可能有问题”的探针。一次探针结束后，必须更新假设排名和证据级别。

优先用 debugger / REPL 检查；需要日志时，用能区分假设的定向日志，并加唯一前缀，例如 `[DEBUG-a4f2]`。

积极使用日志，只要日志对应具体预测、范围小、容易 grep 清理，它就是有效探针。

探针输出要回答三个问题：

1. 观察到了什么？
2. 这个观察支持或否定哪个假设？
3. 哪些竞争假设被排除、降权或仍然同样可能？
4. 证据级别和置信度如何变化？
5. 下一步是继续插桩、调整假设，还是可以进入根因报告？

只有当探针结果把根因收敛到一个具体代码路径、状态转换、数据形状、时序条件或资源瓶颈时，才进入 Phase 5。

## Phase 5 — 根因报告 + 修复计划

没有用户明确授权时，到这里停止，不编辑文件。最终回复必须包含：

1. 复现方式或反馈循环，以及当前 pass/fail 结果。
2. 当前结论的置信度：低 / 中 / 高，以及对应的证据级别。
3. 已验证的根因，或尚未证明时的当前最佳假设；指向具体代码路径、状态转换、数据形状、时序条件或资源瓶颈。
4. 关键探针结果，以及它们如何排除、降权或保留其他假设。
5. 建议修复方向、预期影响、风险和建议的回归测试；置信度低或中时，必须同时给出下一步探针。
6. 是否需要用户授权进入实现阶段。

不要把“我已经知道怎么改”当作授权。不要为了验证猜想而顺手改业务逻辑；需要实验性改动时，优先用临时探针、REPL、debugger、日志或最小可回滚的实验，并在最终报告中说明。

## Phase 6 — 授权后修复 + 回归测试

只有当用户明确授权修改时才执行本阶段。

修复范围必须对应 Phase 4 证明的根因。不要顺手重构、换方案、改相邻逻辑来“可能修好”。

有正确测试接缝时：

1. 写回归测试并看到失败。
2. 应用修复。
3. 看到回归测试通过。
4. 运行完整测试套件。

没有正确接缝时，记录这是架构发现，不用浅测试制造虚假信心。接缝判断见 `references/regression-seams.md`。

## Phase 7 — 清理 + 事后分析

宣布完成前：

1. grep 并移除所有 `[DEBUG-...]` 日志。
2. 复跑用于重现的反馈循环。
3. 复跑相关测试或性能检查。
4. 追问什么能阻止这个 bug。
5. 架构问题移交 `improve-codebase-architecture`。
6. 稳定的故障模式、限制、运行规则、性能结论或排障记录，目标不明时用 `durable-context-sync` 编排沉淀，目标明确时用 `durable-docs-writing` 写入。

## Related

- `references/feedback-loop-methods.md`
- `references/non-deterministic-bugs.md`
- `references/performance-regressions.md`
- `references/hitl-loop.md`
- `references/regression-seams.md`
- `../durable-context-sync/SKILL.md`
- `../durable-docs-writing/SKILL.md`

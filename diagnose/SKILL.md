---
name: diagnose
description: "Use when a real bug, failure, or performance regression has an unknown or disputed root cause. Forces evidence-first debugging: establish a feedback loop, reproduce, rank falsifiable hypotheses, instrument or probe predictions, then report the proven root cause and proposed fix. Do not edit code unless the user explicitly asks for implementation after the diagnosis. Prefer this over tdd when finding the cause is harder than implementing a known fix."
metadata:
  version: "1.0.0"
  source: "Adapted from mattpocock/skills (MIT)"
  tags: "debugging, diagnosis, performance, troubleshooting"
---

# Diagnose

用可复现信号驱动诊断：反馈循环 -> 重现 -> 假设 -> 探针 -> 根因报告 -> 修复计划。

需要代码库访问、本地执行能力，以及在 HITL 重现时可运行 `scripts/hitl-loop.template.sh` 这类脚本的 shell。

项目 docs 会影响问题理解时，先调用 `project-docs-sync` 补齐相关上下文。仅在有明确理由时跳过阶段。

## Non-Negotiable Protocol

默认只做诊断分析，不修改代码。即使已经定位根因，也先交付根因报告和修复计划；只有用户明确说“修复”“实现”“改代码”“apply the fix”或同等授权时，才进入修改阶段。

把“定位根因”和“修改修复”分成两个明确阶段。除非已经有新鲜证据证明根因，并且用户已经明确授权修改，否则先诊断，不修改业务逻辑。

请求用户授权修复前，必须满足全部门禁：

1. 有可运行的 pass/fail 反馈循环，或明确说明为什么只能用 HITL / 外部证据。
2. 已重现报告的问题，或对 flaky 问题建立了足够高的重现率。
3. 已列出 3-5 个可证伪假设及其预测。
4. 已用日志、debugger、REPL、trace、断点、profiling、二分或其他定向探针验证至少一个预测。
5. 已记录探针结果，并说明它如何排除其他假设或指向根因。

如果探针结果没有区分假设，继续加探针；不要开始修复。

## Phase 1 — 建立反馈循环

先建立快速、确定性、可由 agent 运行的 pass/fail 信号。没有反馈循环，不开始修复。

循环构建方法、非确定性 bug、性能回归和 HITL 最后手段见 `references/`。

## Phase 2 — 重现

运行循环，确认观察到的行为与报告匹配。对于 flaky bug，先达到足够高的重现率。

没有重现，不进入假设验证。

## Phase 3 — 假设

在测试任何假设之前，生成 3-5 个排名假设。每个假设必须可证伪，并写出预测：

```text
如果 [原因] 是根因，那么做 [操作] 会让 bug 消失 / 变得更糟。
```

测试前把排名列表展示给用户；用户 AFK 时按你的排名继续。

## Phase 4 — Instrument

每个探针必须映射到一个具体预测，一次只改变一个变量。探针先于修复；探针不是可选步骤。

优先用 debugger / REPL 检查；需要日志时，用能区分假设的定向日志，并加唯一前缀，例如 `[DEBUG-a4f2]`。

积极使用日志，只要日志对应具体预测、范围小、容易 grep 清理，它就是有效探针。

探针输出要回答三个问题：

1. 观察到了什么？
2. 这个观察支持或否定哪个假设？
3. 下一步是继续插桩、调整假设，还是可以进入修复？

只有当探针结果把根因收敛到一个具体代码路径、状态转换、数据形状、时序条件或资源瓶颈时，才进入 Phase 5。

## Phase 5 — 根因报告 + 修复计划

没有用户明确授权时，到这里停止，不编辑文件。最终回复必须包含：

1. 复现方式或反馈循环，以及当前 pass/fail 结果。
2. 已验证的根因，指向具体代码路径、状态转换、数据形状、时序条件或资源瓶颈。
3. 关键探针结果，以及它们如何排除其他假设。
4. 建议修复方案、预期影响、风险和建议的回归测试。
5. 是否需要用户授权进入实现阶段。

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
6. 稳定的故障模式、限制、运行规则、性能结论或排障记录，用 `project-docs-sync` / `project-docs-writing` 沉淀。

## Related

- `references/feedback-loop-methods.md`
- `references/non-deterministic-bugs.md`
- `references/performance-regressions.md`
- `references/hitl-loop.md`
- `references/regression-seams.md`
- `../project-docs-sync/SKILL.md`
- `../project-docs-writing/SKILL.md`

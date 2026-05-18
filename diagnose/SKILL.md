---
name: diagnose
description: "Use when a real bug, failure, or performance regression has an unknown root cause. Prefer this over tdd when finding the cause is harder than implementing a known fix."
compatibility: "Requires codebase access, local execution, and a shell capable of running scripts such as scripts/hitl-loop.template.sh when human-in-the-loop reproduction is needed."
metadata:
  version: "1.0.0"
  source: "Adapted from mattpocock/skills (MIT)"
  tags: "debugging, diagnosis, performance, troubleshooting"
---

# Diagnose

用可复现信号驱动诊断：反馈循环 -> 重现 -> 假设 -> 探针 -> 修复 -> 回归测试 -> 清理。

项目 docs 会影响问题理解时，先调用 `project-docs-sync` 补齐相关上下文。仅在有明确理由时跳过阶段。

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

每个探针必须映射到一个具体预测，一次只改变一个变量。

优先用 debugger / REPL 检查；需要日志时，用能区分假设的定向日志，并加唯一前缀，例如 `[DEBUG-a4f2]`。

积极使用日志，只要日志对应具体预测、范围小、容易 grep 清理，它就是有效探针。


## Phase 5 — 修复 + 回归测试

有正确测试接缝时：

1. 写回归测试并看到失败。
2. 应用修复。
3. 看到回归测试通过。
4. 运行完整测试套件。

没有正确接缝时，记录这是架构发现，不用浅测试制造虚假信心。接缝判断见 `references/regression-seams.md`。

## Phase 6 — 清理 + 事后分析

宣布完成前：

1. grep 并移除所有 `[DEBUG-...]` 日志。
2. 追问什么能阻止这个 bug。
3. 架构问题移交 `improve-codebase-architecture`。
4. 稳定的故障模式、限制、运行规则、性能结论或排障记录，用 `project-docs-sync` / `project-docs-writing` 沉淀。

## Related

- `references/feedback-loop-methods.md`
- `references/non-deterministic-bugs.md`
- `references/performance-regressions.md`
- `references/hitl-loop.md`
- `references/regression-seams.md`
- `../project-docs-sync/SKILL.md`
- `../project-docs-writing/SKILL.md`

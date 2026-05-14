---
name: diagnose
description: "Use when a bug, failure, or performance regression is real but the root cause is still unknown, and you need a disciplined diagnosis loop: reproduce → minimise → hypothesise → instrument → fix → regression-test. Prefer this over tdd when the main challenge is finding the cause rather than implementing a known fix with test-first development."
compatibility: "Requires codebase access, local execution, and a shell capable of running scripts such as scripts/hitl-loop.template.sh when human-in-the-loop reproduction is needed."
metadata:
  version: "1.0.0"
  source: "Adapted from mattpocock/skills (MIT)"
  tags: "debugging, diagnosis, performance, troubleshooting"
---

仅在有明确理由时才跳过某个阶段。项目已有 docs 会影响问题理解时，先调用 `project-docs-sync` 补齐相关上下文；探索代码库时始终参考项目术语和已记录的决策。

---

## Phase 1 — 建立反馈循环

> **"这就是这个 skill 的核心。其他一切只是机械操作。"**

一个快速、确定性、可由 agent 运行的 pass/fail 信号就是一切。没有它，盯着代码看毫无价值。先建立循环，再谈分析。

循环构建方法、非确定性 bug 处理、性能回归分支和 HITL 最后手段见 `references/`。

---

## Phase 2 — 重现

运行循环。看到 bug 出现。

**确认：** 观察到的行为与报告匹配。可跨多次运行重现（或对于 flaky bug，达到足够高的重现率）。

> 没有重现不要继续。

---

## Phase 3 — 假设

在测试任何假设之前，生成 **3-5 个排名的假设**。单独假设生成会锚定在第一个合理的想法上。

每个假设必须**可证伪**——陈述它做出的预测：

> *"如果 [原因] 是根因，那么做 [操作] 会让 bug 消失 / 变得更糟。"*

如果你无法陈述预测，假设就是 vibe——丢弃或打磨它。

**在测试前把排名列表展示给用户。** 他们通常能用领域知识瞬间重新排名。不要阻塞——如果用户 AFK，按你的排名继续。

---

## Phase 4 — Instrument

每个探针必须映射到 Phase 3 中的一个**特定预测**。**一次只改变一个变量。**

优先使用 debugger / REPL 检查，其次是能区分假设的定向日志。不要把“全量打日志再 grep”当策略。

每个调试日志都用唯一前缀标记，例如 `[DEBUG-a4f2]`，便于在收尾阶段一次清理。

---

## Phase 5 — 修复 + 回归测试

**先写回归测试再修，但只在有正确的接缝时才写。**

### 什么是正确的接缝？
- 测试按照 bug 在调用点发生的**真实模式**执行。
- 如果唯一可用的接缝太浅（单调用者测试，但 bug 需要多个调用者；单元测试无法复制触发链），那里的回归测试给出虚假信心。

### 如果没有正确的接缝
- **这本身就是发现。** 记录下来。代码架构正在阻止锁定这个 bug。标记它，留给下一阶段。

### 如果有正确的接缝
1. 写回归测试 → 看到它失败。
2. 应用修复 → 测试现在通过。
3. 运行完整测试套件。

---

## Phase 6 — 清理 + 事后分析

**宣布完成前必须：**
- 移除所有 `[DEBUG-...]` 日志（一次 grep 扫描）。

**然后问：什么能阻止这个 bug？**
如果答案涉及架构变更（没有好的测试接缝、纠缠的调用者、隐藏的耦合），在修复上线后移交给 `improve-codebase-architecture` skill。

如果这次诊断产出了稳定的故障模式、限制、运行规则、性能结论或值得保留的排障记录：
- 调用 `project-docs-sync` 决定应该同步到哪份项目文档。
- 目标文档已明确但内容还不清楚时，再调用 `project-docs-writing` 把它写成可复用的项目文档。

> "你现在拥有比开始时更多的信息。"

## Related

- `references/feedback-loop-methods.md`
- `references/non-deterministic-bugs.md`
- `references/performance-regressions.md`
- `references/hitl-loop.md`
- `../project-docs-sync/SKILL.md`
- `../project-docs-writing/SKILL.md`

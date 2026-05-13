---
name: diagnose
description: "Use when the user says 'diagnose this', 'debug this', reports a bug, says something is broken/throwing/failing, or describes a performance regression. Disciplined diagnosis loop for hard bugs and performance regressions: reproduce → minimise → hypothesise → instrument → fix → regression-test."
compatibility: "Requires codebase access, local execution, and a shell capable of running scripts such as scripts/hitl-loop.template.sh when human-in-the-loop reproduction is needed."
metadata:
  version: "1.0.0"
  source: "Adapted from mattpocock/skills (MIT)"
  tags: "debugging, diagnosis, performance, troubleshooting"
---

仅在有明确理由时才跳过某个阶段。探索代码库时始终参考项目的领域术语表和 ADR。

---

## Phase 1 — 建立反馈循环

> **"这就是这个 skill 的核心。其他一切只是机械操作。"**

一个快速、确定性、可由 agent 运行的 pass/fail 信号就是一切。没有它，盯着代码看毫无价值。**在这里投入不成比例的精力。激进。创造。拒绝放弃。**

### 构建循环的 10 种方法（按此顺序尝试）

1. **失败的测试** — 单元、集成或端到端测试，在正确的接缝处。
2. **Curl / HTTP 脚本** — 对着运行中的开发服务器发请求。
3. **CLI 调用** — 固定输入，diff stdout 对比已知良好的快照。
4. **无头浏览器脚本**（Playwright / Puppeteer）— 驱动 UI，断言 DOM / console / network。
5. **重放捕获的 trace** — 保存一个真实的网络请求/负载/事件日志，隔离重放。
6. **一次性 harness** — 启动最小子系统（一个服务、mock 依赖），用一个函数调用执行 bug 路径。
7. **属性 / fuzz 循环** — 对于"有时输出错误"，跑 1000 次随机输入，寻找失败模式。
8. **二分 harness** — 如果 bug 在两个已知状态之间出现，自动化"在状态 X 启动、检查、重复"，以便 `git bisect run`。
9. **差分循环** — 对旧版本和新版本（或两种配置）输入相同内容，diff 输出。
10. **HITL bash 脚本**（最后手段）— 如果必须由人点击，用模板脚本驱动（见 `scripts/hitl-loop.template.sh`），使循环仍然结构化。

### 迭代循环本身

把循环当产品对待。一旦有了*某个*循环，问：

- 能更快吗？（缓存 setup、跳过无关初始化、缩小测试范围）
- 能更确定性吗？（固定时间、seed RNG、隔离文件系统、冻结网络）

> **"一个 30 秒的 flaky 循环几乎等于没有循环。一个 2 秒的确定性循环是调试的超能力。"**

### 非确定性 bug

目标不是干净的重现，而是**更高的重现率**。
- 循环触发器 100 次、并行化、加压力、缩小时间窗口、注入 sleep。
- 50% flake 可以调试；1% 不行——不断提高率直到可用。

### 当确实无法构建循环时

**停下来明确说明。** 列出你尝试过的方法。向用户请求：
- (a) 能重现的环境访问权限
- (b) 捕获的产物（HAR 文件、日志 dump、core dump、带时间戳的屏幕录制）
- (c) 添加临时生产 instrumentation 的权限

> **没有你相信的循环，不要进入 Phase 2。**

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

### 工具偏好

1. **Debugger / REPL 检查** — 一个断点胜过十行 log。
2. **定向日志** — 在区分假设的边界处记录。
3. 永远不要"log everything and grep"。

### 日志标记规则

**每个调试日志用唯一前缀标记**，例如 `[DEBUG-a4f2]`。清理时一个 grep 解决——未标记的日志保留，标记的日志删除。

### 性能回归 → **Perf branch**

对于性能回归，日志通常不对。改为：
1. 建立基线测量（计时 harness、`performance.now()`、profiler、查询计划）。
2. 然后二分。
- **先测量，后修复。**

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

> "你现在拥有比开始时更多的信息。"

---
name: tdd
description: "Use when the user wants to build features or fix bugs using TDD, mentions 'red-green-refactor', wants integration tests, or asks for test-first development. Test-driven development with red-green-refactor loop."
compatibility: "Requires codebase access"
metadata:
  version: "1.0.0"
  source: "Adapted from mattpocock/skills (MIT)"
  tags: "testing, tdd, code-quality, workflow"
---

## 哲学

**核心原则：** 测试应该通过公共接口验证**行为**，而非实现细节。代码可以完全改变；测试不应该变。

- **好测试** 是集成风格的：它们通过公共 API 执行真实的代码路径。它们描述系统**做什么**，而非**怎么做**。好测试读起来像规格说明——"用户可以用有效购物车结账"精确告诉你什么能力存在。这些测试在重构后仍然存活，因为它们不关心内部结构。

- **坏测试** 耦合到实现：
  - Mock 内部合作者
  - 测试私有方法
  - 通过外部手段验证（如直接查询数据库而非通过接口）

**警告信号：** 重构时测试挂了，但行为没变。"如果你重命名了一个内部函数后测试失败，那些测试测的是实现，不是行为。"

详见 [tests.md](references/tests.md) 和 [mocking.md](references/mocking.md)。

## 反模式：水平切片

**不要先写所有测试，再写所有实现。** 这是"水平切片"——把 RED 当成"写所有测试"，GREEN 当成"写所有代码"。这产生垃圾测试。

**错误做法（水平）：**
```
RED:   test1, test2, test3, test4, test5
GREEN: impl1, impl2, impl3, impl4, impl5
```

**正确做法：垂直切片，通过曳光弹（tracer bullets）。** 一个测试 → 一个实现 → 重复。每个测试回应当前周期学到的内容。

```
RIGHT (vertical):
  RED→GREEN: test1→impl1
  RED→GREEN: test2→impl2
  RED→GREEN: test3→impl3
```

## 工作流

### 1. 规划

写任何代码之前：

- [ ] 与用户确认需要哪些接口变更
- [ ] 与用户确认哪些行为要测试（排优先级）
- [ ] 识别深模块机会——小接口、深实现（见 [deep-modules.md](references/deep-modules.md)）
- [ ] 为可测试性设计接口（见 [interface-design.md](references/interface-design.md)）
- [ ] 列出要测试的行为（不是实现步骤）
- [ ] 获取用户对计划的批准

**指导问题：** "公共接口长什么样？哪些行为最重要测试？"

> **你不可能测试一切。** 与用户确认哪些行为最重要。把测试精力集中在关键路径和复杂逻辑上，不是每一个边缘情况。

### 2. 曳光弹

写**一个**测试，确认系统的**一个**行为：

```
RED:   写第一个行为的测试 → 测试失败
GREEN: 写最少代码通过测试 → 测试通过
```

这证明路径端到端可行。

### 3. 增量循环

对每个剩余行为：

```
RED:   写下一个测试 → 失败
GREEN: 最少代码通过 → 通过
```

规则：
- 一次一个测试
- 只写够通过当前测试的代码
- 不要预判未来的测试
- 保持测试聚焦于可观察的行为

### 4. 重构

所有测试通过后，寻找重构候选（见 [refactoring.md](references/refactoring.md)）：

- [ ] 提取重复
- [ ] 深化模块（把复杂度移到简单接口背后）
- [ ] 在自然的地方应用 SOLID 原则
- [ ] 考虑新代码揭示的现有代码问题
- [ ] 每次重构后运行测试

> **绝不要在 RED 状态下重构。** 先到 GREEN。

## 每周期检查清单

```
[ ] 测试描述行为，不是实现
[ ] 测试只使用公共接口
[ ] 测试在内部重构后仍然存活
[ ] 代码对当前测试是最少的
[ ] 没有添加投机性功能
```

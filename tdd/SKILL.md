---
name: tdd
description: "Use when the user wants to build features or fix bugs using TDD, mentions 'red-green-refactor', wants integration tests, or asks for test-first development. Test-driven development with red-green-refactor loop."
compatibility: "Requires codebase access"
metadata:
  version: "1.0.0"
  source: "Adapted from mattpocock/skills (MIT)"
  tags: "testing, tdd, code-quality, workflow"
---

# TDD

用 red-green-refactor 循环交付行为变化。测试通过公共接口验证行为，不验证实现细节。

## 最小流程

1. 明确公共接口、优先行为和验收范围。
2. 选择第一个端到端可验证的行为作为曳光弹。
3. RED：写一个失败测试，只覆盖当前行为。
4. GREEN：写最少实现，让当前测试通过。
5. 对下一个行为重复 RED/GREEN；一次只推进一个测试。
6. 全部目标行为通过后再重构，每次重构后重新运行测试。

## 测试规则

- 测试描述系统做什么，不描述内部怎么做。
- 测试只通过公共接口执行真实代码路径。
- Mock 只放在系统边界，例如外部 API、时间、随机性、必要的文件系统或数据库边界。
- 当前测试没到 GREEN 前，不做重构。
- 不为未来行为添加投机性实现。

## 计划检查

写代码前确认：

- 需要变更的公共接口。
- 最重要的行为和测试优先级。
- 是否需要先设计更清晰的接口或更深的模块。
- 哪些边界需要 mock，哪些内部路径应保持真实。

## 每周期检查清单

```text
[ ] 当前测试先失败
[ ] 测试描述行为，不是实现
[ ] 测试只使用公共接口
[ ] 实现只够通过当前测试
[ ] 没有在 RED 状态下重构
```

## Related

- `references/tests.md`
- `references/mocking.md`
- `references/vertical-slices.md`
- `references/deep-modules.md`
- `references/interface-design.md`
- `references/refactoring.md`

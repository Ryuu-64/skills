---
name: tdd
description: "Use when the user wants test-first implementation of a feature or fix, explicitly asks for TDD/red-green-refactor, or needs behavior coverage designed before coding. Runs a red-green-refactor loop with public-interface tests. Prefer diagnose when root cause is unknown, verification-before-completion when tests are only evidence for a status claim, and review-server-side-change-risk when judging server-side endpoint risk."
metadata:
  version: "1.2.0"
  source: "Adapted from mattpocock/skills (MIT)"
  tags: "testing, tdd, code-quality, workflow"
---

# TDD

用 red-green-refactor 循环交付行为变化。测试通过公共接口验证行为，不验证实现细节。

## 最小流程

1. 明确公共接口、业务规则和验收范围。
2. 先列出测试点清单：每个业务规则、边界条件、状态转换、权限/配置分支、时间/并发/失败路径都必须被显式接受、降级或排除。
3. 选择第一个端到端可验证的核心行为作为曳光弹。
4. RED：写一个失败测试，只覆盖当前行为。
5. GREEN：写最少实现，让当前测试通过。
6. 对测试点清单中的下一个行为重复 RED/GREEN；一次只推进一个测试。
7. 全部目标行为通过后再重构，每次重构后重新运行测试。

## 测试规则

- 测试描述系统做什么，不描述内部怎么做。
- 测试只通过公共接口执行真实代码路径。
- Mock 只放在系统边界，例如外部 API、时间、随机性、必要的文件系统或数据库边界。
- 当前测试没到 GREEN 前，不做重构。
- 不为未来行为添加投机性实现。

## Routing 边界

- 只要求运行测试、查看覆盖率、确认是否通过或为完成声明补证据时，使用 `verification-before-completion` 或普通验证流程，不加载本 skill。
- bug、失败测试或性能问题的根因未知时，使用 `diagnose` 建立反馈循环、重现和区分假设；只有根因和修复方向已经足够明确，且用户要求测试先行实现时，本 skill 才接管。
- 审查服务端入口、API、webhook、job 或状态变更风险时，使用 `review-server-side-change-risk`；其中的测试充分性只是风险维度，不等同于 TDD。
- 用户只问“应该补哪些测试”且尚未授权实现时，本 skill 可以输出行为覆盖清单，但不写测试或业务代码。

## 计划检查

写代码前确认：

- 需要变更的公共接口。
- 需求中的每个业务点是否都有对应测试、已有测试覆盖、明确不测理由或人工验收路径。
- 边界条件是否已列出：最小/最大值、空值、无效值、刚好等于阈值、刚好越过阈值。
- 时间相关规则是否覆盖：开始前、开始瞬间、期间、结束瞬间、结束后、时区/日期边界（若相关）。
- 状态相关规则是否覆盖：未开启、开启中、已结束、重复触发、配置关闭、权限不足、外部依赖失败（若相关）。
- 最重要的行为和测试优先级。
- 是否需要先设计更清晰的接口或更深的模块。
- 哪些边界需要 mock，哪些内部路径应保持真实。

## 每周期检查清单

```text
[ ] 当前测试先失败
[ ] 测试点清单已覆盖当前业务规则或记录了不测理由
[ ] 测试描述行为，不是实现
[ ] 测试只使用公共接口
[ ] 实现只够通过当前测试
[ ] 没有在 RED 状态下重构
```

## Related

- `references/tests.md`
- `references/business-rule-coverage.md`
- `references/mocking.md`
- `references/vertical-slices.md`
- `references/deep-modules.md`
- `references/interface-design.md`
- `references/refactoring.md`

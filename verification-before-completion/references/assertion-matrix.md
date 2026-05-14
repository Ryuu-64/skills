# Assertion Matrix

| 断言 | 需要 | 不够 |
|------|------|------|
| 测试通过 | 测试命令输出：0 failures | 上一次跑的，"应该能过" |
| Linter 干净 | Linter 输出：0 errors | 部分检查，推测 |
| 构建成功 | 构建命令：exit 0 | Linter 过了，日志看起来 OK |
| Bug 修了 | 测试原始症状：通过 | 代码改了，假设修了 |
| 回归测试有效 | 红-绿循环验证 | 测试过一次 |
| Agent 完成了 | VCS diff 有变更 | Agent 报告“成功了” |
| 需求满足 | 逐行对照 checklist | 测试通过了 |

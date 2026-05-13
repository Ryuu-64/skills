# TDD For Skills

创建 Skill 就是把 TDD 应用到流程文档上。

| TDD 阶段 | Skill 创建 |
|----------|-----------|
| **RED** | 在**没有** Skill 的情况下运行压力场景，记录 Agent 的违规行为和借口 |
| **GREEN** | 写出恰好封堵那些违规的 Skill，不扩写 |
| **REFACTOR** | Agent 找到新的合理化借口 → 显式封堵 → 重新验证 |

## 铁律

没有先看过 Agent 失败，就不要写 Skill。

如果你没看到 Agent 在缺 Skill 时怎么错的，你不知道 Skill 要教什么。

## 压力场景

对约束型 Skill（TDD、调试纪律、安全检查），测试时可施加：

- 时间压力
- 沉没成本
- 权威挑战
- 疲劳

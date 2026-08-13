---
name: review-server-side-change-risk
description: "Use when the main task is pre-commit, PR, or release risk review of a server-side HTTP entry point, API, webhook/callback, background job, or durable state-changing workflow. Produces evidence-backed findings and nine-dimension coverage. Do not use for ordinary non-server diff review, pure completion verification, unknown-cause debugging, or feature implementation; prefer verification-before-completion or diagnose where applicable, and otherwise use the normal implementation workflow."
metadata:
  version: "1.1.0"
  source: "Original by Ryuu"
  tags: "backend, api, review, risk, release"
---

# Review Server-Side Change Risk

对服务端入口和状态变更做证据型风险审查。默认只审查；只有用户明确要求修复时才修改代码。

## Routing Boundaries

Use this skill only when the main question is release-oriented risk review of a server-authoritative entry point or durable state-changing workflow.

- 普通 frontend、docs、library、formatting、type-only 或宽泛 PR quality review 不由本 skill 负责；除非服务端入口或状态变更风险是核心问题。
- 只要求运行测试、查看覆盖率或确认能否宣称完成时，用 `verification-before-completion`。
- 已报告真实 bug、偶发失败、事故或性能回归且根因未知时，用 `diagnose`。
- 用户要求实现功能或修复时，退出本 skill，使用普通实现工作流。
- 文档体系健康审计用 `docs-audit`；本 skill 只把 runbook、发布说明或 dashboard 当作服务端发布/恢复证据检查。

## Review Flow

1. 读取需求、稳定业务规则、目标 diff、相关实现和测试。
2. 枚举受影响的公共路径：入口、中间件、service、持久化、异步任务和外部副作用。
3. 按下表扫描九个维度，标记 `applicable`、`not applicable` 或 `unknown`；`not applicable` 必须给出理由。
4. 渐进读取细则：
   - 实际审查时读 [review-matrix.md](references/review-matrix.md)。
   - 数据兼容、发布恢复或运行证据为 `applicable` / `unknown` 时，再读 [lifecycle-review.md](references/lifecycle-review.md)。
   - 形成初步风险判断后，读 [testing-and-reporting.md](references/testing-and-reporting.md) 检查测试证据并输出结果。
5. 按真实执行顺序追踪：输入规范化 -> 身份 -> 业务门禁 -> 幂等 -> 事务与并发 -> 外部副作用 -> 响应。
6. 运行与风险成比例的静态检查和测试；没有证据时保留为缺口，不推测通过。

## Nine Dimensions

| # | 维度 | 关注点 |
|---|---|---|
| 1 | 业务门禁 | 身份、资源归属、租户、权限和状态机 |
| 2 | 输入与信任边界 | 外部输入、规范化、校验和上限 |
| 3 | 幂等与重试语义 | 重复意图、超时和副作用去重 |
| 4 | 并发与原子性 | 共享状态、事务、约束、锁和乱序 |
| 5 | 攻击与滥用面 | 越权、注入、重放、资源放大和业务流滥用 |
| 6 | 数据兼容性 | 新旧代码、schema、历史数据、migration 和 backfill |
| 7 | 发布与恢复 | 爆炸半径、放量、停止、回滚、前滚和补偿 |
| 8 | 运行证据与审计 | 版本信号、告警、关联定位和敏感操作记录 |
| 9 | 测试充分性 | 适用风险是否有可运行、可复核的证据 |

## Review Discipline

- 区分 `observed`、`inferred` 和 `unknown`；不用意图或猜测代替事实。
- 前端隐藏、路由中间件和客户端状态不能单独证明服务端授权成立。
- 应用层预检查不能替代事务、版本控制或数据库约束。
- 外部副作用必须检查超时、重试、部分成功和本地提交顺序。
- 安全审查只报告可见风险，不证明系统绝对安全。

## Stop Conditions

- 关键授权规则、状态机、数据约束或发布环境不可见时，相关维度标记 `unknown`。
- 复现需要生产写入、真实支付或真实通知时，先请求授权或改用隔离环境。
- 用 `verification-before-completion` 为最终完成断言补充新鲜证据；它不替代本 skill 的风险判断。

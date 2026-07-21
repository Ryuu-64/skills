---
name: review-service-change-risk
description: "Use when reviewing a service-side HTTP entry point, API, webhook, callback, job, or state-changing endpoint before commit, PR, or release, including requests to check business gates, boundaries, idempotency, concurrency, attack surface, or test sufficiency. Prefer this over verification-before-completion when the question is whether behavior is safe and complete, and over tdd when the task is review rather than implementation."
---

# Review Service Change Risk

对服务端入口和 API 变更做证据型风险审查。默认只审查；只有用户明确要求修复时才修改代码。

## Core Protocol

1. 读取需求、稳定业务规则、目标 diff、相关实现和测试。以代码和可运行证据为准，不用意图替代事实。
2. 列出本次变更影响的每条公共路径，包括入口、中间件、service、持久化、异步任务和外部副作用。
3. 为每条路径分类：公开或受保护、只读或写入、同步或异步、是否可重试、是否跨租户、是否依赖共享可变状态。
4. 阅读 [review-matrix.md](references/review-matrix.md)，逐项标记 `applicable`、`not applicable` 或 `unknown`。所有 `not applicable` 必须写理由。
5. 按真实执行顺序追踪：输入规范化 -> 身份认证 -> 业务门禁/资源归属 -> 幂等控制 -> 事务与并发控制 -> 外部副作用 -> 响应或重定向。
6. 运行与风险成比例的静态检查和测试。优先复用仓库已有命令；没有证据时写成测试缺口，不推测通过。
7. 先报告 findings，再报告覆盖情况、验证证据和剩余风险。

## Applicability Rules

- 所有外部输入都检查边界和攻击面。
- 所有领域行为都检查业务门禁，门禁必须位于权威服务端边界。
- 只读路径先确认确实没有 cookie、session、计数器、审计记录或其他写入，再判定天然幂等。
- 存在共享可变状态、配额、余额、库存、唯一性或异步投递时检查并发。
- 可能被客户端、代理、队列或上游重试的操作检查幂等。
- 测试充分性始终适用，但测试类型随风险变化。

## Review Discipline

- 区分 `observed`、`inferred` 和 `unknown`；不要把合理猜测写成事实。
- 前端隐藏、路由中间件和客户端状态不能单独证明服务端授权成立。
- `check-then-act` 必须检查原子性；应用层预检查不能替代事务、版本控制或数据库约束。
- 外部副作用必须检查超时、重试、部分成功和本地事务提交顺序。
- 对安全结论使用限定语。本 skill 发现可见风险，不证明系统绝对安全。
- 审查请求保持只读。用户要求修复时，实施最小变更，并用 `tdd` 或项目测试规范补证据。

## Output Contract

按以下顺序输出：

1. `Findings`：按 `P0` 到 `P3` 排序；每项包含位置、触发场景、影响、证据、修复方向和应补测试。
2. `Coverage`：列出业务门禁、输入边界、幂等、并发、攻击面、测试六个维度的结论和证据。
3. `Verification`：列出实际运行的命令、结果和未运行原因。
4. `Residual risk`：列出无法检查的依赖、环境或未知项。

没有 finding 时，明确写“未发现可证实问题”，同时保留测试缺口和剩余风险。不能用测试通过代替六维审查。

Coverage 状态只使用 `finding`、`no-finding`、`unknown`、`n-a`。不要用 `pass` 暗示已经证明安全；关键证据缺失并影响判断时必须标记 `unknown`。

## Stop Conditions

- 关键授权规则、状态机、数据约束或外部契约不可见时，停止对该部分下结论并标记 `unknown`。
- 复现或验证需要生产写入、真实支付、真实通知等高影响动作时，先请求授权或改用隔离环境。
- 使用 `verification-before-completion` 为最终完成断言提供新鲜验证证据；它不替代本 skill 的风险判断。

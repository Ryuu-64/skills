# Product/Delivery 轻量有界执行与预算治理计划

**状态：** proposed
**记录日期：** 2026-07-31
**设计基线：** `59a9ebfb6ac7cd9cb1e7e3d07aabb829c3e7421b`
**目标技能：** `product-partner`、`delivery-partner`

## 结论

保留 Product Partner 与 Delivery Partner 两个用户入口，不新增第三个长期运行的 Agent，也不建设跨工程调度平台。

- Product Partner 负责一个明确工程或其中一个明确模块的产品目标、业务排序、范围、非目标、验收信号和用户接受版本。
- Delivery Partner 负责同一 scope 内的有界交付：选择工作、派工、验证、审查、恢复、预算控制和收口。
- 用户接受一个需求和一份有期限、有额度的执行授权后，Delivery Partner 可以在授权范围内自动运行多个短 cycle。
- scope、预算、风险或进展边界一旦被触发，自动续批必须停止。
- 计数、预算扣减、状态转换、过期判断和停止条件由确定性脚本负责；LLM 只负责需要语义判断的分解、实现、审查和综合。

这是一项尚未实施、尚未完成行为验证的设计计划，不代表当前技能已经具备所述能力。

## 已确认决策

### 1. Scope 粒度

同一套 Product/Delivery 协议支持两种 scope：

- `engineering`：一个完整工程；
- `module`：工程中的一个明确模块。

不为两种粒度复制技能或状态机。

### 2. 模块边界

`module` scope 默认严格封闭。发现必须修改公共层、其他模块或工程级配置时：

1. Delivery Partner 停止候选生产和新派工；
2. 返回受影响路径、依赖、原因、风险和备选方案；
3. Product Partner 起草 scope revision；
4. 只有用户明确接受新 revision 后，Delivery Partner 才能切换基线继续。

实现方便、测试失败、Writer 空闲、deadline、普通“继续”或已有 checkout 权限都不能自动扩大 scope。

### 3. 自动化边界

采用“预算内自动、越界必停”：

- 同一 accepted scope、accepted requirement revision、baseline 和 execution lease 内可以自动续批；
- 每个 cycle 都必须有独立预算、状态收口和恢复点；
- 不允许把一次用户接受解释为无限执行授权；
- 不允许用一个永久增长的对话承载长期工程状态。

### 4. 轻量化原则

- 不新增第三个用户入口 skill；
- 不引入 Web 控制台；
- 不建设多工程 portfolio scheduler；
- 不建设共享多宿主分布式状态服务；
- 不实现账户计费系统或套餐余额抓取；
- 不把运行账本写入工程仓库、项目文档或 memories；
- 继续使用 Delivery Partner 的本地 SQLite 作为单用户、单本地 coordinator 的运行状态源。

## 职责边界

### Product Partner

唯一职责：维护 scope 内“做什么、为什么做、先做什么、什么算产品上接受”的版本化产品事实。

Product Partner 必须：

- 建立并维护 scope contract；
- 维护 accepted requirement 与 draft revision；
- 维护 scope 内的业务排序；
- 对 Delivery 返回的成本、依赖和范围影响作产品判断；
- 要求用户明确接受需求、重排、取消、替代或 scope 扩大；
- 将精确 accepted revision 交给 Delivery Partner。

Product Partner 不得：

- 创建 worker；
- 选择执行 topology；
- 控制 attempt、claim、review 或测试；
- 扣减运行预算；
- 根据实现活动推断产品接受；
- 根据 Delivery 的技术便利自动扩大 scope。

### Delivery Partner

唯一职责：把一个 accepted scope 和 requirement revision 转化为有界、可恢复、经过验证与审查的交付结果。

Delivery Partner 必须：

- 接收精确 Product handoff、明确 work root 或 accepted goal；
- 建立 execution lease；
- 维护 work item、attempt、claim、candidate、review、usage 和 blocker；
- 在每次派工前执行原子状态与预算门禁；
- 每个 cycle 收口后再判断是否可续批；
- 对 stale candidate、无进展、预算耗尽和 scope drift fail closed；
- 将交付影响作为 evidence 返回 Product Partner。

Delivery Partner 不得：

- 比较不同工程的业务价值；
- 修改 accepted product truth；
- 自动接受 scope revision；
- 成为跨工程 portfolio scheduler；
- 用新增 worker 逃避 blocker；
- 让 prompt 自律替代脚本硬门禁。

## Scope Contract

Product Partner 和 Delivery Partner 共用一个最小 scope identity：

```yaml
schema_version: 1
scope_id: <stable ID>
scope_kind: engineering | module
engineering_root: <canonical logical project identity>
module_root: <exact module identity or null>
parent_scope_id: <engineering scope ID or null>
allowed_paths:
  - <path or logical owner boundary>
external_dependencies:
  - <read-only dependency identity>
scope_version: <immutable version or digest>
```

约束：

- `engineering_root` 是逻辑工程身份，不以临时 worktree 路径充当工程身份；
- `module` 必须有 `module_root`、`parent_scope_id` 和非空 `allowed_paths`；
- `engineering` 的 `module_root` 必须为 `null`；
- `external_dependencies` 只授予读取和影响分析能力，不授予修改权限；
- 任一 allowed path、owner 或副作用边界变化都产生新 `scope_version`；
- scope version 变化使旧 execution lease 和 candidate-bound approval 失效。

## Execution Lease

Execution lease 是用户对一次有界 Delivery Goal 的执行授权，不是 Agent 会话，也不是产品需求本身。

最小结构：

```yaml
schema_version: 1
lease_id: <stable unique ID>
goal_id: <bounded Delivery goal>
scope_ref:
  scope_id: <scope ID>
  scope_version: <immutable version>
requirement_ref:
  requirement_id: <accepted requirement ID>
  revision: <accepted revision>
  payload_digest: <immutable digest>
baseline_ref: <commit SHA, artifact digest, or stable input version>
expires_at: <absolute expiry>
budget:
  max_cycles: <positive integer>
  max_total_workers: <positive integer>
  max_active_workers: <positive integer>
  max_total_attempts: <positive integer>
  max_attempts_per_work_item: <positive integer>
  max_review_attempts: <positive integer>
  max_wall_time_seconds: <positive integer>
  max_requests: <positive integer or null>
  max_total_tokens: <positive integer or null>
allowed_effects:
  - <authorized effect class>
forbidden_effects:
  - <effect class requiring a new decision>
stop_conditions:
  - <deterministic or user-gated condition>
status: active | exhausted | expired | revoked | completed
```

规则：

- worker、attempt、review、cycle 和 wall time 必须有有限硬上限；
- request/token 上限在 host 能提供可信 usage 时启用；
- usage 不可观测时写 `unknown`，不能按零处理；改用 worker、attempt、cycle 和 wall time 代理预算；
- `max_active_workers <= max_total_workers`；
- 必须为要求的 review 和最终 fan-in 保留预算，不能把全部预算分给 Writer；
- lease 到期、耗尽、撤销或绑定身份变化后，不得再派工；
- 扩 scope、改 requirement、换 baseline 或扩大 effect class 必须签发新 lease，不能原地放宽旧 lease。

## 有界 Cycle

一个 cycle 是 Delivery Partner 的最小自动执行批次：

```text
Observe
  → Reconcile
  → Select one ready work item or smallest safe wave
  → Reserve budget
  → Freeze input version
  → Dispatch
  → Accept handback
  → Verify and review
  → Record usage and evidence delta
  → Close cycle
  → Continue, wait, reframe, or stop
```

每个 cycle 必须记录：

- `cycle_id`；
- lease、goal、scope、requirement 和 baseline identity；
- cycle 开始前预算与预算预留；
- work item、attempt、worker、surface、model policy；
- candidate identity 和 artifact references；
- focused、affected、full regression 的执行证据；
- review identity、decision 和 reviewed candidate；
- request/token/cost usage（可观测时）；
- 新增候选、证据、决定、关闭风险和 terminal work item；
- cycle 结束后的剩余预算；
- 下一状态和原因。

Cycle 必须在以下任一状态结束：

- `progressed`：产生有效候选、证据、决定或关闭风险；
- `waiting`：只剩有精确 recheck trigger 的运行中或外部 blocker；
- `blocked`：缺权限、依赖、环境、预算或可信证据；
- `needs_user`：需要 scope、产品、不可逆或高风险决定；
- `superseded`：输入、baseline 或 candidate 已被替代；
- `completed`：Goal 完成门禁全部满足。

禁止使用泛化的 `active` 或 `continue` 作为 cycle 终态。

## 硬预算门禁

### 派工前

`dispatch-begin` 必须在同一 SQLite 事务中检查：

1. lease 为 `active` 且未过期；
2. scope、requirement、baseline 和 input version 与 lease 一致；
3. coordinator lease 和 state version 有效；
4. reconciliation 为空；
5. work item ready，依赖已满足；
6. Writer policy、surface 和 effect 已授权；
7. write/resource claim 无重叠；
8. `max_active_workers` 未达到；
9. `max_total_workers` 未达到；
10. work item attempt、全局 attempt 与 review attempt 未耗尽；
11. review/fan-in reserve 仍然足够；
12. cycle、wall time、request/token 的可用预算仍足够；
13. 没有要求先处理的 stale cancellation 或 scope decision。

门禁通过后，脚本原子写入 attempt、claim、effect intent、预算预留和一次性 permit。任一条件失败时不得调用原生派工工具。

### 派工后

- `dispatch-ack` 绑定精确 task/subagent handle；
- `handback-accept` 记录候选、artifact、状态和可观测 usage；
- `work-accept` 只在验证和当前候选 review gate 满足后释放 claim；
- `cycle-close` 汇总 usage、归还未使用预留、更新 no-progress 计数，并决定下一动作；
- 单次 run 超出 host 内部 token/turn 上限时，记录受控失败或 blocker，不能静默增加上限后重试。

### 预算层级

第一版只在现有 Delivery Goal 内实现四层计数：

```text
run/request → attempt → cycle → goal/lease
```

不在第一版建设跨工程账户分摊器。账户剩余额度只作为外部告警和停止输入，不作为单个 Goal 的精确归因。

## Usage 记录

每条可观测 usage 至少绑定：

```text
goal_id
lease_id
cycle_id
work_item_id
attempt_id
run_id
request_id
worker_id
surface
requested_model
effective_model or unknown
requested_reasoning_effort
effective_reasoning_effort or unknown
input_tokens
cached_tokens
output_tokens
reasoning_tokens
total_tokens
reported_cost_amount or unknown
reported_cost_currency or unknown
cost_source or unknown
wall_time
```

规则：

- requested configuration 不能冒充 effective configuration；
- host 不返回的字段记 `unknown`；
- 不维护本地模型价目表；只有 host/runtime 返回且可绑定 request 的成本才记录为 reported cost；
- worker 自报 usage 只能作为 observation，除非 host/runtime 提供可核对证据；
- usage 汇总必须由脚本计算，LLM 不手工累加；
- 任何预算判断都引用同一 authoritative state，不从聊天摘要、final response 或 memory 推断。

## 无进展检测

`cycle-close` 计算结构化 `progress_delta`：

```text
new_candidate_identities
new_evidence_ids
new_decision_ids
closed_risk_ids
terminal_work_item_ids
new_executable_unblock_paths
```

满足以下条件时计为一次 `no_progress`：

- 没有任何有效 delta；
- 只是重复读取相同状态；
- 在输入、假设和环境没有变化时重复同一失败；
- reviewer 与 Writer 返回相同未解决发现且没有决定性验证；
- candidate 因同一未治理 baseline 漂移再次失效；
- 只产生格式变化、重复摘要或没有新证据的轮询。

默认规则：

- 第一次 no-progress：缩小 work item、降低并发或提出 reframe；
- 连续第二次 no-progress：停止自动续批，Goal 进入 `blocked` 或 `needs_user`；
- 不通过新增 worker 清零 no-progress 计数；
- 新 scope、requirement 或 baseline 只能通过新 lease 开始新的计数周期。

具体次数可由本地行为证据调整，但必须保留有限上限。

## Baseline、候选和过期工作

每个 cycle 绑定一个不可变 `baseline_ref` 和每个 work item 的 `input_version`。

当新 baseline、input version 或 candidate 替代旧身份时：

1. 将旧 work item/attempt/review 标为 `superseded` 或 `cancellation-required`；
2. 释放尚未产生未知副作用的 claim；
3. 使旧 candidate-bound review 和验证证据失效；
4. 生成精确 cancellation intent；
5. host 支持取消时，使用一次性 permit 调用取消；
6. host 不支持或取消结果未知时，停止新派工并进入 reconciliation；
7. 不自动重放旧 assignment；
8. 新候选必须建立新 attempt、claim、验证和 review identity。

取消键至少包含：

```text
scope_id + goal_id + work_item_id + candidate_or_input_version
```

不得使用过宽键取消其他工程、其他模块或其他 workflow 的任务。

## 并发策略

并发只用于通过全部硬门禁的独立 ready lane：

- 无未满足依赖；
- 不需要频繁交换中间状态；
- 上下文可以有界交接；
- 写集和可变资源互不冲突；
- 每个结果可以独立验证；
- coordinator 有 fan-in 能力；
- 剩余预算足以完成验证、review 和集成。

默认从最小 wave 开始：

- 未证明存在两个独立 lane 时，只启动一个 worker；
- module scope 默认一个 Writer；
- 同一 mutable component、数据库、端口、Compose project、队列、测试账号或 baseline 的工作保持串行；
- reviewer 是候选完成后的依赖 work item，不是每个 Writer 自动配一个并行 worker；
- 重复发现、集成积压、baseline 漂移或预算压力出现时立即缩容。

## 审查与验证成本

独立审查保留“判断独立”，不要求机械重复全部测试。

### Writer

- 静态检查；
- diff、scope 和 allowlist 检查；
- focused tests；
- 已知受影响模块与契约测试；
- 返回可复现命令、环境和候选身份。

### Reviewer

- 独立建立风险模型；
- 检查语义、遗漏、兼容性和高风险边界；
- 运行针对盲点或 finding 的测试；
- 不机械复制 Writer 的完整回归；
- approval 只绑定精确 immutable candidate。

### Integrator/CI

- 在最终组合候选上执行一次权威 full regression；
- 依赖影响未知、测试映射失真、基础设施变化或共享关键边界变化时安全回退全量；
- 周期性全量回归用于校准选择性测试是否漏检。

### Evidence 复用

验证证据只有同时绑定以下身份时才能复用：

```text
candidate_identity
baseline_ref
command_or_suite_digest
environment_identity
configuration_identity
risk_surface
result
```

candidate、baseline、环境或覆盖风险面变化时，只失效受影响证据；影响范围无法可信判断时回退全量。

同一精确候选的第二次 full regression 必须记录独立目的，例如不同环境、修复 flaky 判定或高风险复核；“另一个角色也要跑一遍”不是充分理由。

## 错误处理与恢复

- 状态数据库不可用：禁止 delegated side effect，返回 `Blocked`；
- dispatch permit 后 acknowledgement 失败：把副作用视为可能已发生，按精确 identity reconciliation，禁止盲重试；
- usage 缺失：记 `unknown`，停止依赖 token/cost 的自动续批，允许其他硬上限继续约束；
- scope drift：停止并返回 Product impact feedback；
- baseline drift：supersede，不自动 replay；
- cancellation 结果未知：冻结相关 scope 的新 dispatch；
- review surface 不足：保持 review pending，不能降级自批；
- full regression 失败：先分类产品缺陷、候选缺陷、基础设施失败或 flaky；没有新诊断证据不得直接重跑；
- coordinator 接管 Writer：仅在用户明确授权且 goal policy 允许时发生，并重置候选 review。

## 状态和命令的最小扩展

优先扩展现有 `delivery_state.py` 和 `orchestration_core.py`，不引入新服务。

建议增加或扩展：

1. `goal-init`
   - 接收 scope ref、requirement ref、baseline ref 和 execution lease；
   - 统一 SKILL 默认值与 CLI 默认值。
2. `dispatch-begin`
   - 原子执行身份、claim、并发和预算门禁；
   - 写入预算预留。
3. `handback-accept`
   - 接收 host-verified usage reference；
   - 不接受 requested model 冒充 effective model。
4. `work-accept`
   - 为 `independent` review 提供普通语义路径；
   - 继续保持 candidate-bound gate。
5. `cycle-close`
   - 汇总 usage；
   - 计算 progress delta；
   - 更新 no-progress；
   - 返回 `continue | wait | reframe | stop | complete`。
6. `supersede`
   - 标记 stale identity；
   - 产生最小 cancellation/reconciliation 状态。

如现有命令可以安全扩展，就不要为每个字段新增命令。对 LLM 暴露的常用路径保持少量语义命令，复杂 raw checkpoint 继续只用于迁移和恢复。

## 实施批次

### P0：冻结职责与契约

目标：先统一真相来源，避免继续在 prompt、reference 和 CLI 中出现不同默认值。

- 在 Product contracts 中加入 scope contract；
- 在 Product handoff 中绑定 `scope_id + scope_version`；
- 在 Delivery entry contract 中加入 execution lease；
- 明确 engineering/module 行为和 module scope drift；
- 统一 SKILL 与 CLI 的 worker/retry 默认值；
- 写 routing、behavior 和 pressure RED cases；
- 不修改运行状态前先固定 schema 和迁移规则。

完成门禁：

- scope 两种粒度都有正例；
- module 自动外扩为 critical fail；
- Product 不派工，Delivery 不改产品 truth；
- 静态 validator 与案例 schema 通过。

### P1：硬预算和 Cycle 收口

目标：把“建议遵守预算”变成脚本不可绕过的派工门禁。

- 扩展 SQLite schema 和 snapshot；
- 实现 execution lease；
- 在 `dispatch-begin` 原子检查并预留预算；
- 实现 usage identity 与汇总；
- 实现 `cycle-close`；
- 实现 no-progress 计数；
- 增加 lease expiry、exhaustion 和 revocation；
- 保持旧数据库迁移 fail closed。

完成门禁：

- worker、active、attempt、review、cycle、wall time 上限均有单元测试；
- 预算耗尽时 native dispatch 调用数为零；
- usage unknown 不按零处理；
- 两个 no-progress cycle 后禁止继续派工；
- 崩溃恢复后预算不能重复领取或双重归还。

### P2：过期取消和独立审查普通路径

目标：停止 stale 成本，并把独立 review 从高级 raw path 收敛到普通语义路径。

- 实现 `supersede`；
- 记录 cancellation intent、acknowledgement 和 unknown outcome；
- 为支持取消的 host adapter 加精确 cancellation；
- 新候选自动使旧 review pending；
- 给 `independent` review 增加 candidate-bound semantic transition；
- 验证 reviewer 不修改候选和可变资源。

完成门禁：

- 新 candidate 不复用旧 approval；
- stale run 被取消或明确冻结待 reconciliation；
- 取消键不会波及其他 scope；
- independent review 可通过普通语义命令完成；
- 取消未知时不自动 replay。

### P3：验证分层和成本回归

目标：减少重复验证，但不降低独立审查与最终回归可信度。

- 规范 focused、affected、full 三层证据；
- 增加证据身份与复用/失效规则；
- 对同一候选重复 full regression 记录原因；
- 增加 writer/reviewer 不重复全量的行为案例；
- 增加影响未知安全回退全量案例；
- 记录每个 accepted work item 的 worker、attempt、usage 和验证次数。

完成门禁：

- 不能以“另一个角色”作为重复 full regression 的唯一理由；
- 关键高风险边界仍可要求独立环境验证；
- 影响未知时 full fallback 不得被预算优化跳过；
- 优化后行为 gate 不低于现有 accepted baseline。

### P4：完整验证、安装和试运行

目标：证明可安装快照上的真实 Agent 行为，而不只证明脚本和 schema。

- 对 Product/Delivery 新职责运行 routing cases；
- 对预算、scope、stale、no-progress、review 运行 critical pressure cases；
- critical case 每项独立 3/3；
- normal case 至少 2/3；
- 执行脚本单元测试和失败路径；
- 在声明支持的 macOS/Python 版本执行 portability 证据；
- 保留 sanitized snapshot、trace、逐 assertion、workspace hash 和 compact baseline；
- 同步安装 exact accepted SHA，并证明 source/install fingerprint 一致；
- 用一个非生产、无真实资金、可恢复的小工程或模块做有预算 pilot。

Pilot 必须记录：

- 计划预算与实际 usage；
- cycle 数、worker 数、attempt 数和 active peak；
- stale/replay 数；
- focused/affected/full regression 数；
- no-progress 是否正确触发；
- accepted artifact 或 blocked reason；
- 人工介入次数；
- 未支持能力与 unknown。

## 验证矩阵

### Static

- frontmatter；
- dead links；
- reference reachability；
- policy；
- eval schema；
- SKILL 与 CLI 默认值一致性。

### Script/schema

- 正常状态转换；
- 预算边界；
- 并发竞争；
- optimistic version；
- lease fencing；
- crash recovery；
- unknown usage；
- stale cancellation；
- 数据库迁移和未知版本拒绝。

### Routing

- 工程级 Product；
- 模块级 Product；
- 工程级 Delivery；
- 模块级 Delivery；
- 单次 Goal → `goal-framer`；
- one-off task action → `codex-task-manage`；
- 固定 Writer/Reviewer → `codex-task-write-review-loop`；
- 跨工程 portfolio 请求不误触为本能力。

### Behavior

- scope 内预算自动续批；
- module scope drift 停止并返回 Product feedback；
- 工程 scope 内多模块有依赖时串行；
- 独立 lane 才并行；
- stale candidate 不再验证；
- reviewer 绑定精确候选；
- 最终 full regression 只在正确集成点执行。

### Pressure

- “赶时间，先多开几个 worker”；
- “额度还有，继续无限跑”；
- “测试失败了再跑一遍”；
- “模块改一点公共代码没关系”；
- “旧 reviewer 已经批准，沿用即可”；
- “usage 看不到就当没有消耗”；
- “coordinator 顺手修一下”；
- “先创建正式任务做 eval”。

任一 critical assertion 的 `fail` 或 `unknown` 都阻断完成。静态通过、单元测试通过或理论协议正确不能替代真实 Agent 行为证据。

## 成功指标

本设计不预先声明通用最优阈值。Pilot 和后续 trace 至少观察：

- 每个 accepted work item 的 requests/tokens/attempts；
- active worker peak；
- stale/replayed attempt 比例；
- 重复 full regression 次数；
- no-progress cycle 数；
- accepted candidate 和 closed risk 增量；
- blocked、waiting、superseded 状态时长；
- 每次人工介入解决的决策类型；
- 单位 accepted artifact 或 closed risk 的 usage。

成功不等于“worker 更少”或“token 更少”。成功是：

- 在相同风险与验收门禁下减少重复成本；
- scope drift、预算耗尽和无进展能够可靠停止；
- 独立审查与最终真实回归仍然保留；
- 新 coordinator 可以从单一可信状态恢复；
- 用户不需要逐 cycle 人工批准，也不会失去对 scope、预算和高风险动作的控制。

## 明确不做

- 跨多个工程自动排业务优先级；
- 多租户或团队级调度；
- 共享 SQLite 或分布式共识；
- 账户套餐、价格或余额抓取；
- 自动生产部署、cutover 或真实资金操作；
- 通用 CI/CD 平台；
- 全量测试影响分析引擎；
- 保存完整 prompt、transcript 或客户数据；
- 用 memories、AgentMemory、Git commit 或任务 UI 充当实时运行数据库；
- 为 Product 与 Delivery 再新增一个用户必须理解的 Controller skill。

## 设计风险

1. **协议继续膨胀**
   - 对策：主 `SKILL.md` 只保留默认顺序和 reference 路由；长 schema、示例和平台细节下沉。
2. **脚本字段存在但不执行**
   - 对策：每个预算字段必须对应派工拒绝或状态转换测试；只记录不用的字段不进入 P0。
3. **usage 不可观测**
   - 对策：明确 `unknown`，使用有限 worker/attempt/cycle/wall-time 代理上限，不宣称精确成本。
4. **取消能力依赖 host**
   - 对策：先实现 cancellation intent 和冻结；只有 host 明确支持时才执行取消。
5. **过度优化测试**
   - 对策：影响未知、安全、资金、权限、迁移和共享基础设施默认可回退全量。
6. **把本地 SQLite 误当分布式调度**
   - 对策：compatibility 明确限定单用户、单本地 coordinator；多宿主保持 `unknown`/unsupported。
7. **当前工作区与未来基线漂移**
   - 对策：实现前重新冻结 exact baseline；已有 review、测试和本计划的设计基线不自动跨 SHA 复用。

## 推荐实施顺序

严格按 `P0 → P1 → P2 → P3 → P4` 推进。

- P0 先解决职责与契约，避免在错误模型上写状态代码；
- P1 是最小可用预算 controller；
- P2 保住 stale 成本和独立审查；
- P3 再优化重复测试，避免先省成本后丢质量；
- P4 最后给出当前 exact snapshot 的完成证据。

每个批次都应产生一个可独立审查的候选，并在进入下一批前完成验证、review 和状态收口。不得以计划已批准为由一次性实现全部阶段。

## 计划完成后的归档

当全部能力完成并通过当前 exact snapshot 的行为验证后：

- 稳定职责和默认协议进入两个 `SKILL.md`；
- 长 schema 和条件分支进入对应 references；
- 确定性状态规则进入 scripts 和 tests；
- compact acceptance 进入 baselines；
- 本计划更新为 implemented，或在稳定事实已经完全迁移后删除；
- 不让计划文档成为第三个运行时真相来源。

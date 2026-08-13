# Lifecycle Review

只在数据兼容、发布恢复或运行证据为 `applicable` / `unknown` 时读本页。

## 6. Data Compatibility

适用信号：变更了 schema、持久化格式、字段语义、API 响应/错误语义、migration、backfill，或发布期间会有新旧代码共存。

- 新代码是否能读取旧数据和中间状态。
- 旧代码是否能在新 schema 上继续运行。
- 新旧 writer 同时存在时，是否会互相写坏数据或丢失字段。
- 响应字段、错误码、错误体、分页、排序、默认值和枚举语义是否会破坏旧客户端。
- 新列、默认值、约束收紧、枚举/状态扩展和删除旧字段的顺序是否安全。
- migration / backfill 是否分批、幂等、可重启、有限速并可观测。
- 代码回滚后数据是否仍可读；不可逆变更是否有前滚或补偿方案。

证据：schema/migration、历史数据样本、混合版本测试、backfill 记录和回退演练。

## 7. Release And Recovery

适用信号：用户明确询问发布风险，或变更涉及 migration、配置、feature flag、健康探针、长任务、高影响副作用或不可逆行为。

- 候选 commit、制品、migration、配置和目标环境是否明确。
- 风险是否可以用小批量、灰度、feature flag 或限制租户/地域来缩小爆炸半径。
- secret、key、certificate、token 和 webhook secret 轮换是否支持新旧版本共存、双版本验证、撤销、回滚和泄露响应。
- 配置、feature flag、CORS、TLS、trusted proxy、缓存和对象存储策略的默认值是否安全失败。
- 是否定义了继续放量和停止放量的变更特定信号。
- 失败时是回滚代码、前滚数据、恢复配置还是执行补偿，是否有明确路径。
- readiness/liveness/startup 探针和超时变更是否可能放大故障。
- 回退、kill switch 或紧急停止是否在足够等价的环境中验证过。

证据：发布计划、flag/config 默认值、健康信号、停止条件、回退/补偿步骤和演练结果。

## 8. Operational Evidence And Audit

适用信号：变更会进入生产，且失败后需要快速发现、界定影响、恢复或追溯敏感操作。

- 日志、指标和 trace 是否能按 service、env 和 version 区分候选变更。
- 关键路径是否有业务成功率、状态漂移、积压或资产差异等变更特定信号。
- request/trace/business key 是否能串起请求、幂等记录、异步事件和外部副作用。
- 人工重放、补偿、权限变更、配置发布和回滚是否记录 actor、reason、target 和影响范围。
- secret 读取、轮换、撤销、权限变更、上传扫描失败、对象 ACL 变更和预签名 URL 生成是否有可审计事件。
- 日志是否避免记录 token、凭据和不必要的个人信息，日志管道故障是否会拖垮业务路径。
- 告警是否能触发负责人和明确恢复动作，而不只生成无人处理的信号。

证据：仪表盘/查询、告警规则、审计事件、关联字段、脱敏规则和故障演练。

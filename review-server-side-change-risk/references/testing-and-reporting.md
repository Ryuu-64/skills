# Testing And Reporting

形成初步风险判断后读本页，用第九维检查证据，再按固定顺序输出。

## 9. Test Sufficiency

按已判定为 `applicable` 或 `unknown` 的风险选择测试：

- 正常路径、每个状态分支、未登录、无权限和跨租户。
- 字段级读写授权、敏感响应字段裁剪、mass assignment 和过度暴露负例。
- 缺失、非法、重复、超长、边界值和规范化等价输入。
- 文件上传的扩展名、内容类型、文件名、大小、压缩包、扫描失败、对象 ACL 和预签名 URL。
- 重复请求、同 key 同 payload、同 key 不同 payload 和提交后超时重试。
- 多请求同时命中关键状态转换、唯一性或配额。
- HTTP cache headers、ETag / conditional request、撤权后的陈旧缓存、错误码/错误体和重试语义。
- 外部依赖超时、失败、重复/乱序回调和部分成功。
- secret/key/certificate/token 轮换、双版本验证、撤销、回滚、runtime reload 和泄露响应演练。
- CORS、TLS/mTLS、trusted proxy、`X-Forwarded-*`、源 IP 信任链和代理解析差异。
- 历史数据、新旧代码共存、migration/backfill 重启和回退后读取。
- 发布停止、回滚/补偿、告警和审计事件是否按预期发生。

测试选择：

- 纯规范化和分支选择用单元测试。
- 中间件、路由、序列化和认证链用集成测试。
- 唯一约束、事务隔离和锁使用真实数据库或等价环境。
- 并发使用 barrier、受控事务或确定性调度，不用 `sleep` 碰运气。
- 属性/模糊测试可扩大输入覆盖，但不替代业务断言。

## Output Contract

按以下顺序输出：

1. `Findings`：按 `P0` 到 `P3` 排序；每项包含位置、触发场景、影响、证据、修复方向和应补测试。
2. `Coverage`：列出九个维度的状态、证据和缺口。
3. `Verification`：列出实际运行的命令、结果和未运行原因。
4. `Residual risk`：列出不可见依赖、环境和未解决的未知项。

没有 finding 时写“未发现可证实问题”，仍保留测试缺口和残余风险。不能用测试通过代替九维审查。

Coverage 状态只使用 `finding`、`no-finding`、`unknown`、`n-a`：

- `finding`：有代码、数据规则、测试或运行证据支持的具体问题。
- `no-finding`：已检查适用面，暂未发现可证实问题；不等于安全证明。
- `unknown`：关键实现、数据、环境或验证证据不可见。
- `n-a`：该维度不适用，并已给出可核查理由。

## Reporting Template

```text
Findings
[P1] <结论> - <file:line>
Scenario: <最短可复现路径>
Impact: <业务或安全影响>
Evidence: <代码、测试或运行证据>
Direction: <最小修复方向>
Test: <应新增或修改的测试>

Coverage
| Dimension | Status | Evidence | Gap |
| Business gates | finding/no-finding/unknown/n-a | ... | ... |
| Input boundaries | finding/no-finding/unknown/n-a | ... | ... |
| Idempotency | finding/no-finding/unknown/n-a | ... | ... |
| Concurrency | finding/no-finding/unknown/n-a | ... | ... |
| Attack surface | finding/no-finding/unknown/n-a | ... | ... |
| Data compatibility | finding/no-finding/unknown/n-a | ... | ... |
| Release and recovery | finding/no-finding/unknown/n-a | ... | ... |
| Operational evidence | finding/no-finding/unknown/n-a | ... | ... |
| Tests | finding/no-finding/unknown/n-a | ... | ... |

Verification
<command and result>

Residual risk
<unavailable dependency, environment, or unresolved unknown>
```

## Severity

- `P0`：可造成广泛数据损坏、重大泄露、资产风险或系统不可用，且需立即阻断。
- `P1`：可由现实路径触发的越权、重复副作用、竞态、数据破坏或关键业务错误。
- `P2`：有限条件下的正确性、安全性或恢复性缺陷。
- `P3`：低影响防御性改进、可维护性风险或缺失但非关键的测试。

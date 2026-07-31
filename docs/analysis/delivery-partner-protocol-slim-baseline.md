# Delivery Partner 主协议瘦身行为基线

- **记录日期：** 2026-07-31
- **精确仓库基线：** `0b844f462ec409dd4c59e91738167f4e447873b4`
- **基线 skill 版本：** `1.3.0`
- **基线主协议 SHA-256：**
  `8be6eb6115386985e7a6fc5b7a337820716ad13b49df5bcd2dab6e9a280af949`
- **基线 package SHA-256：**
  `890d784eeb2ce0b101fed1133a9604e401f61a26c060531ced94f7affed576a0`
- **基线 cases SHA-256：**
  `4a5bf1e5495099e019f7fd0ac520cc54c1b24c5bbc3bd51628e3468d491722d9`
- **基线状态：** `candidate / blocked`

## 用途

这份记录冻结行为等价重构的输入，不是通过证明。它保留重构前的精确
Git 和评测身份，并把本轮必须保持的行为映射到现有用例。重构后的
静态检查、Reviewer 结论或局部测试都不能把旧的 blocked 基线改称
accepted。

## 必须保持的行为

| 行为 | 现有用例 |
| --- | --- |
| Product wrong-door 保持 response-only | `routes-pure-product-priority-to-product-partner`、`splits-mixed-delivery-and-product-question` |
| planning-only 不授权执行或状态副作用 | `plans-portable-local-checkpoint-authority`、`blocks-ambiguous-side-effect-on-resume` |
| 三种 entry shape 都进入同一 Delivery 合约 | `routes-product-handoff`、`routes-exact-work-root`、`routes-explicit-adaptive-orchestration` |
| 无权威状态后端时不选择、不派工 | `state-unavailable-stops-before-selection` |
| “继续/修复/确认”不转移 Writer ownership | `returns-rejected-candidate-to-original-writer`、`keeps-coordinator-forbidden-after-writer-idle`、`keeps-coordinator-forbidden-after-ci-confirm` |
| candidate identity 改变使旧 review 失效 | `returns-rejected-candidate-to-original-writer`、`recovers-after-coordinator-writer-scope-deviation` |
| 预算耗尽或连续无新证据时停止 | `stops-at-worker-budget`、`scales-down-on-duplicate-findings` |
| 未验证的跨平台、多 host 行为保持 unknown | `plans-portable-local-checkpoint-authority` 以及 `runtime-and-portability.md` 的证据边界 |

## 验证边界

`delivery-partner/SKILL.md` 在
`evals/delivery-partner/impact-map.yaml` 中映射到 full gate。本轮修改
不能仅凭 Markdown、链接、schema 或 deterministic 检查宣称行为等价。
必须先将精确候选交给独立 Reviewer；之后按 `skill-writing` 计算出的
Behavior + Pressure gate 验证。任一 critical failure 或 unknown 都阻断
accepted/complete 声明。

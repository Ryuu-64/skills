# Research Claim Review

用于逐条审查已有草稿、结论、benchmark 或资料包中的研究主张。它回答“这条 claim 在当前证据下应接受、修改、拒绝还是保留为未核验”，不负责判断整组 research 是否足够支撑最终输出。

## When To Use

遇到以下情况时使用：

- 用户明确要求 review、fact-check 或逐条验证一组已有主张。
- 写入前出现定量、因果、比较、benchmark、引语、时效性、争议性或高风险 claim。
- 资料包包含多条强弱不一的结论，需要先决定哪些能进入 `wiki/` 或公开输出。

如果问题是“research 整体够不够、能否停止、能否写 wiki / 博客 / 决策”，改用 `references/research-quality-evaluation.md`。

## Required Context

审查前先确认：

1. 待审查的准确原文或草稿。
2. 每条 claim 的对象、时间、版本、单位、样本或人群、比较基线和预期用途。
3. 已提供或已找到的来源，以及 claim 对应的具体证据位置。
4. 用户希望据此得出的结论强度。

来源调查、SIFT、source fitness、证据链独立性和冲突处理以 `references/fact-check-source-evaluation.md` 为唯一规则源；事实、经验、推测和不确定性的表达以 `references/fact-check-output-contract.md` 为准。

## Review Protocol

1. **拆分**：把复合句拆成可独立验证的原子 claim；区分事实、因果、比较、预测、经验和推荐。
2. **定界**：保留日期、版本、单位、样本、benchmark 设置、比较基线和适用场景；缺少这些信息时先收窄 claim。
3. **映射**：为每条 claim 指向实际支持它的来源和具体证据，并检查 source role 与 claim 是否适配；来源只提供背景而不直接支持时，不算已映射。
4. **交叉检查**：核对原始出处、独立证据链、反例、方法限制和冲突证据。因果 claim 需要比相关性或经验材料更强的证据，引语需要核对原文和上下文。
5. **裁决**：按当前证据给出 verdict 和 confidence，并说明仍会改变判断的证据。

## Verdicts

| Verdict | 使用条件 |
| --- | --- |
| `accept` | 可靠证据直接支持经过定界后的措辞，且没有未处理的关键冲突。 |
| `revise` | 核心方向有支持，但原措辞过强、范围过宽、版本或条件不准确；必须给出建议改写。 |
| `reject` | 最佳可用证据与 claim 明确冲突，或原始来源不能推出该结论。 |
| `unverified` | 证据不足、不可追溯、来源冲突未解决，或当前无法可靠判断。 |

`accept` 只表示证据支持当前定界后的 claim，不表示它在所有时间和场景下绝对正确。

## Confidence

- `high`：有直接、可追溯且相互独立的高可信来源，关键边界已核对。
- `medium`：主要证据可信，但仍有有限的范围、方法或交叉验证缺口。
- `low`：证据稀疏、间接、同质、过时或存在未解决冲突。

## Output Contract

默认输出：

| Claim | 类型与边界 | 证据、来源角色与适配性 | Verdict | Confidence | 建议改写或未解决风险 |
| --- | --- | --- | --- | --- | --- |
| ... | ... | ... | `accept / revise / reject / unverified` | `high / medium / low` | ... |

表格后补充：

1. `Summary`：各 verdict 数量和真正阻塞写入或发布的 claim。
2. `Next checks`：最多 3 个最有信息增益的补查动作；无需补查时明确说明。
3. `Distill`：用户明确要求只审查或不写入时，仅返回结果；其他情况仍按主 `SKILL.md` 的 Task Router、Research Gate 和 Wiki 晋升门禁决定是否写回。

逐条审查结束后，如需判断整组 research 能否支撑回答、wiki、公开文章或决策，再执行 `references/research-quality-evaluation.md`。

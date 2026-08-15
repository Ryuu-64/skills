# Research Quality Evaluation

用于判断已有 research 是否足够支撑当前输出，而不是继续无边界搜索。本文件完整定义 agent 执行协议，不依赖 Wiki 页面补充当前规则。

## When To Use

遇到以下情况必须使用：

- 用户问“research 够不够”“是否缺少广度/深度”“能不能停”“能不能写 wiki/博客/决策”。
- research distillation 准备收口，且主题有争议、高风险、来源稀疏、来源同质或结论会沉淀进 wiki。
- review 已有 `wiki/`、`sources/` 或外部资料包，判断是否需要继续查证。

## Inputs

评估前先列出四类输入：

1. 原始问题和目标输出等级。
2. 已读 `wiki/`、`sources/`、外部来源或搜索路径。
3. 当前关键 claims。
4. 已知反例、争议、边界和不确定性。

目标输出等级必须先归类为：`answer`、`wiki`、`public-writing`、`decision`、`systematic-review-plan`。等级越高，所需证据越强。

## Sufficiency Verdict

最终必须给出一个 verdict：

| Verdict | 含义 |
| --- | --- |
| `sufficient-for-answer` | 足够回答轻量问题，但不应直接写成稳定 wiki 结论 |
| `sufficient-for-wiki` | 足够沉淀为 wiki 页或补充既有页 |
| `sufficient-for-public-writing` | 足够支撑公开长文、博客或观点文 |
| `sufficient-for-decision` | 足够支撑产品、工程、组织或高成本决策 |
| `sufficient-for-systematic-review-plan` | 足够形成可复现的系统性证据审查计划，但不表示审查本身已经完成 |
| `insufficient` | 还不够，需要继续 research 或收窄结论 |

如果研究只够较低等级，直接说“够回答，但不够写 wiki/博客/决策”，不要把 verdict 抬高。

## Six Checks

逐项判断缺口，必要时用 `ok / partial / missing` 标注：

| 维度 | 检查问题 | 常见补救 |
| --- | --- | --- |
| 任务适配 | 证据强度是否匹配输出风险和用途？ | 降低输出等级、补高质量来源或收窄 claim |
| 检索广度 | 是否覆盖术语、来源类型、立场、时间脉络和应用场景？ | 扩关键词、找反方、补经典来源和近期版本 |
| 证据深度 | 关键 claim 是否看到原文、方法、样本、指标、限制？ | 回到原始论文、官方文档、标准、方法指南或高质量综述 |
| 综合质量 | 是否形成论证结构，而不是资料堆？ | 整理概念关系、争议地图、证据等级和边界 |
| 可复核性 | 关键 claim 能否追到来源页、原始 URL 或 source 文件？ | 建 claim-to-source 映射，补来源页或引用锚点 |
| AI 特有风险 | 是否排查引用幻觉、搜索污染、拼贴综合和过度类比？ | 抽查最强、最新、最反直觉、最可行动的 claim |

## Output Contract

评估输出用这个顺序：

1. `Verdict`: 一个 sufficiency verdict，并说明“足够用于什么，不足用于什么”。
2. `主要缺口`: 按广度、深度、综合、复核、AI 风险列出真正阻塞的缺口；没有阻塞就说无。
3. `下一步`: 给出最多 3 个最有信息增益的 research 动作，或说明可以停止。
4. `写回建议`: 判断是否应写入 `wiki/`、`sources/`、`inbox/`，或只在最终回答中说明边界。

## Stop Conditions

满足以下条件时可以停止 research：

- 新来源只重复已有结论，没有增加新术语、新边界、新反例或更高质量证据。
- 关键 claim 已有可靠来源链，重要争议有独立来源覆盖。
- 已明确写出适用范围、证据强度、不能推出什么。
- 当前任务风险等级不需要继续提高证据等级。
- 已说明什么证据会改变判断。

以下情况不能停止：

- 来源集中在同一作者、机构、转载链或 AI 摘要链。
- 主题明显有争议，但没有反方或替代解释。
- 结论很强，却只有二手总结、榜单、博客摘抄或搜索摘要。
- AI 类比被写成机制等同。
- 没有 claim-to-source 映射。

## Distillation Rule

只有 verdict 是 `sufficient-for-wiki`，或其他 verdict 的证据另行通过了 `wiki` 目标的全部检查，且产生可复用结论时，才按主 `SKILL.md` 的 Distill 路由和 Wiki 晋升门禁写回。`sufficient-for-public-writing`、`sufficient-for-decision` 与 `sufficient-for-systematic-review-plan` 不自动等于 `sufficient-for-wiki`。

如果 verdict 是 `insufficient`，停止在 `sources/` 或 `inbox/` 作为未完成研究记录，不新增或晋升稳定 wiki 结论。已有 draft wiki 的修订也只能收窄结论或标记 `needs-sources`，且仍需显式 wiki 授权与晋升门禁。

# Knowledge Review

Knowledge review 输出需要人或 Agent 分批判断的候选清单，不阻断日常提交。一次处理一个主题簇，
优先修复、合并或收窄，不因候选命中就自动删除内容。

## Wiki 缺少来源说明

标记含事实结论、操作建议或技术判断，却没有来源段、`sources` provenance 或来源说明的 wiki
页面。

- 外部事实：优先复用或新增 `references/` 中的 concept，并记录实际来源材料。
- 本地经验：补充适用项目、版本或环境边界。
- 纯导航页：可以没有外部来源材料，但应有清楚的导航结构。

## Orphan wiki page

标记不在主题导航或相关页面入链中的 wiki 页面。判断它是有效 leaf、待接入页面、
重复页面还是暂存研究笔记，再选择接入、合并或移到合适层级；不要直接删除。

## 承担证据角色的裸 URL

只标记承担证据角色的裸 URL，例如位于来源小节，或被“根据、官方、论文、benchmark、report”
等证据语气引用的文档、论文、标准、博客、新闻或 issue。

排除 fenced code、localhost、`example.com`、占位域名、API 示例，以及 shell、配置、Mermaid、
HTML、JSON、XML 或 YAML 片段中的 URL。

已有对应 concept 时改为对该 concept 的引用；高价值新材料先在 `references/` 建 concept；低价值
链接移除或降级为延伸阅读；实际是示例时放入代码块或明确标注。

## Reference concept 承载稳定综合

标记包含大量规范性建议、决策矩阵、长期结论，或被多个 wiki 页面复用却没有综合页的
`references/` concept。该 concept 保留原始摘要、事实、出处和影响页面；在 wiki 中另行新增或
更新基于这些来源形成的结构、比较、解释或方法，并由 wiki 回链该 concept。

## Wiki 绕过 references 层

标记直接堆积外部链接、混合资料摘要与稳定结论，却没有对应 `references/` concept 的 wiki
页面。每次只处理一个页面：复用已有 concept，为高价值材料新增 concept，移除或降级低价值
链接。

## Evidence coverage gap

`references/` concept 短小本身不是问题。只有 wiki 的强结论、比较、推荐或跨场景外推超出
来源覆盖时才标记。

按顺序处理：

1. 收窄结论到现有证据支持的范围。
2. 标明版本、场景、证据边界和待补项。
3. 若强结论值得保留，使用 `research` skill 补充适配且独立的证据。
4. 无法补齐时，若证据缺口影响页面的主要结论，将页面的 `status` 设为 `draft`；若只影响
   局部内容且不改变主要结论，在相关小节标明“待补来源”并列出具体缺口。`status` 的允许值
   以 [Metadata contract](metadata-contract.md) 为准。

## 来源目录缺项

标记未进入 `wiki/知识库/来源管理/来源目录.md` 的 `references/` concept，迁移期间也检查
`sources/` 旧 concept。按主题簇补入目录，不按日期全量倾倒；只改目录，不顺手改写 concept
正文。暂时无法分类时进入明确的临时分类，后续再整理。

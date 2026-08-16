# Knowledge Review

Knowledge review 输出需要人或 Agent 分批判断的候选清单，不阻断日常提交。一次处理一个主题簇，
优先修复、合并或收窄，不因候选命中就自动删除内容。

## Missing source section

标记含事实结论、操作建议或技术判断，却没有来源段、source 引用或来源说明的 wiki 页面。

- 外部事实：优先复用或新增 source。
- 本地经验：补充适用项目、版本或环境边界。
- 纯导航页：可以没有外部 source，但应有清楚的导航结构。

## Orphan wiki page

标记不在 `index.md`、主题导航或相关页面入链中的 wiki 页面。判断它是有效 leaf、待接入页面、
重复页面还是暂存研究笔记，再选择接入、合并或移到合适层级；不要直接删除。

## Source-like bare URL

只标记承担证据角色的裸 URL，例如位于来源小节，或被“根据、官方、论文、benchmark、report”
等证据语气引用的文档、论文、标准、博客、新闻或 issue。

排除 fenced code、localhost、`example.com`、占位域名、API 示例，以及 shell、配置、Mermaid、
HTML、JSON、XML 或 YAML 片段中的 URL。

已有 source 时替换为 source 引用；高价值新来源先建 source；低价值链接移除或降级为延伸阅读；
实际是示例时放入代码块或明确标注。

## Source carrying synthesis

标记包含大量规范性建议、决策矩阵、长期结论，或被多个 wiki 页面复用却没有综合页的 source。
source 保留原始摘要、事实、出处和影响页面；稳定综合移入 wiki，并由 wiki 回链 source。

## Wiki bypassing the source layer

标记直接堆积外部链接、混合资料摘要与稳定结论，却没有对应 source 层的 wiki 页面。每次只处理
一个页面：复用已有 source，为高价值链接新增 source，移除或降级低价值链接。

## Evidence coverage gap

source 短小本身不是问题。只有 wiki 的强结论、比较、推荐或跨场景外推超出来源覆盖时才标记。

按顺序处理：

1. 收窄结论到现有证据支持的范围。
2. 标明版本、场景、证据边界和待补项。
3. 若强结论值得保留，使用 `research` skill 补充适配且独立的证据。
4. 无法补齐时，将页面或小节标记为 `draft`、`seed` 或 `needs-sources`。

不要为增加篇幅而扩写 source，也不要把二手说法改写成稳定事实。

## Incomplete source catalog

标记未进入 `wiki/知识库/来源管理/来源目录.md` 的 source。按主题簇补入目录，不按日期全量
倾倒；只改 catalog，不顺手改写 source 正文。暂时无法分类时进入明确的临时分类，后续再整理。

## Report

对每个候选报告文件、规则、证据、建议动作和是否需要 research。区分确定事实与语义判断；
没有逐页检查或没有修复时，不声称审计已经清零。

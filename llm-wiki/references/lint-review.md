# Review Lint

Review lint 输出“值得人或 agent 分批判断的候选清单”。它不阻断日常提交。

## 检查项

### Wiki 页缺来源段

候选条件：

- `wiki/` 页面没有 `## 来源`、`## Sources`、`## References`、`## Background`、`## Source Notes` 等来源标记。
- 页面含事实性结论、操作建议、技术判断，但没有任何 source 或来源说明。

处理方式：

1. 本地经验或项目实践：补 `## Source Notes` 说明来源上下文。
2. 外部资料结论：优先复用已有 source。
3. 无 source 但结论值得保留：新建 source。
4. 纯导航页：可无外部 source，但应有 Related 或导航结构。

### 孤儿页

候选条件：

- 没有入链，且不在 `index.md`、`来源目录`（Source Catalog）或主题导航页中。
- 没有明显相关页面指向它。
- 只有日志或 source 指向，但没有进入 wiki 概念网络。

处理方式：

1. 判断是否是有效 leaf note。
2. 有价值：接入主题页、Related、`来源目录`（Source Catalog）或上级 overview。
3. 过期/重复：合并到更权威页面并修复反链。
4. 暂存/研究笔记：移入更合适目录或标记为 draft，不直接删除。

### 来源型裸 URL

只检查“来源型 URL”，不要把所有裸 URL 都当成风险。

满足任一条件时，按来源型 URL 处理：

- 出现在 `## 来源` / `## Sources` / `参考` / `References` 小节。
- 前后文本包含“来源、参考、官方、文档、论文、资料、see、docs、paper、blog”等来源语义。
- URL 指向论文、官方文档、标准、博客、新闻、GitHub issue/PR，并且正文用它支撑事实判断。
- 同一段落含有“根据、说明、指出、发布、定义、best practice、benchmark、report”等证据语气。

默认不按来源型 URL 处理：

- fenced code block 中的 URL。
- `localhost`、`127.0.0.1`、`example.com`、`backend_upstream`、`your-domain.com` 等示例或占位 URL。
- API 示例路径、错误类型 URL、OpenAPI 示例。
- shell、Nginx、Docker、Kubernetes、Mermaid、HTML、JSON、XML、YAML 等配置或代码片段中的 URL。

修复策略：

1. 若已有对应 `sources/` 页，替换为 source 引用。
2. 若没有 source 但值得长期保留，新建 source 页并补 frontmatter、摘要和影响页面。
3. 若不值得长期保留，移除或降级为普通说明。
4. 若实际是示例、配置或代码，放入代码块或明确标注为示例。

### Source 页承担综合结论

候选条件：

- `sources/` 页出现大量规范性建议、决策矩阵、长期维护结论。
- 页面有多个 `## 结论` / `## Recommendation` / `## Decision` 类小节。
- source 页被多个 wiki 页面反复引用，却没有对应 wiki 综合页。

处理方式：

- source 页保留原始摘要、事实摘录、出处、影响页面。
- 把稳定判断迁移或抽取到 `wiki/` 主题页。
- wiki 页回链 source，source 页标记影响页面。

### Wiki 页直接堆外部来源链接

候选条件：

- wiki 页有长 `## Sources` 外部链接列表，但没有对应 source 层。
- 同一页面外部 Markdown links 很多，且正文用它们支撑事实判断。
- 页面混合资料摘要、长期结论、临时链接清单，导致维护边界不清。

处理方式：

1. 每次只处理一个 wiki 页。
2. 高频综合页优先：`wiki/计算机/人工智能/LLM/`、`wiki/计算机/后端/`、`wiki/计算机/人工智能/Agent 工程/`、`wiki/计算机/Unity/`。
3. 已有 source 的链接替换为 source 引用。
4. 没有 source 的高价值链接新建 source。
5. 低价值链接移除或降级为延伸阅读。

### Wiki 页来源覆盖不足

source 单薄本身不是结构错误。Review lint 只标记“页面结论超出证据覆盖”的候选，不因为 source 篇幅短、数量少或摘录克制而阻断提交。

候选条件：

- wiki 页有来源段，但只引用单一来源，却写出跨场景、跨版本、跨人群或强推荐结论。
- wiki 页包含比较、最佳实践、风险判断、决策建议，但来源只支持局部事实或单一案例。
- source 页只有 URL/frontmatter，没有摘出能支撑 wiki 结论的关键证据。
- wiki 页把尚未交叉验证的二手说法写成稳定结论。

处理方式：

1. 优先收窄 wiki 结论，使其只覆盖当前 source 能支持的范围。
2. 在 `## 来源` 或 `## Source Notes` 标出证据边界、版本、场景和待补来源。
3. 若结论值得长期保留但证据不足，补充更高可信度或独立来源；外部事实优先按来源可信度层级处理。
4. 不为了显得“厚”而扩写 source 页；source 保持证据层，综合判断留在 wiki 页。
5. 无法当场补齐时，可把页面或小节标为 `draft` / `needs-sources` / `seed`，并留下具体待补项。

### 来源目录不完整

候选条件：

- `sources/` 页面未出现在 `wiki/知识库/来源管理/来源目录.md`。

处理方式：

1. 按主题簇分批补，不按日期全量倾倒。
2. 每批只改 catalog，不改 source 正文。
3. 新 source 必须进入最贴近的主题 section。
4. 如果找不到主题，先补到临时 Misc，再后续重组。

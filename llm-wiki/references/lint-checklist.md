# Lint Checklist

本文件是 llm-wiki 质量检查入口。默认只读这里；需要细节时再按任务打开对应 reference。

## 默认规则

- 日常维护后默认跑 **Hard lint**。
- Review lint 只输出候选清单，不阻断提交。
- Publish lint 只在准备静态站点发布时运行。
- External link health 是独立任务，不纳入普通 lint 门禁。
- 发现问题优先修复，少做删除；语义类问题分批处理。

## 链接检查口径

- `\[\[...\]\]` 指向 `wiki/` 页面：合法，按主题链接处理。
- `\[\[...\]\]` 指向 `sources/` 页面：合法，按 Obsidian 证据节点处理，不作为风险。
- Markdown 相对链接指向 `sources/` 页面：合法，按普通文件链接处理。
- 只有无法解析到现有 `wiki/` 或 `sources/` 文件的链接才算断链。
- 若裸 URL 是资料来源，应优先落到 `sources/`；若是示例 URL、配置片段或代码片段，应放在代码块或明确标注为示例。

## Lint 分层

### Hard lint

每次维护后检查；失败应修复。

- `wiki/` 和 `sources/` frontmatter 必填字段，且 frontmatter 能被结构化解析。
- `wiki/` 与 `sources/` 的 note identity 不冲突。
- wikilink 目标可解析到 `wiki/` 或 `sources/`。
- Markdown 相对链接目标存在。
- `index.md` 和 `来源目录`（Source Catalog）的已有导航目标存在。

细节见 `references/lint-hard.md`。

### Review lint

只输出候选清单，分批判断。

- wiki 页没有来源段。
- 孤儿 wiki 页未接入 `index.md` 或相关主题页。
- 来源型裸 URL 未落到 `sources/`。
- source 页开始承担综合结论，应升格到 `wiki/`。
- wiki 页直接堆外部链接而没有 source 层。
- wiki 页有来源，但来源覆盖不足以支撑页面中的强结论、比较或建议。
- `来源目录`（Source Catalog）未收录所有 source。

细节见 `references/lint-review.md`。

### Publish lint

仅在准备静态站点发布时运行。

- wikilink 转换。
- Markdown / route links。
- Anchor validation。
- Asset validation。
- HTML / MDX compatibility。
- Privacy and scope。

细节见 `references/lint-publish.md`。

### External link health

独立任务，不阻断日常提交。

- `source_url` health report。
- `sources/` body URL report。
- `wiki/` evidence URL report。
- preservation pass。

细节见 `references/lint-external-links.md`。

## Tooling Contract

当前 hard lint 工具入口为仓库根下的 `$LLM_WIKI_ROOT/scripts/lint-wiki.ts`。默认 `--hard`；review / external / publish 目前只有规则 reference，CLI 尚未实现，后续实现时应保持 report-only。

细节见 `references/lint-tooling.md`。

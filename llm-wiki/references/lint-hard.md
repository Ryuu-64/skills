# Hard Lint

Hard lint 检查确定会破坏 vault 内导航或元数据契约的问题。每次维护后都应运行，失败应修复。

## 检查项

### Frontmatter

- `wiki/` 必填：`title`、`aliases`、`tags`、`status`、`created`、`updated`。
- `sources/` 必填：`title`、`source_type`、`source_url`、`status`、`created`、`reviewed`、`tags`。
- frontmatter 必须能被结构化解析。
- 日期字段应能解析为 ISO date。

### Note identity

对 `wiki/` 和 `sources/` 建立 note identity 表：

- basename。
- vault-relative path without `.md`。
- frontmatter `title`。
- frontmatter `aliases`。

同一 identity 指向多个页面时应阻断，因为短 wikilink 会变得不可预测。

### Wikilink resolution

支持这些 Obsidian 风格：

- `\[\[Page\]\]`
- `\[\[Page|Label\]\]`
- `\[\[Page#Heading\]\]`
- `\[\[#Heading\]\]`

Hard error：

- target file 不存在。
- target file 解析到多个候选。

Warning：

- fragment 缺失或无法确认。
- block reference 缺少解析支持。

等 Obsidian heading / block id 解析实现稳定后，再把 `\[\[Page#Heading\]\]`、`\[\[Page#^block-id\]\]` 的 fragment 缺失升格为 hard error。

### Markdown relative links

Hard lint 只检查本地相对链接：

- `./page.md`
- `../sources/source.md`
- `./assets/image.png`

不纳入 hard lint：

- `http://`、`https://`、`mailto:` 等外部链接。
- Obsidian app/file 特性链接。
- 未来站点 route。

Same-page Markdown anchor 先按 warning 处理，发布静态站点前再进入 publish lint。

### Navigation targets

`index.md` 与 `wiki/知识库/来源管理/来源目录.md` 中出现的本地导航目标必须存在。

边界：

- 导航链接断掉是 hard error。
- `来源目录`（别名 Source Catalog）是否收录所有 source 是 review lint。

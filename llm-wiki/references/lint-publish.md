# Publish Lint

Publish lint 是未来把 llm-wiki 发布为静态站点时才启用的构建门禁。它检查转换后的发布产物，不要求 Obsidian 源文件放弃 wikilink。

## 运行边界

- 日常维护不运行 publish lint。
- 准备静态站点发布时运行。
- 先生成临时 publish workspace，再检查转换产物。
- 只有发布分支或 release job 才把 publish lint 作为阻断门禁。

## 检查项

### Wikilink 转换

发布前必须把 Obsidian wikilink 转成目标站点可识别链接，或选择原生支持 wikilink 的发布器。

要覆盖：

- `\[\[Page\]\]`
- `\[\[Page|Label\]\]`
- `\[\[Page#Heading\]\]`
- `\[\[#Heading\]\]`
- 未来若出现 `!\[\[asset\]\]`，也要转换为图片/附件引用。

失败条件：

- 转换后目标 route 不存在。
- display label 丢失。
- heading fragment 转换后无法定位。
- source / wiki 同名或 alias 歧义导致 route 不稳定。

### Markdown / route link validation

转换产物应检查：

- Markdown 相对链接目标存在。
- 站点 route 存在。
- nav / sidebar / index 目标存在。
- root absolute links 是否符合目标生成器规则。
- unrecognized links 是否需要保留、重写或忽略。

### Anchor validation

按目标生成器的 heading slug 规则检查：

- same-page anchors。
- cross-page anchors。
- wikilink heading fragments 转换后的 anchors。
- 非英文 heading、标点、括号、斜杠等 slug 差异。

当前不要把 anchor 规则升格为日常 hard lint，因为 Obsidian、GitHub、MkDocs、Docusaurus 的 slug 规则可能不同。

### Asset validation

发布前要检查：

- Markdown 图片路径存在。
- `assets/` 附件被复制到站点输出。
- 远程图片是否允许，是否需要缓存。
- 大文件、私密文件、非公开附件是否被错误发布。

### HTML / MDX compatibility

如果采用 Docusaurus/MDX，raw HTML、JSX-like 文本、尖括号泛型、数学/图表块都可能触发解析问题。

处理原则：

- 先在转换产物上跑构建，不要用简单正则直接判全库 HTML 风险。
- 真实 HTML 可以保留、转义或转换为 Markdown。
- 代码块中的 HTML / XML / 泛型不应误报。

### Privacy and publication scope

发布站点前必须确认：

- `sources/` 是否全部公开。
- `inbox/` 默认不发布。
- 内部项目名、URL、账号、环境变量、截图、日志是否需要脱敏。
- `logs/` 月度日志是否公开。
- Source URL 是证据链接，不等于可公开全文转载。

# Lint

日常维护后运行 hard lint。它只检查确定会破坏 vault 元数据或导航契约的问题；语义质量审计
另读 `references/knowledge-review.md`。

## Hard checks

### Frontmatter

- `wiki/` 必填：`title`、`aliases`、`tags`、`status`、`created`、`updated`。
- `sources/` 必填：`title`、`source_type`、`source_url`、`status`、`created`、`reviewed`、`tags`。
- frontmatter 必须能结构化解析，日期字段必须能解析为 ISO date。

### Note identity

为 `wiki/` 和 `sources/` 索引 basename、vault-relative path（不含 `.md`）、frontmatter
`title` 和 `aliases`。同一 identity 指向多个页面时阻断，因为短 wikilink 会产生歧义。

### Links

支持 `[[Page]]`、`[[Page|Label]]`、`[[Page#Heading]]` 和 `[[#Heading]]`。

- target 不存在或解析到多个候选：hard error。
- fragment 缺失、无法确认或 block reference 尚未完整支持：warning。
- Markdown 本地相对链接的目标必须存在。
- 外部 URL、Obsidian app/file 链接和未来站点 route 不属于 hard lint。
- same-page Markdown anchor 暂按 warning。

Wikilink 可以指向 `wiki/` 或 `sources/`。只有无法解析到现有页面的链接才是断链。来源型外部
URL 应优先落到 `sources/`；示例 URL 或配置片段应放入代码块或明确标为示例。

### Navigation

`index.md` 和 `wiki/知识库/来源管理/来源目录.md` 中已有的本地导航目标必须存在。来源目录
是否收录所有 source 属于 review lint，不阻断 hard lint。

## Run the CLI

入口为 Skill 包内的 `scripts/lint-wiki.mjs`。始终以已确认的 `LLM_WIKI_ROOT` 为 workdir，
通过 Skill 根目录调用脚本：

```powershell
node <llm-wiki-skill-root>/scripts/lint-wiki.mjs [--hard] [--all] [--changed] [--json] [--markdown] [--out reports/wiki-lint.json]
```

- 无参数等同 `--hard`，输出简短摘要。
- `--all` 当前等同 hard lint。
- `--changed` 当前仍读取全库并运行完整 hard lint，因为短 wikilink 依赖全库 identity。
- `--json` 或 `--markdown` 选择输出格式；`--out` 写入报告文件。
- 不支持 `--review`、`--publish`、`--external`、`--fix` 或 `--strict`。

Exit codes：hard error 为 `1`；解析器内部错误、无效 root 或不支持的参数为 `2`；只有 warning
时为 `0`。

推荐调用：

```powershell
# Agent 写入后
node <llm-wiki-skill-root>/scripts/lint-wiki.mjs --hard

# Pre-commit
node <llm-wiki-skill-root>/scripts/lint-wiki.mjs --hard --changed

# 定时报告
node <llm-wiki-skill-root>/scripts/lint-wiki.mjs --hard --json --out reports/wiki-lint.json
```

发现 hard error 时先修复。warning 不阻断；需要语义判断的问题分批按 Knowledge review 处理。

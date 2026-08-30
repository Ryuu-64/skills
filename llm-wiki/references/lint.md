# Lint

日常维护后运行 hard lint。它只检查确定会破坏 vault 元数据或导航契约的问题；语义质量审计
另读 `references/knowledge-review.md`。

## Hard checks

### Frontmatter

除任意层级的保留文件 `index.md`、`log.md` 外，扫描仓库中的全部 Markdown，并按
[Metadata contract](metadata-contract.md) 中可机械判定的字段结构校验 frontmatter。缺少
frontmatter、缺少必填字段、字段为空或已出现的可选字段结构不合法时报告 hard error。

YAML 使用 PyYAML `BaseLoader` 解析成字符串、列表和映射，并拒绝任意层级的重复 key。

### Note identity

为 `wiki/`、`references/` 和迁移期间存在的旧 `sources/` 索引 basename、vault-relative path
（不含 `.md`）、frontmatter `title` 和 `aliases`。同一 identity 指向多个页面时阻断，因为短
wikilink 会产生歧义。

### Links

支持 `[[Page]]`、`[[Page|Label]]`、`[[Page#Heading]]` 和 `[[#Heading]]`。

- target 不存在或解析到多个候选：hard error。
- fragment 缺失、无法确认或 block reference 尚未完整支持：warning。
- Markdown 本地相对链接的目标必须存在。
- 外部 URL 和 Obsidian app/file 链接不属于 hard lint。
- same-page Markdown anchor 暂按 warning。

Wikilink 可以指向 `wiki/`、`references/` 或迁移期间存在的旧 `sources/`。只有无法解析到现有
页面的链接才是断链。承担 provenance 的外部 URL 应记录在使用它的 concept 的 `sources`
字段中；示例 URL 或配置片段应放入代码块或明确标为示例。

### Navigation

`wiki/知识库/来源管理/来源目录.md` 中已有的本地导航目标必须存在。来源目录是否收录所有
`references/` concept 和尚未迁移的 `sources/` 旧 concept 属于 review lint，不阻断 hard lint。

## Run the CLI

入口为 Skill 包内的 `scripts/lint_wiki.py`，需要 Python 3 和 PyYAML 6.0.3。始终以已确认的 `LLM_WIKI_ROOT` 为 workdir，
通过 Skill 根目录调用脚本：

```powershell
py -3 <llm-wiki-skill-root>/scripts/lint_wiki.py [--hard] [--all] [--json] [--markdown] [--out reports/wiki-lint.json]
```

- 无参数等同 `--hard`，输出简短摘要。
- `--all` 当前等同 hard lint。
- `--json` 或 `--markdown` 选择输出格式；`--out` 写入报告文件。
- 不支持 `--review`、`--publish`、`--external`、`--fix` 或 `--strict`。

Exit codes：hard error 为 `1`；解析器内部错误、无效 root 或不支持的参数为 `2`；只有 warning
时为 `0`。

发现 hard error 时先修复。warning 不阻断；需要语义判断的问题分批按 Knowledge review 处理。

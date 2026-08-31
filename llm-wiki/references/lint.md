# 自动检查

日常维护后运行知识库自动检查。它只检查可以直接判断的元数据和链接问题；需要人工或 Agent
判断的内容质量问题按 [Knowledge review](knowledge-review.md) 处理。

## 检查项目

### Frontmatter

除任意层级的保留文件 `index.md`、`log.md` 外，扫描知识库中的全部 Markdown，并按
[Metadata contract](metadata-contract.md) 检查可以直接判断的字段结构。缺少 frontmatter、缺少
必填字段、字段为空或已出现的可选字段结构不合法时报告阻断性错误。

YAML 使用 PyYAML `BaseLoader` 解析成字符串、列表和对象，并拒绝任意层级的重复 key。

### 页面链接目标

为 `wiki/`、`references/` 和迁移期间存在的旧 `sources/` 索引以下两种链接目标：

- 不含目录和 `.md` 扩展名的文件名；
- 相对于知识库根目录、且不含 `.md` 的路径。

同一个链接目标指向多个页面时报告阻断性错误，因为短 wikilink 无法确定应打开哪个页面。

### Links

检查 `[[Page]]`、`[[Page|Label]]` 和 `[[Page#Heading]]` 中的页面目标。链接显示文字和标题片段
不参与检查；`[[#Heading]]` 也不检查。

- 页面目标不存在或对应多个页面时报告阻断性错误。
- Markdown 本地相对链接的目标必须存在。
- 外部 URL 和 Obsidian app/file 链接不检查。

Wikilink 可以指向 `wiki/`、`references/` 或迁移期间存在的旧 `sources/`。来源目录中的链接也由
上述通用链接检查覆盖；目录是否收录完整按 Knowledge review 处理。

## 运行命令

入口为 Skill 包内的 `scripts/lint_wiki.py`，需要 Python 3 和 PyYAML 6.0.3。始终以已确认的 `LLM_WIKI_ROOT` 为 workdir，
通过 Skill 根目录调用脚本：

```powershell
py -3 <llm-wiki-skill-root>/scripts/lint_wiki.py [--json] [--out reports/wiki-lint.json]
```

- 无参数时输出简短摘要。
- `--json` 输出 JSON；`--out` 将结果写入指定文件。
- 发现阻断性错误时退出 `1`；无问题时退出 `0`；无效 root、不支持的参数或已捕获的内部错误
  退出 `2`。

发现阻断性错误时先修复，再继续维护或提交。

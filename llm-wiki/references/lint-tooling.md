# Lint Tooling

当前 lint 工具入口为 Skill 包内的 `scripts/lint-wiki.mjs`。将包含当前 `SKILL.md` 的目录解析为
`<llm-wiki-skill-root>`，并始终以已确认的 `LLM_WIKI_ROOT` 为 workdir 执行；不要切换到 Skill
目录。脚本因此继续通过当前工作目录定位知识仓库，不要求额外环境变量或配置文件。

当前实现只覆盖 hard lint；review、external、publish 目前只有规则 reference，CLI 尚未实现。

## Current CLI

```powershell
node <llm-wiki-skill-root>/scripts/lint-wiki.mjs [--hard] [--all] [--changed] [--json] [--markdown] [--out reports/wiki-lint.json]
```

默认无参数：

- 等同于 `--hard`。
- 输出简短 human summary。
- hard error 数量大于 0 时 exit `1`。
- warning 不影响 exit code。

当前边界：

- `--all` 目前等同 hard lint；等 review lint 实现后再扩展为 hard + review。
- `--changed` 目前仍读取全库并运行完整 hard lint；等增量过滤实现后再改为只报告 changed files 相关候选。
- `--review`、`--publish`、`--external`、`--fix`、`--strict` 不是当前 CLI 支持的参数；不要在自动流程中调用。

## Current Flags

| flag | 含义 | 默认 exit code |
| --- | --- | --- |
| `--hard` | frontmatter、identity、wikilink、Markdown relative links、navigation targets | error -> 1 |
| `--all` | 当前等同 `--hard`；预留给后续 hard + review | hard error -> 1 |
| `--changed` | 当前等同 `--hard`；resolver 仍读取全库索引 | hard error -> 1 |
| `--json` | 输出 JSON 到 stdout | follows selected gates |
| `--markdown` | 输出 Markdown report | follows selected gates |
| `--out` | 写报告文件 | follows selected gates |

## Issue schema

每条 issue 使用稳定 schema：

```json
{
  "code": "WIKI_LINK_MISSING",
  "severity": "error",
  "layer": "hard",
  "file": "wiki/example.md",
  "line": 12,
  "column": 5,
  "target": "Missing Page",
  "message": "Wikilink target does not resolve to wiki/ or sources/.",
  "suggestion": "Create target page or update the link.",
  "autofixable": false
}
```

Severity:

- `error`：确定错误，可阻断。
- `warning`：可能影响质量，不阻断。
- `candidate`：需要语义判断。
- `info`：统计或状态。

Layer:

- `hard`
- `review`
- `publish`
- `external`

## Resolver

每次运行先建立全库索引：

- `wiki/**/*.md`
- `sources/**/*.md`
- basename
- vault-relative path without `.md`
- frontmatter `title`
- frontmatter `aliases`
- headings
- optional block ids

即使用 `--changed`，也要读取全库索引，因为短 wikilink 解析依赖全库 identity。

## Exit code

| 场景 | exit code |
| --- | ---: |
| hard error > 0 | 1 |
| parser internal error / invalid root | 2 |
| unsupported flag | 2 |
| warnings only | 0 |

后续实现 review / external CLI 时，默认仍应 report-only；不要让 review/external 默认非零，否则会把维护者推向忽略工具。

## CI / Hook 分层

Local / agent post-edit:

```powershell
node <llm-wiki-skill-root>/scripts/lint-wiki.mjs --hard
```

Pre-commit:

```powershell
node <llm-wiki-skill-root>/scripts/lint-wiki.mjs --hard --changed
```

Nightly / scheduled:

```powershell
node <llm-wiki-skill-root>/scripts/lint-wiki.mjs --hard --json --out reports/wiki-lint.json
```

Review lint 与 external link health 在 CLI 实现前按 `references/lint-review.md` 和 `references/lint-external-links.md` 做专项人工/后续工具检查。

Release / publish:

发布 lint 的 CLI 尚未实现；准备发布时先按 `references/lint-publish.md` 做专项检查。

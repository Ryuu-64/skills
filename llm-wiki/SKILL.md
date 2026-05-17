---
name: llm-wiki
description: "Use when maintaining the llm-wiki knowledge base: answering from the wiki, ingesting sources, updating pages, linting navigation, sanitizing private context, or syncing git changes. This is the single installable skill for llm-wiki; use its references instead of separate curate/fact-check/sync skills."
compatibility: "Requires access to the llm-wiki repository, including AGENTS.md, index.md, log.md, wiki/, sources/, and skills/."
metadata:
  owner: "llm-wiki"
  version: "2.0.0"
---

# LLM Wiki

维护 llm-wiki 知识库的唯一入口。它负责路由任务、保护仓库边界、指定按需加载的规则文件。

只安装 `skills/llm-wiki/` 整个目录；不要拆成 fact-check、curate、sync、sanitize、diagram 等多个 Agent skill。

## Core Protocol

1. 先按 `references/repository-discovery.md` 读取并校验 `LLM_WIKI_ROOT`；未确认前不写入、不 git。
2. 读用户任务，匹配下方路由；只打开命中的 reference。
3. 回答优先读 `index.md` 和 `wiki/`；证据不足才读 `sources/`。
4. 写入时保持 `wiki/` 为结论层、`sources/` 为证据层、`index.md` 可导航、`log.md` 有记录。
5. 写入前按任务类型做脱敏、质量或 fact-check 检查。
6. 完成 llm-wiki 写入后按 Git 规则提交推送；只 stage 本次任务文件。

## Routing

不要预加载 `references/`。一个任务命中多个场景时，按“定位 → fact-check → 写入/脱敏 → 质量检查 → git”顺序加载。

| 场景 | 必做动作 | 按需读取 |
| --- | --- | --- |
| 查询已有知识 | `index.md` → 相关 `wiki/` → 必要时 `sources/` | 发现结构问题才读 `references/lint-checklist.md` |
| 接入资料/URL/笔记 | 建证据层或结论页，更新导航与日志 | `references/curation-write-checklist.md`, `references/redaction-checklist.md`; 需要外部事实再读 fact-check references |
| 修改/重构 wiki | 读页面、反链、导航，做最小编辑 | `references/quality-bar.md`, `references/lint-checklist.md`; 必要时 `references/directory-layout.md` |
| 外部事实核验 | 判断是否联网/交叉验证，标注可信度和边界 | `references/fact-check-when-to-search.md`, `references/fact-check-source-evaluation.md`; 需要格式时 `references/fact-check-output-contract.md` |
| 脱敏 | 写入前去除可识别业务、人、组织、系统、URL、数字 | `references/redaction-checklist.md`, `references/allowed-content.md` |
| 图表 | 只在提升理解时加 Mermaid | `references/diagram-types.md`, `references/diagram-style.md` |
| 安装/迁移 skill | 同步整个 `skills/llm-wiki/` | `references/installation.md` |
| git/冲突恢复 | 固定顺序提交推送，只 stage 本次范围 | `references/commit-types.md`; 失败或冲突时 `references/conflict-recovery.md` |

## Git 规则

```text
workdir = LLM_WIKI_ROOT
git pull --rebase
... 写入 LLM_WIKI_ROOT 下的文件 ...
git add <本次任务相关文件>
git commit -m "<type>: <description>"
git push origin main
git push github main
```

工作区有无关 dirty 文件时，只提交本次文件；无法隔离则停止提交并报告。workspace 父仓库需要用户明确授权。

## Reference Inventory - do not preload

- `references/repository-discovery.md`
- `references/installation.md`
- `references/workflow.md`
- `references/workflow-principles.md`
- `references/directory-layout.md`
- `references/curation-write-checklist.md`
- `references/quality-bar.md`
- `references/lint-checklist.md`
- `references/fact-check-when-to-search.md`
- `references/fact-check-source-evaluation.md`
- `references/fact-check-output-contract.md`
- `references/redaction-checklist.md`
- `references/allowed-content.md`
- `references/diagram-types.md`
- `references/diagram-style.md`
- `references/commit-types.md`
- `references/conflict-recovery.md`

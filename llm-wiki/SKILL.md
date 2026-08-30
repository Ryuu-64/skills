---
name: llm-wiki
description: "Use when the user explicitly asks to initialize, query, write, maintain, or edit llm-wiki; when research concerns reusable cross-project knowledge and should check existing llm-wiki material; or when the task is inside a confirmed llm-wiki root. Owns initialization, repository discovery, knowledge-layer placement, curation, lint, and maintenance; use the separate research skill for external research or fact-checking. Project-owned configuration, code, documentation, and runtime state stay with that project and do not trigger llm-wiki lookup."
metadata:
  owner: "llm-wiki"
  version: "3.2.0"
  source: "Original"
---

# LLM Wiki

维护 llm-wiki 知识仓库。Skill 包独立于它所操作的知识仓库安装和维护。

本 skill 沿用 OKF v0.2 术语：`bundle` 指 `LLM_WIKI_ROOT` 下的整个知识库，`concept`
指其中一份非保留 Markdown 知识文档。具体规则以 llm-wiki 本地契约为准。

## Startup gate

使用 llm-wiki 前，从 `~/.agents/AGENTS.md` 读取 `LLM_WIKI_ROOT`，并确认：

1. 路径是绝对路径。
2. 目录同时包含 `AGENTS.md`、`logs/`、`wiki/` 和 `sources/`。
3. 后续读取、写入、lint 和 Git 命令都显式以该目录为 workdir。

遇到以下任一情况时，停止操作：

- `~/.agents/AGENTS.md` 中没有 `LLM_WIKI_ROOT`；
- `LLM_WIKI_ROOT` 指向的目录中没有 `AGENTS.md`、`logs/`、`wiki/` 或 `sources/`。

请用户初始化 llm-wiki 或修正 `~/.agents/AGENTS.md`。

## Task mode

按主导意图选择一种模式：

| Mode | Use when | Completion boundary |
| --- | --- | --- |
| Initialize | 明确要求初始化 llm-wiki | 确认知识库根目录，并完成 [Initialization](references/initialization.md) 中的全局配置 |
| Query | 只查询已有知识，或明确只回答、不写库 | 用文件名、路径和全文检索定位 `wiki/`，必要时追溯 `sources/`；不写文件、日志或 Git |
| Distill | 明确要求研究、核验、捕获、沉淀或写回 llm-wiki | 默认写 `sources/`；未结构化或待脱敏时写 `inbox/`；满足晋升门禁后才写 `wiki/` |
| Maintain | lint、整理、移动、重命名、导航、来源治理或知识仓库 Git | 做最小范围维护并验证命中的规则 |

研究或核验与写回同时出现时选择 Distill。研究是否充分只决定能否停止研究和材料能进入哪一
层，不覆盖用户的写回意图。

## Conditional references

只加载当前任务命中的文件：

| When | Read or activate |
| --- | --- |
| 初始化 llm-wiki | MUST read [Initialization](references/initialization.md) |
| 捕获、接入或实质修改知识 | MUST read [Write](references/write.md) |
| 新建或实质修改非保留 Markdown | MUST read [Metadata contract](references/metadata-contract.md) |
| 新建、大幅重构 wiki 页面或添加图表 | additionally read [Wiki style](references/wiki-style.md) |
| 检查或补充外部事实、研究生态、核验主张或判断证据充分性 | MUST activate the separate `research` skill; llm-wiki 只负责知识层落点和写回门禁 |
| 写入知识、导航或日志，或运行日常 hard lint | MUST read [Lint](references/lint.md) |
| 审查知识质量、来源覆盖、落点或导航 | additionally read [Knowledge review](references/knowledge-review.md) |
| 在知识仓库执行 Git | MUST read [Git](references/git.md) |

## Execution order

按“定位 → 必要的 research → 写入与脱敏 → lint → Git”执行。

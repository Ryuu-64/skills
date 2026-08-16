---
name: llm-wiki
description: "Use when the user explicitly asks to initialize, query, write, maintain, or edit llm-wiki, or when the task is inside a confirmed llm-wiki root. Owns initialization, repository discovery, knowledge-layer placement, curation, lint, and maintenance; use the separate research skill alongside it for external research or fact-checking. Do not use for ordinary research or writing without llm-wiki intent."
metadata:
  owner: "llm-wiki"
  version: "3.1.0"
  source: "Original"
---

# LLM Wiki

维护 llm-wiki 知识仓库。Skill 包独立于它所操作的知识仓库安装和维护。

## Startup gate

Initialize 模式先建立全局入口，不受本门禁约束。其他模式访问 llm-wiki 知识仓库前，从全局
Agent 指令读取 `LLM_WIKI_ROOT`，并确认：

1. 路径是绝对路径。
2. 目录同时包含 `AGENTS.md`、`index.md`、`logs/`、`wiki/` 和 `sources/`。
3. 后续读取、写入、lint 和 Git 命令都显式以该目录为 workdir。

声明缺失或标记不完整时停止，要求用户初始化 llm-wiki 或修正全局 Agent 指令。确认前不得
读取业务页面、写入知识仓库或在其中运行 Git。

写入或提交前检查 `git status --short`，只处理本次任务文件。

## Task mode

按主导意图选择一种模式：

| Mode | Use when | Completion boundary |
| --- | --- | --- |
| Initialize | 明确要求初始化 llm-wiki | 确认知识库根目录，安装全局入口和 research capture 披露 |
| Query | 只查询已有知识，或明确只回答、不写库 | 从 `index.md` 定位 `wiki/`，必要时追溯 `sources/`；不写文件、日志或 Git |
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
| 新建、大幅重构 wiki 页面或添加图表 | additionally read [Wiki style](references/wiki-style.md) |
| 检查或补充外部事实、研究生态、核验主张或判断证据充分性 | MUST activate the separate `research` skill; llm-wiki 只负责知识层落点和写回门禁 |
| 写入知识、导航或日志，或运行日常 hard lint | MUST read [Lint](references/lint.md) |
| 审查知识质量、来源覆盖、落点或导航 | additionally read [Knowledge review](references/knowledge-review.md) |
| 在知识仓库执行 Git | MUST read [Git](references/git.md) |

## Execution order

按“定位 → 必要的 research → 写入与脱敏 → lint → Git”执行。

- Query 不产生捕获、日志或 Git 副作用。
- Distill 写 `wiki/` 必须获得明确授权，并通过 [Write](references/write.md) 的来源、claim、
  去重、综合与质量门禁。
- 写入知识、导航或日志后运行 hard lint。
- 只有用户明确授权时才提交、推送、同步或发布。
- 报告实际写入层级、验证结果和缺口；不得声称未执行的步骤已经完成。

## Protocol ownership

本 Skill 只拥有 llm-wiki 的仓库访问、知识分层、写回、lint 和维护协议。外部研究方法由
`research` skill 拥有。知识仓库的 `AGENTS.md` 只保留入口；`wiki/` 不保存本 Skill 的操作
手册。历史背景、事故和评测记录留在 `sources/`、eval baseline 或 Git 历史中。

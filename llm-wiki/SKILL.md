---
name: llm-wiki
description: "Use when the user explicitly asks to query, research into, write, maintain, or edit llm-wiki, or when the task is inside a confirmed llm-wiki root. Confirms the root when repository access is required, then routes Query, Distill, and Maintain work through conditional references. Do not use for ordinary research, fact-checking, or writing without llm-wiki intent."
metadata:
  owner: "llm-wiki"
  version: "2.8.0"
  source: "Original"
---

# LLM Wiki

维护 llm-wiki 的唯一 Agent skill。Skill 包独立于它所操作的知识仓库安装和维护。

## Startup Gate

访问 llm-wiki 知识仓库的任务 MUST 先读
[Repository discovery](references/repository-discovery.md)，并确认全局 Agent 指令声明的
`LLM_WIKI_ROOT`。确认前不得读取业务页面、写入知识仓库或在其中运行 Git。随后以该根目录为
workdir；写入或提交前先检查 `git status --short` 并隔离本次任务文件。仅维护或安装 Skill
包本身时不要求存在知识仓库，直接使用承载当前 Skill 源码的 skills 工程。

## Progressive routing

完成当前任务命中的 Startup Gate 后按条件累积加载，不预读未命中的 reference。

| When | Read |
| --- | --- |
| any activated llm-wiki task | MUST read [Task workflow](references/task-workflow.md) |
| accessing an llm-wiki knowledge repository | MUST first read [Repository discovery](references/repository-discovery.md) |
| ingesting, capturing, or materially editing knowledge | additionally read [Write checklist](references/curation-write-checklist.md) and [Redaction checklist](references/redaction-checklist.md); add [Log maintenance](references/log-maintenance.md) when writing or rotating logs, [Conversation capture](references/conversation-capture.md) for conversation capture or wiki promotion, and [Wiki writing style](references/wiki-writing-style.md) for new or restructured wiki content |
| checking or adding external facts | additionally read [When to search](references/fact-check-when-to-search.md) and [Source evaluation](references/fact-check-source-evaluation.md); add [Output contract](references/fact-check-output-contract.md) only when that report shape is needed |
| researching practices, ecosystems, implementations, adoption, experience, or uncertain terminology | additionally read [Coverage planning](references/research-coverage-planning.md) before broad search |
| judging sufficiency, promoting research to wiki, or handling disputed, high-risk, sparse, or homogeneous evidence | additionally read [Quality evaluation](references/research-quality-evaluation.md) |
| reviewing claims one by one | additionally read [Claim review](references/research-claim-review.md), [Source evaluation](references/fact-check-source-evaluation.md), and [Output contract](references/fact-check-output-contract.md) |
| writing knowledge, navigation, or logs; or running routine hard lint | additionally read [Lint checklist](references/lint-checklist.md), [Hard lint](references/lint-hard.md), and [Lint tooling](references/lint-tooling.md) |
| auditing knowledge quality, provenance, placement, or navigation | additionally read [Lint checklist](references/lint-checklist.md) and [Review lint](references/lint-review.md) |
| checking external link health | additionally read [Lint checklist](references/lint-checklist.md) and [External links](references/lint-external-links.md) |
| preparing a published or exported view | additionally read [Lint checklist](references/lint-checklist.md) and [Publish lint](references/lint-publish.md) |
| adding a diagram that materially improves understanding | additionally read [Diagram types](references/diagram-types.md) and [Diagram style](references/diagram-style.md) |
| modifying or installing this skill | additionally read [Installation](references/installation.md) and [Git operations](references/git-operations.md) |
| performing Git operations | additionally read [Git operations](references/git-operations.md); add [Conflict recovery](references/conflict-recovery.md) only after a failure or conflict |

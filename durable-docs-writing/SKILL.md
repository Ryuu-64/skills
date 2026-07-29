---
name: durable-docs-writing
description: "Use only when the target internal document is already known and stable conclusions need to be written, revised, or blocked because source facts are missing or unstable. Document shape alone does not make a target known. Supports repository docs and Codex memories. Prefer durable-context-sync when target, owner, or required context is unresolved; grill when a plan still needs challenge; article-writing for public long-form content; handoff for session-transfer artifacts; and llm-wiki for llm-wiki-owned knowledge."
compatibility: "Requires access to the target-document context. Filesystem updates require permission to update the selected target."
metadata:
  version: "2.1.0"
  author: "Ryuu"
  source: "Original by Ryuu"
  tags: "documentation, writing, durable-context, memory"
---

# Durable Docs Writing

把稳定结论写进已知目标，形成清楚、可维护、能长期复用的内部文档。它不负责寻找上下文或决定落点。

## 核心原则

- 先写稳定事实，不写聊天过程。
- 使用目标文档和事实源已有术语；术语不稳时先澄清。
- 写清对象、边界、流程、限制，不堆泛泛背景。
- 文档要能独立被后来者复用，而不是依赖当前对话上下文。
- 维护单一事实源；memory 引用 repo 事实时，优先写索引和链接，不复制正文。
- 按稳定语义同步文档：代码 diff 只有改变 durable contract、accepted behavior、operations、ownership 或其他长期事实时才触发正文更新；无语义变化的内部重构和临时任务状态不机械改 docs。
- 写入已知目标前仍要检查文档形态：目标必须服务当前读者任务，不能因为目标已知就把 ADR、design doc、runbook、reference、glossary 或 feature facts 混在同一页里。
- 文档形态决定内容结构，不决定物理位置。已有 owner、canonical source 和平台固定位置优先；这些条件不明确时交给 `durable-context-sync`，本 skill 不发明目录。

## 何时使用

- repo docs 或 Codex memory 的目标文件已经明确
- 稳定结论需要写入、改写或整理成长期可复用的内部文档
- 目标文件已明确，但请求要求编造、猜测或写入尚未稳定的事实，需要阻断正文写入
- 目标内容需要收紧结构、统一术语、补清边界或流程
- 当前问题是“这一页怎么写清楚”，不是“应该写到哪里”

## 最小流程

1. 确认已知目标、目标读者、写入授权，以及目标已经是 owner 认可的 canonical source 或明确的派生 view；任一 placement/owner/source 关系未决时停止，明确交给 `durable-context-sync`，且不推荐惯例目录或 fallback path。
2. 读取目标文档及理解其术语、结构和直接入口所需的最小上下文。
3. 按 `references/SEMANTIC-SYNC-AND-LIFECYCLE.md` 判断稳定语义是否改变。若现有长期事实仍准确，不为满足“代码变了就改 docs”制造措辞 churn；说明无需 durable docs 更新并保持目标不变。
4. 提炼已改变的稳定事实、边界、流程、限制和结论，移除聊天痕迹、临时 task state 与平台 metadata 副本。
5. 按目标文档的既有结构写入；当内容可能改变页面结构、拆分粒度、导航，或目标属于 ADR、design/architecture doc、runbook/how-to、reference、glossary/terminology、feature doc 时，按 `references/ENGINEERING-DOC-SHAPES.md` 判断读者任务、文档形态和拆分信号；目标是术语或领域建模文档时，按 `references/DDD-MODELING.md` 统一术语和边界；复杂关系确实更易用图理解时，按 `references/MERMAID.md` 补图。
6. 移动、拆分或替换 durable docs 时，按 `references/SEMANTIC-SYNC-AND-LIFECYCLE.md` 同步入口、导航和已知反链，并让旧正文明确跳转、superseded、archived 或按既有政策删除；不能留下两个 current canonical bodies 或死入口。
7. 回读正文并检查直接入口、旧路径/标题引用与 source/view 边界，确认后来者不看当前对话也能找到并复用唯一权威内容。

## 边界

- 目标、信息 owner 或所需上下文尚不明确时，先用 `durable-context-sync`。
- 目标形态已知但物理位置、canonical authoring source 或 source/view 关系不明确时，也先用 `durable-context-sync`；明确报告这项 handoff，不要从 “这是 runbook/ADR/reference” 推导或推荐惯例目录。
- `AGENTS.md`、README、community files、schema 等平台或机器识别文件若已是批准目标，就在其固定位置维护；不把它们搬进普通 `docs/` 充当第二权威源。
- 公开文章使用 `article-writing`；session 续接材料使用 `handoff`。
- llm-wiki 仓库内容使用 `llm-wiki`，保留其证据、脱敏、lint 和 git 协议。
- 用户明确要先审清方案再沉淀项目文档时，先用 `grill` 收敛决策；只有目标文档和稳定事实都明确后，才用本 skill 写入。

## Related

- `references/DDD-MODELING.md`
- `references/ENGINEERING-DOC-SHAPES.md`
- `references/MERMAID.md`
- `references/SEMANTIC-SYNC-AND-LIFECYCLE.md`

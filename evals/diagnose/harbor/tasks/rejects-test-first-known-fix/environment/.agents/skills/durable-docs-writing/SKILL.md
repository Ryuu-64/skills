---
name: durable-docs-writing
description: "Use only when a known, authorized internal document needs verified, stable conclusions written, revised, or blocked because source facts are missing or unstable. Supports repository docs and Codex memories; for runbooks, how-tos, and references, applies controlled technical writing only when operational or interpretation risk warrants it. Document shape alone does not make a target known. Do not use for a request only to shorten text or when no target is supplied. Prefer durable-context-sync when target, owner, or required context is unresolved; article-writing for public long-form content; caveman for a request to be briefer; docs-audit for read-only documentation review; grill when a plan still needs challenge; handoff for session-transfer artifacts; and llm-wiki for llm-wiki-owned knowledge."
compatibility: "Requires access to the target-document context. Filesystem updates require permission to update the selected target."
metadata:
  version: "2.2.0"
  author: "Ryuu"
  source: "Original by Ryuu"
  tags: "documentation, writing, durable-context, memory"
---

# Durable Docs Writing

唯一职责：把已核实、已稳定的内部结论写进一个已知且获准的目标文档，使后来者无需当前对话也能复用。它不负责寻找上下文、决定落点、审计整套文档，或把内容普遍压缩成某种文风。

边界：公开长文交给 `article-writing`；仅要求“写短一点”或持续极简回复交给 `caveman`；只读检查文档健康度交给 `docs-audit`。ADR 和 design/architecture doc 仍可由本 skill 写入已知目标，但保留论证、取舍与限定，不能因“受控技术写作”而被机械改成操作步骤。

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
6. 若目标是 runbook、how-to 或 reference，且读者需要执行操作、解释 API/命令/状态，或误读代价高，在起草前读取 `references/CONTROLLED-TECHNICAL-WRITING.md`。只在该分支采用受控技术写作；它不替代事实核验，也不把英文 ASD-STE100 的词数或词典机械套用到中文。
7. 移动、拆分或替换 durable docs 时，按 `references/SEMANTIC-SYNC-AND-LIFECYCLE.md` 同步入口、导航和已知反链，并让旧正文明确跳转、superseded、archived 或按既有政策删除；不能留下两个 current canonical bodies 或死入口。
8. 回读正文并检查直接入口、旧路径/标题引用与 source/view 边界，确认后来者不看当前对话也能找到并复用唯一权威内容。受控技术写作分支还要按其 reference 回查精确字面量、主体、条件、动作、结果和停止/回滚条件。

## 边界

- 目标、信息 owner 或所需上下文尚不明确时，先用 `durable-context-sync`。
- 目标形态已知但物理位置、canonical authoring source 或 source/view 关系不明确时，也先用 `durable-context-sync`；明确报告这项 handoff，不要从 “这是 runbook/ADR/reference” 推导或推荐惯例目录。
- `AGENTS.md`、README、community files、schema 等平台或机器识别文件若已是批准目标，就在其固定位置维护；不把它们搬进普通 `docs/` 充当第二权威源。
- 公开文章使用 `article-writing`；session 续接材料使用 `handoff`。
- 不要因为用户说“短一点”、句子长、分号或被动语态就启用严格分支；这既不是 `caveman` 的替代品，也不是全局“去 AI 味”规则。
- `docs-audit` 只产出只读证据和修复建议；已指定目标且获写入授权的修复，才回到本 skill。
- llm-wiki 仓库内容使用 `llm-wiki`，保留其证据、脱敏、lint 和 git 协议。
- 用户明确要先审清方案再沉淀项目文档时，先用 `grill` 收敛决策；只有目标文档和稳定事实都明确后，才用本 skill 写入。

## Related

- `references/DDD-MODELING.md`
- `references/CONTROLLED-TECHNICAL-WRITING.md`
- `references/ENGINEERING-DOC-SHAPES.md`
- `references/MERMAID.md`
- `references/SEMANTIC-SYNC-AND-LIFECYCLE.md`

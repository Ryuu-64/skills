---
name: durable-context-sync
description: "Use when a task depends on durable local context, or when stable conclusions need an authoritative home and the relevant source or destination is unclear. Routes between repository docs and Codex memories. Prefer durable-docs-writing when the target document is already known, and llm-wiki when that repository owns the knowledge."
compatibility: "Requires filesystem access. Writing requires permission to update the selected repository docs or Codex memories."
metadata:
  version: "2.0.0"
  author: "Ryuu"
  source: "Original by Ryuu"
  tags: "documentation, durable-context, memory, routing"
---

# Durable Context Sync

编排持久上下文的读取和写回：加载任务所需的最小上下文，按信息 owner 选择事实源和落点，再把正文写入交给 `durable-docs-writing`。本 skill 不起草或直接编辑正文。

## 核心协议

- 先识别信息 owner，再选择读取来源和写入目标。
- 单仓事实以 owner 仓库文档为事实源；memories 只保留跨仓索引或必要的本地上下文。
- 只加载当前任务必需的文档，不全量读取目录。
- 写回跟随当前任务授权；只读任务只补上下文或建议落点。
- 所有正文创建和更新都由 `durable-docs-writing` 执行。
- `durable-context-sync` 运行期间不得直接编辑 repo docs 或 memory 正文；即使已授权、owner 已明确或用户催促，也先交给 `durable-docs-writing`。
- 无法实际交给 `durable-docs-writing` 执行时，只报告目标和 handoff，不直接写正文。

## 何时使用

- 任务依赖 repo docs 或 Codex memories 中的持久上下文
- 已形成稳定结论，但 owner、事实源或目标文件尚不明确
- 需要判断内容应进入 repo docs、memories，还是交给专用知识 owner
- 其他 skill 已产出稳定结论，需要在授权范围内完成持久化编排

## 最小流程

1. 从用户请求判断当前模式：只读上下文，或已授权写回。
2. 定位可能的 owner 和入口；按 `references/OWNERSHIP-AND-PLACEMENT.md` 选择 repo docs、memories 或专用 skill。
3. 只读取完成当前任务必需的上下文。
4. 为稳定结论确定事实源、目标文件和目标读者。
5. 已授权写回时，把事实源、目标文件和目标读者交给 `durable-docs-writing` 创建或更新正文；未授权时只报告建议落点。
   当前运行无法实际调用或切换到 `durable-docs-writing` 时，停止在 handoff，不自行编辑正文。
   在 `durable-context-sync` 仍是当前执行 skill 时，不调用文件写入工具修改目标正文。
6. 最终汇报读取了哪些事实源、选择了什么目标、实际写了什么，以及未写内容和原因。

## 边界

- 目标文档已明确，只需要写好正文时，直接用 `durable-docs-writing`。
- 用户明确要求维护 llm-wiki 时，由 `llm-wiki` 拥有完整流程。
- 公开文章由 `article-writing` 负责；session 续接材料由 `handoff` 负责。
- 用户明确要先审清方案再沉淀项目文档时，用 `grill-then-docs` 作为组合入口。

## Related

- `references/OWNERSHIP-AND-PLACEMENT.md`
- `../durable-docs-writing/SKILL.md`

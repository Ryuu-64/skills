---
name: durable-context-sync
description: "Use when required durable local context has no clear authoritative source, or when stable conclusions need an owner or durable destination selected. Chooses minimal sources and placement across repository docs and Codex memories. Prefer grill when the request still needs plan or design decisions resolved, and durable-docs-writing when the target and source facts are already known."
compatibility: "Requires filesystem access. Writing requires permission to update the selected repository docs or Codex memories."
metadata:
  version: "2.1.0"
  author: "Ryuu"
  source: "Original by Ryuu"
  tags: "documentation, durable-context, memory, routing"
---

# Durable Context Sync

在持久信息的权威来源、owner 或落点不明确时，加载作出判断所需的最小上下文并完成分流；目标和事实明确后，由 `durable-docs-writing` 接管正文写入。

## 核心协议

- 先从用户请求提出信息 owner 候选；再选择确认 owner 所需的最小上下文，确认后才确定权威事实源和写入目标。
- 单仓事实以 owner 仓库文档为事实源；memories 只保留跨仓索引或必要的本地上下文。
- 只加载当前任务必需的文档，不全量读取目录。
- owner 仓库已有文档结构优先；只有没有合适入口时，才采用 reference 中的默认落点。
- 选定 owner 后再判断文档形态、粒度和导航入口；不要因为已有文件能写入，就把不同读者任务的内容塞进同一页。
- 写回跟随当前任务授权；只读任务只补上下文或建议落点。
- routing 阶段不编辑 repo docs 或 memory 正文。
- 目标、事实源和写入授权明确后，结束 routing 阶段，完整加载 `durable-docs-writing`，并在同一任务内按其协议完成正文创建或更新。
- 无法加载 `durable-docs-writing`、事实仍不稳定或缺少写入授权时，只报告选定目标、缺口和 handoff，不写正文。

## Owner checkpoint

第一次读取 workspace 中的 repo docs 或 memories 正文前，先在 trace / 回复中明确写出：

```text
owner candidate: <当前最可能的 owner>
remaining uncertainty: <需要最小读取确认的事项>
```

完成这两项后再读取上下文。读取本 skill 及其 placement reference 不计入 workspace 正文读取。

## 何时使用

- 完成任务所需的持久上下文存在多个可能来源，权威来源尚不明确
- 已形成稳定结论，但 owner、事实源或目标文件尚不明确
- 需要判断内容应进入 repo docs、memories，还是交给专用知识 owner
- 其他 skill 已产出稳定结论，需要在授权范围内完成持久化编排

## 最小流程

1. 从用户请求判断当前模式：只读上下文，或已授权写回。
2. 定位可能的 owner 和入口；按 `references/OWNERSHIP-AND-PLACEMENT.md` 选择 repo docs、memories 或专用 skill。
3. 在读取 repo docs 或 memories 正文前，先根据请求说明 owner 候选和仍需确认的不确定点。
4. 只读取确认 owner 与落点所必需的上下文，再确定权威事实源、目标文件、目标读者、文档形态、拆分粒度和导航入口。若内容可能是 ADR、design/architecture doc、runbook/how-to、reference、glossary、README 导航或混合多种读者任务，读取 `../durable-docs-writing/references/ENGINEERING-DOC-SHAPES.md`。
5. 已授权写回且事实稳定时，结束本 skill 的 routing 阶段，完整读取 `../durable-docs-writing/SKILL.md`，再按其协议创建或更新正文；否则只报告建议落点和阻断原因。
6. 最终汇报读取了哪些事实源、选择了什么目标、实际写了什么，以及未写内容和原因。只读模式必须明确说明本来会写什么、写到哪里，并写明“因为请求只读，所以没有写入”。

## 边界

- 目标文档和事实源都已明确，只需要写好正文时，直接用 `durable-docs-writing`。
- 公开文章由 `article-writing` 负责；session 续接材料由 `handoff` 负责。
- 用户明确要先审清方案再沉淀项目文档时，先用 `grill` 收敛决策；结论稳定后再回到本 skill 选择 owner 和落点，或在目标已知时直接用 `durable-docs-writing`。

## Related

- `references/OWNERSHIP-AND-PLACEMENT.md`
- `../durable-docs-writing/references/ENGINEERING-DOC-SHAPES.md`：当落点选择依赖文档形态、读者任务、拆分粒度或 README 导航边界时读取。
- `../durable-docs-writing/SKILL.md`

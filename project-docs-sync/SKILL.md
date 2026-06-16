---
name: project-docs-sync
description: "Use when a task depends on project docs context, or when stable conclusions need a docs home. Prefer this over grill-then-docs for docs sync/placement without the combined interrogation flow, and over project-docs-writing when the target document is not yet clear."
compatibility: "Requires codebase access and permission to read and update the target project's docs/"
metadata:
  version: "1.0.0"
  author: "Ryuu"
  source: "Original by Ryuu"
  tags: "documentation, project-docs, context, sync"
---

给当前任务补齐项目文档上下文，并把计划记录或稳定结论同步回项目 `docs/`。它不负责审讯方案，也不负责打磨文档措辞，只负责读取相关文档、决定落点、更新项目事实源。

## 核心原则

- 只读和当前任务相关的文档，不要把整个 docs 目录全量灌进上下文。
- 计划记录或稳定结论形成后，尽快同步回项目文档。
- 先决定该写到哪份文档，再考虑具体写法。

## 何时使用

- 任务明显依赖现有 plan / feature / architecture / review / decision / terminology / conventions 文档
- 其他 skill 已经产出了计划记录或稳定结论，但还没写回项目 docs
- 你反复需要“先去看看项目文档怎么写的”
- 你需要决定一条新结论该写到 `docs/` 的哪个位置

## 最小流程

1. 先定位项目文档入口：`docs/README.md`，以及当前任务相关的 plan / feature / architecture / review / decision / terminology / conventions 文档
2. 只加载当前任务必需的文档，不做无关全量扫描
3. 判定这条计划记录或稳定结论应该写回哪个项目文档
4. 检查写回内容是否和现有项目术语一致
5. 把计划记录或稳定结论写回正确文档；目标文件不存在时，只在有内容可写时创建
6. 最终汇报：
   - 更新了哪些文档
   - 新建了哪些文档
   - 哪些可能要写，但这次没有写，以及原因

## 边界

- 需要先把方案审清楚、逐条拷问设计树，而且用户明确想把这轮结论顺手沉淀进项目文档时，用 `grill-then-docs`
- 需要把现有稳定结论同步进项目 docs、或先补项目文档上下文时，用这个 skill
- 需要把目标文档写得更清楚、更稳、更像正式项目文档时，用 `project-docs-writing`

## Related

- `references/DOCS-FIRST.md`
- `../project-docs-writing/references/DDD-MODELING.md`

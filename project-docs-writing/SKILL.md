---
name: project-docs-writing
description: "Use when project docs already have a clear target location, but the content needs to be written or rewritten into clear, reusable project documentation. Turns stable conclusions into docs with consistent terminology, explicit boundaries, and durable structure. Prefer this over project-docs-sync when the main need is improving the document itself rather than choosing placement or syncing context."
compatibility: "Requires codebase access and permission to read and update the target project's docs/"
metadata:
  version: "1.0.0"
  author: "Ryuu"
  source: "Original by Ryuu"
  tags: "documentation, writing, project-docs"
---

把稳定结论写成清楚、可维护、能长期复用的项目文档。它不负责审讯方案，也不负责决定文档落点，只负责把已经确定该写的内容写好。

## 核心原则

- 先写稳定事实，不写聊天过程。
- 用项目已有术语写作；术语不稳时先停下来澄清。
- 写清对象、边界、流程、限制，不堆泛泛背景。
- 文档要能独立被后来者复用，而不是依赖当前对话上下文。

## 何时使用

- 目标文档已经明确，但内容还不像正式项目文档
- 你需要把稳定结论写成 feature / architecture / review / decision 文档
- 文档内容需要收紧结构、统一术语、补清边界或流程
- 你不是缺“写到哪里”，而是缺“这一页怎么写清楚”

## 最小流程

1. 先确认目标文档和读者是谁
2. 提炼稳定事实、边界、流程、限制和结论
3. 用项目现有术语重写内容，去掉聊天痕迹和临时措辞
4. 组织成可快速扫描的文档结构：标题、短段、列表
5. 回读一遍，确认后来者不看聊天也能理解和复用

## 边界

- 需要先决定文档应该落在哪、或先加载项目 docs 上下文时，用 `project-docs-sync`
- 需要先把方案审清楚、逐条拷问设计树时，用 `grill-with-docs`

## Related

- `references/DDD-MODELING.md`

---
name: maintain-wiki
description: "Use when maintaining the llm-wiki repository family: adding or revising pages, preserving directory conventions, updating indexes, and enforcing redaction rules."
compatibility: "Repository-specific skill for llm-wiki workflows. Requires access to the target llm-wiki repository and its existing wiki structure."
metadata:
  version: "0.1.0"
  author: "Ryuu"
  source: "Original by Ryuu"
  scope: "llm-wiki"
  status: "migrated-back placeholder"
---

这个 skill 绑定 `llm-wiki` 仓库，不适用于通用 wiki 维护。

目标：

- 在既有 wiki 目录结构内新增、更新、整理页面
- 保持索引、来源和日志的一致性
- 执行该仓库既有的脱敏与发布约束

工作方式：

1. 先读取目标仓库中现有的 wiki 结构、索引页和相关约束文档。
2. 只在现有约定内扩展；如果发现结构冲突，先总结现状再决定是否调整。
3. 修改页面时同时检查是否需要更新索引、交叉链接、来源记录或变更日志。
4. 在输出前复查脱敏规则，确认没有把不应公开的内容写入 wiki。

如果仓库里已经存在更具体的维护说明、模板或脚本，优先遵循那些仓库内规则。

最终汇报：

- 更新了哪些页面。
- 同步了哪些索引、交叉链接、来源记录或变更日志。
- 做了哪些脱敏/发布约束检查。

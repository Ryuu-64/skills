---
name: write-a-skill
description: "Use when the user wants to create, write, or build a new agent skill. Create new agent skills with proper structure, progressive disclosure, and bundled resources."
compatibility: "Requires filesystem access to write skill files"
metadata:
  version: "1.0.0"
  source: "Adapted from mattpocock/skills (MIT)"
  tags: [skill, authoring, meta, writing]
---

# Write a Skill

## 流程

1. **收集需求** — 问用户：
   - 这个 skill 覆盖什么任务/领域？
   - 应该处理哪些具体用例？
   - 需要可执行脚本还是只需要指令？
   - 有没有参考资料要包含？

2. **起草 skill** — 创建：
   - `SKILL.md`（简洁指令）
   - 内容超过 100 行时，拆分到引用文件
   - 需要确定性操作时，添加工具脚本

3. **与用户审查** — 展示草稿，问：
   - 覆盖你的用例了吗？
   - 有缺失或不清楚的地方吗？
   - 哪个部分需要更多/更少细节？

## Skill 结构

```
skill-name/
├── SKILL.md           # 主指令（必需）
├── references/        # 详细文档（按需）
├── scripts/           # 工具脚本（按需）
└── assets/            # 模板、资源（按需）
```

## SKILL.md 模板

```md
---
name: skill-name
description: "Use when [specific triggers]. [What it does]."
---

# Skill Name

## Quick start

[最小可工作示例]

## 工作流

[带检查清单的分步流程，用于复杂任务]

## 高级功能

[链接到单独文件：见 REFERENCE.md]
```

## Description 要求

Description 是 Agent 决定加载哪个 skill 时**唯一看到的东西**。它出现在系统提示中，与所有已安装的 skill 并列。

**目标：** 给 Agent 刚好够的信息来判断：
1. 这个 skill 提供什么能力
2. 什么时候/为什么触发（具体关键词、上下文、文件类型）

**格式：**
- 最多 1024 字符
- 用第三人称
- 第一句：做什么
- 第二句："Use when [具体触发条件]"

**好例子：**
> Extract text and tables from PDF files, fill forms, merge documents. Use when working with PDF files or when user mentions PDFs, forms, or document extraction.

**坏例子：**
> Helps with documents.

坏例子让 Agent 无法区分这个 skill 和其他文档 skill。

## 何时添加脚本

添加工具脚本的情况：
- 操作是确定性的（验证、格式化）
- 同样的代码会被反复生成
- 错误需要显式处理

脚本节省 token，比生成代码更可靠。

## 何时拆分文件

拆分到单独文件的情况：
- `SKILL.md` 超过 100 行
- 内容有独立的领域（如 finance vs sales schema）
- 高级功能很少需要

## 审查检查清单

起草后验证：
- ✅ Description 包含触发条件（"Use when..."）
- ✅ `SKILL.md` 在 100 行以内
- ✅ 无时间敏感信息
- ✅ 术语一致
- ✅ 包含具体示例
- ✅ 引用保持一层深度

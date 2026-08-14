---
name: skill-writing
description: "Use only when the requested outcome is a design or validation judgment about whether a proposed rule or artifact policy belongs in a reusable skill, or about a skill's responsibility, routing, instruction protocol, instruction-language choices, eval evidence, or canonical baseline contract. Produces a bounded, testable protocol and blocks unsupported claims. Implementing an already-approved specification and ordinary meaning-preserving copy edits are outside this responsibility."
compatibility: "All bundled validation and evaluation scripts require exactly Python 3.14.6 with PyYAML; behavioral validation also requires an eval runner, CI adapter, or non-interactive isolated Agent run"
metadata:
  version: "6.8.0"
  author: "Ryuu"
  source: "Original by Ryuu; informed by mattpocock/skills and obra/superpowers"
  tags: "skill, authoring, meta, validation"
---

# Skill Writing

设计或审查 reusable skill 时，只按当前任务累积读取下表中直接对应的 reference。不预读无关 reference；同时命中多个条件时，必须全部读取。

| 当前任务 | 必须完整读取 |
|---|---|
| 新 instruction / artifact policy 的归属 | [Placement](references/placement.md) |
| 职责、相邻边界、description 或 routing cases | [Routing](references/routing.md) |
| 主文件变厚、资源拆分或渐进式披露 | [Structure](references/structure.md) |
| 约束、meta、安全或反模式密集 | [Anchoring](references/anchoring.md) |
| 脚本、系统命令、文件系统操作或跨平台声明 | [Portability](references/portability.md) |
| frontmatter 字段或官方规范 | [Frontmatter](references/frontmatter.md) |
| `name`、`description`、正文或输出语言 | [Language](references/language.md) |
| eval、assertion、grader、验证范围或完成状态 | [Validation](references/validation.md) |
| baseline schema、acceptance、current / attempt / legacy | [Validation](references/validation.md) 和 [Baselines](references/baselines.md) |

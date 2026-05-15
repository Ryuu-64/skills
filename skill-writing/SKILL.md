---
name: skill-writing
description: "Use when creating a new skill or substantially restructuring an existing skill. Defines how to narrow a skill to one responsibility, write a precise description, keep the main SKILL.md executable, and move detail into references."
compatibility: "Requires no specific tools — writing and review guidance only"
metadata:
  version: "5.0.0"
  author: "Ryuu"
  source: "Original by Ryuu; informed by mattpocock/skills and obra/superpowers"
  tags: "skill, authoring, meta, writing"
---

# Skill Writing

这是写 skill 的入口指导：先收窄职责，再写准 `description`，再把主 `SKILL.md` 控制成可执行入口。

## 核心原则

- **只写 Agent 不知道的 delta**：写判断、约束、边界，不写 Agent 本来就会的工具操作。
- **一 skill 一职责**：入口 skill 负责编排，执行 skill 负责单一协议，不靠默契分工。
- **主文件可执行**：读完主 `SKILL.md` 就知道下一步做什么。
- **渐进式披露**：主文件只放触发条件、核心协议、最小流程；细节放 `references/`。
- **正向锚定**：优先写“遇到 X，执行 Y”，少写“不要做 Z”。

## 写作顺序

1. 先定义唯一职责。答不上“这个 skill 只负责什么”，就不要开始写。
2. 再写 `description`。至少补全 trigger、action、boundary。
3. 再写主 `SKILL.md`。只保留触发条件、核心协议、最小工作流。
4. 内容变厚就立刻下沉到 `references/`。
5. 最后做压力检验：看没有这个 skill 时，Agent 默认会怎么错。
6. 再用相关 `references/` 检查边界、渐进式披露、Context Anchoring 和单一真相来源。

## description 公式

```yaml
description: "Use when <trigger>. <what it does>. Prefer this over <adjacent skill> when <boundary>."
```

## 结构约定

```text
skill-name/
├── SKILL.md
├── references/
├── scripts/
└── assets/
```

## Related

- `references/routing.md`
- `references/structure.md`
- `references/anchoring.md`
- `references/frontmatter.md`

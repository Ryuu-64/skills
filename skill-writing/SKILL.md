---
name: skill-writing
description: "Use when creating a new skill or substantially restructuring an existing skill. Defines how to narrow a skill to one responsibility, write a precise description, keep the main SKILL.md executable, and move detail into references."
compatibility: "Requires no specific tools — writing and review guidance only"
metadata:
  version: "5.0.0"
  tags: "skill, authoring, meta, writing"
---

# Skill Writing

这是写 skill 的入口指导。它负责回答四件事：

1. 这个 skill 的唯一职责是什么
2. `description` 应该怎样写才不宽泛
3. 主 `SKILL.md` 里该留什么
4. 什么内容应该下沉到 `references/`

## 核心原则

- **只写 Agent 不知道的 delta**：写判断、约束、边界，不写 Agent 本来就会的工具操作。
- **一 skill 一职责**：入口 skill 负责编排，执行 skill 负责单一协议，不靠默契分工。
- **主文件可执行**：读完主 `SKILL.md` 就知道下一步做什么。
- **渐进式披露**：主文件只放触发条件、核心协议、最小流程；细节放 `references/`。
- **正向锚定**：优先写“遇到 X，执行 Y”，少写“不要做 Z”。

## 写作顺序

1. 先定义唯一职责。答不上“这个 skill 只负责什么”，就不要开始写。
2. 再写 `description`。至少写清：
   - 什么时候用
   - 做什么
   - 和相邻 skill 的边界在哪
3. 再写主 `SKILL.md`。只保留触发条件、核心协议、最小工作流。
4. 内容变厚就立刻下沉到 `references/`。
5. 最后做压力检验：看没有这个 skill 时，Agent 默认会怎么错。

## description 公式

```yaml
description: "Use when <trigger>. <what it does>. Prefer this over <adjacent skill> when <boundary>."
```

不一定每次都把第三句写满，但写 skill 时必须先把这句在脑子里补全。

## 结构约定

```text
skill-name/
├── SKILL.md
├── references/
├── scripts/
└── assets/
```

- `SKILL.md`：入口、协议、最小流程
- `references/`：框架、清单、表格、例子、反例
- `scripts/`：确定性操作
- `assets/`：模板和静态资源

## Related

- `references/description.md`
- `references/boundaries.md`
- `references/progressive-disclosure.md`
- `references/tdd-for-skills.md`
- `references/frontmatter.md`
- `references/pitfalls.md`

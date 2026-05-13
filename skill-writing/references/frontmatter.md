# Frontmatter

遵循 [Agent Skills 规范](https://agentskills.io/specification)。

## 最小示例

```yaml
---
name: skill-name
description: "Use when <trigger conditions only, no workflow summary>."
---
```

## 完整示例

```yaml
---
name: skill-name
description: "Use when the user asks to <action> or mentions <keywords>."
compatibility: "Requires <environment>"
metadata:
  version: "1.0.0"
  tags: "tag1, tag2"
---
```

## 原则

- `name` 和目录名一致
- `description` 只写触发条件和动作，不写工作流摘要
- `metadata` 保持字符串值，避免不必要的复杂结构

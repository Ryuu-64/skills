# Metadata Contract

除任意层级的保留文件 `index.md`、`log.md` 外，llm-wiki 中的 Markdown 页面都使用本契约。

## Required fields

```yaml
---
type: <根据正文主要语义角色填写的描述性字符串>
title: <页面标题>
description: <一句话摘要>
---
```

- `type`、`title`、`description` 必须是非空字符串。
- `type` 是开放的描述性字符串，不使用闭集枚举。
- 新页面不写 `created`、`updated`。

## Optional fields

- `id`、`resource`：出现时必须是非空字符串。
- `tags`：出现时必须是由非空字符串组成的非空列表。
- `status`：可省略，省略即 `stable`；出现时只接受 `draft`、`stable`、`deprecated`。
- `sources`：出现时必须是非空列表。每项必须是 YAML 对象，并包含非空字符串 `resource`；可选
  `id`、`title` 出现时也必须是非空字符串。
- `generated`：出现时必须是一条生成记录，即包含 `by` 和 `at` 的 YAML 对象。
- `verified`：出现时必须是非空核验记录列表；即使只有一次核验也使用列表。每条记录都是包含
  `by` 和 `at` 的 YAML 对象。
- 每条生成或核验记录必须包含真实的 `by` 和 `at`：
  - `by` 只接受 `human:<id>`、`process:<id>` 或 `<producer>/<version>`；
  - `at` 必须是 ISO 8601 datetime；
  - 不得猜测生成者或核验者标识，也不得从邮箱、Windows 用户名等环境信息自动生成 `by`。

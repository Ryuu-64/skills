# Frontmatter

硬基线是 [Agent Skills specification](https://agentskills.io/specification)。仓库 policy 可加严，不可放宽。

## 官方字段

| 字段 | 约束 |
|---|---|
| `name` | 必填；1–64 字符；小写字母、数字、单连字符；不能首尾或连续连字符；必须等于目录名 |
| `description` | 必填；1–1024 字符；说明做什么、何时用 |
| `license` | 可选；字符串 |
| `compatibility` | 可选；1–500 字符 |
| `metadata` | 可选；字符串键到字符串值的映射 |
| `allowed-tools` | 可选、实验性；空格分隔字符串 |

不要增加未被规范接受的 frontmatter key。

## description

最小结构：

```yaml
description: "Use when <trigger>. <action or outcome>. Prefer <adjacent skill> when <necessary boundary>."
```

- 写 trigger 和激活后的 action/outcome。
- 只有边界能消除相邻 skill 歧义时才写 boundary。
- 不写步骤、工具调用顺序或正文摘要。
- 不靠宽泛主题词兜底。

完整示例：

```yaml
---
name: service-risk-review
description: "Use when reviewing a state-changing service endpoint before release. Produces evidence-backed risk findings. Prefer diagnose when the root cause of a live failure is unknown."
compatibility: "Requires repository read access"
metadata:
  version: "1.0.0"
  source: "Original"
---
```

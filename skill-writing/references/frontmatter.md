# Frontmatter

The hard baseline is the [Agent Skills specification](https://agentskills.io/specification). Repository policy may tighten it but may not relax it.

## Official fields

| Field | Constraint |
|---|---|
| `name` | Required; 1–64 characters; lowercase letters, digits, and single hyphens; no leading, trailing, or consecutive hyphens; must equal the directory name |
| `description` | Required; 1–1024 characters; explains what the skill does and when to use it |
| `license` | Optional; string |
| `compatibility` | Optional; 1–500 characters |
| `metadata` | Optional; mapping of string keys to string values |
| `allowed-tools` | Optional and experimental; space-delimited string |

Do not add frontmatter keys that the specification does not accept.

The official specification permits omitting `compatibility`, but repository policy may be stricter. This repository enables `require_compatibility_for_scripts`: whenever a skill distributes a bundled script, `compatibility` is conditionally required and must at least declare the required runtime or shell and the actual platform-support boundary. Merely having the field does not prove compatibility. A completion claim must still satisfy the platform-evidence gates routed through Portability and Validation from the main entry.

## Description

Minimum structure:

```yaml
description: "Use when <trigger>. <action or outcome>. Prefer <adjacent skill> when <necessary boundary>."
```

- State the trigger and the action or outcome after activation.
- Include a boundary only when it resolves ambiguity with an adjacent skill.
- Do not include steps, tool-call order, or a summary of the instruction body.
- Do not rely on broad topic words as a catch-all.

Complete example:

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

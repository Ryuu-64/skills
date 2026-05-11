---
name: handoff
description: "Use when the user wants to hand off the current conversation to another agent session. Compact the current conversation into a handoff document so a fresh agent can continue the work without losing context."
compatibility: "Requires filesystem access to write the handoff document"
metadata:
  version: "1.0.0"
  source: "Adapted from mattpocock/skills (MIT)"
  tags: [productivity, handoff, context, session]
---

写一份交接文档，总结当前对话，让一个全新的 Agent 可以继续工作。保存到 `mktemp -t handoff-XXXXXX.md` 生成的路径（先读再写，避免覆盖）。

建议下一个 session 需要使用的 skill。

不要重复已经存在于其他产出物中的内容（PRD、plan、ADR、issue、commit、diff）。用路径或 URL 引用它们。

如果用户传了参数，将其视为下一个 session 将聚焦的内容，据此调整文档。

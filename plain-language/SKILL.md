---
name: plain-language
description: "Use when someone needs help understanding an explanation, term, or technical concept, or wants to know whether other readers will understand it. Help readers find what matters, understand it, and use it."
metadata:
  version: "1.2.0"
  source: "Original by Ryuu; behavior cases distilled from sanitized user conversations"
---

# Plain Language

Make the intended reader correctly understand and use an explanation on the first reading.

This skill owns reader comprehension.

When an explanation uses a term, MUST explain what the term means in the current context.

MUST read the core protocol. If the request matches any of the conditions below, MUST also read the corresponding reference files.

| When | Read |
|---|---|
| any plain-language task | MUST read [Core protocol](references/core-protocol.md) |
| the reader says they still do not understand, asks what something means, or repeats the request | MUST additionally read [Re-explain when the reader still doesn't understand](references/recovery.md) |

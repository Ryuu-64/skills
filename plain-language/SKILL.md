---
name: plain-language
description: "Use when the user needs an explanation or text made easier to understand. Make the intended reader understand the important meaning on the first reading."
metadata:
  version: "1.2.0"
  source: "Original by Ryuu; behavior cases distilled from sanitized user conversations"
---

# Plain Language

Make the intended reader correctly understand an explanation on the first reading.

This skill owns reader comprehension.

MUST read the core protocol. If the request matches any of the conditions below, MUST also read the corresponding reference files.

| When | Read |
|---|---|
| any plain-language task | MUST read [Core protocol](references/core-protocol.md) |
| the reader says they still do not understand, asks what something means, or repeats the request | MUST additionally read [Re-explain when the reader still doesn't understand](references/re-explanation.md) |

---
name: plain-language
description: "Use when someone needs help understanding an explanation, term, or technical concept, or wants to know whether other readers will understand it. Help readers find what matters, understand it, and use it."
metadata:
  version: "1.2.0"
  source: "Original by Ryuu; behavior cases distilled from sanitized user conversations"
---

# Plain Language

Make the intended reader correctly understand and use an explanation on the first reading.

This skill owns reader comprehension. It may keep an answer terse when that helps the reader. `article-writing` owns public long-form composition. Treat requests for technical accuracy, brevity, or voice imitation alone as ordinary response instructions.

MUST load references cumulatively. For every plain-language task, MUST read the core protocol. When another condition applies, MUST additionally read its reference.

| When | Read |
|---|---|
| any plain-language task | MUST read [Core protocol](references/core-protocol.md) |
| the reader says they still do not understand, asks what something means, or repeats the request | MUST additionally read [Recovery](references/recovery.md) |
| the request asks for layered detail, one sentence, extreme brevity, a child-level explanation, or terse/itemized wording | MUST additionally read [Layering and pressure](references/layering-and-pressure.md) |

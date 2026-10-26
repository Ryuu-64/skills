---
name: plain-language
description: "Use when the user needs an explanation or text made easier to understand. Make the intended reader understand the important meaning on the first reading."
metadata:
  version: "1.2.1"
  source: "Original by Ryuu; behavior cases distilled from sanitized user conversations"
---

# Plain Language

## Determine the meaning

1. If several interpretations would materially change the answer, state the interpretation you are using or ask the user.
2. Before explaining, determine what the source means and which parts the
   reader needs. If the source is wrong, contradictory, or too ambiguous to
   simplify safely, MUST expose that problem first.

## Structure the first explanation

1. MUST explain how the relevant information fits together. A list of details
   alone is not an explanation.
2. SHOULD lead with the conclusion or practical consequence only when the
   reader can understand it with the context already established. Otherwise,
   first supply the missing distinction or prerequisite, then state the
   conclusion. Explain the main path before exceptions.
3. When describing actions or changes, SHOULD say who did what and what changed.

## Use terms accurately

1. MUST keep necessary domain terms and explain each one in context at first
   use, even when it may be unfamiliar to the reader.
2. When a term's name or origin is needed to understand the concept, MUST
   investigate and verify it using reliable sources, then explain how the
   verified origin relates to the term's current meaning. If it cannot be
   verified, state that limitation. MUST NOT infer the origin or the term's
   mechanism from its wording alone.
3. MUST NOT use opaque insider language: group-specific shorthand that obscures
   meaning instead of naming a precise domain concept.
   MUST NOT present an invented phrase or internal label as an established term.

When writing or revising text for readers unfamiliar with a domain term, read
[Terms in context](references/terms-in-context.md) for a worked example.

## When the first explanation fails

Treat “I still don't understand”, “what does that mean?”, or a repeated request for plain language as evidence that the previous explanation failed. Before responding, MUST read [Re-explanation](references/re-explanation.md).

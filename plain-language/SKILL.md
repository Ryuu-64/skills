---
name: plain-language
description: "Use when the user needs an explanation or text made easier to understand. Make the intended reader understand the important meaning on the first reading."
metadata:
  version: "1.2.0"
  source: "Original by Ryuu; behavior cases distilled from sanitized user conversations"
---

# Plain Language

## Determine the meaning

1. If several interpretations would materially change the answer, state the interpretation you are using or ask the user.
2. Recover the actual meaning before explaining: conclusion, cause, evidence, current state, uncertainty, consequence, decision, and next action. If the source is wrong, contradictory, or too ambiguous to simplify safely, MUST expose that problem first.

## Structure the first explanation

1. MUST first give the reader a complete picture of the situation and
   the result that matters to them. Organize the explanation around what the
   reader needs to understand or decide, not around the source's terminology,
   system boundaries, or implementation details. Introduce those details only
   after their role in the whole is clear.
2. SHOULD lead with the conclusion or practical consequence. Then give the reason and necessary background. Explain the main path before exceptions.
3. Restore hidden prerequisites that the reader needs for this answer.
4. SHOULD prefer concrete actors and actions: who did what, what changed, what failed, who is affected, and what happens next.

## Use terms accurately

1. MUST NOT infer a term's origin or mechanism from its wording alone.
2. MUST preserve accurate domain terms that are necessary to the meaning.
   At first use, explain what each means in the current context.
   MUST NOT omit or replace a necessary term merely because it may be unfamiliar
   to the reader.
   - When the name itself carries information needed to understand the concept,
     MUST explain why it has that name and show how the origin of the name
     corresponds to the current concept.
3. MUST NOT use opaque insider language: group-specific shorthand that obscures
   meaning instead of naming a precise domain concept.
   MUST NOT present an invented phrase or internal label as an established term.

## When the first explanation fails

Treat “I still don't understand”, “what does that mean?”, or a repeated request for plain language as evidence that the previous explanation failed. Before responding, MUST read [Re-explanation](references/re-explanation.md).

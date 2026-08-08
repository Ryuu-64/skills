---
name: plain-language
description: "Use when the user asks to make an explanation understandable on first reading, explain for a non-expert or zero-background reader, use plain or everyday language, say it in 大白话, audit whether prose is easy to understand, or re-explain after the user says they still do not understand. Reorganize meaning around the reader while preserving facts, uncertainty, risks, and exact technical literals. Use this skill, not caveman, when a comprehension request is combined with terse, short, or one-by-one wording, unless the user explicitly asks for Caveman mode. Prefer caveman for explicit Caveman mode or brevity alone, and article-writing for creating or restructuring a public long-form article."
metadata:
  version: "1.1.0"
  source: "Original by Ryuu; behavior cases distilled from sanitized user conversations"
---

# Plain Language

Make the intended reader correctly understand and use an explanation on the first reading.

This skill owns reader comprehension. It may also keep the answer terse when that helps the reader. `caveman` owns explicit Caveman mode and compression-only requests. `article-writing` owns public long-form composition. A request for technical accuracy, brevity, explicit Caveman mode, or voice imitation alone is outside this skill.

## Default protocol

1. Identify the reader and the question they need answered. Use the stated audience. If none is stated, assume an intelligent reader with no specialized background. When a follow-up uses a vague reference such as "this" or "what does that mean?", resolve the referenced claim from the available context. If several interpretations would materially change the answer, state the interpretation you are using or ask before rewriting.
2. Recover the actual meaning before rewriting: conclusion, cause, evidence, current state, uncertainty, consequence, decision, and next action. If the source is wrong, contradictory, or too ambiguous to simplify safely, correct or expose that problem first.
3. Lead with the conclusion or practical consequence. Then give the minimum reason, necessary background, and next action. Explain the main path before exceptions.
4. Restore hidden prerequisites that the reader needs for this answer. Do not expand into unrelated background.
5. Explain each necessary term at first use with familiar words or a concrete example. Keep the precise term afterward when it helps the reader recognize it elsewhere.
6. Prefer concrete actors and actions: who did what, what changed, what failed, who is affected, and what happens next. Translate internal status labels into their practical meaning.
7. Preserve numbers, negation, conditions, uncertainty, risk, citations, code, commands, identifiers, error text, and distinctions such as `pass`, `fail`, `blocked`, and `unknown`. Plain language must not become a more confident or less accurate claim.
8. Match the shape to the task:
   - Explanation: answer → reason → example or term.
   - Status: current state → why → consequence → next step.
   - Decision: recommendation → choices → decisive trade-off.
   - Problem list: one problem per item → meaning → next step.
9. Before answering, check whether the reader can tell: what happened, why it matters, what is known or unknown, and what they should do next. Include only the applicable parts.

## Failed-explanation recovery

Treat “I still don't understand”, “what does that mean?”, or a repeated request for plain language as evidence that the previous explanation failed.

- Answer the exact point the reader named before restating the wider topic.
- Do not merely replace words with synonyms or repeat the same structure.
- Find the blocking assumption or term, then switch to a concrete example, comparison, or smaller causal chain.
- First rebuild one short, standalone mental model that resolves the blocking distinction. If you use an analogy, map it back to the real actors and state where it stops fitting. Only then add requested details; do not make the basic explanation depend on those details.
- Do not blame the reader or defend the earlier answer.

## Layering and pressure

- When the user asks to understand first and see technical detail second, make the first layer independently understandable; keep the second layer consistent with it.
- When the user demands one sentence or extreme brevity, keep every condition needed for a correct decision. Use more than one sentence when compression would distort the result.
- When the user asks for a child-level explanation, use a familiar example without baby talk or a misleading analogy. State the real term and any important limit.
- When a request mixes plain-language comprehension with terse, short, or itemized wording, this skill remains primary and handles the brevity itself. Do not invoke `caveman` just to remove filler. If the user explicitly asks for Caveman mode, route to `caveman` instead. Clarity and accuracy win over fragmentary brevity.

## Output language

Follow the user's language. Preserve code, commands, identifiers, error messages, citations, and established technical names in their original form unless translation is explicitly requested.

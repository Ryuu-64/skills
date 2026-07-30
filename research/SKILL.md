---
name: research
description: "Use when the user's primary intent is to research, look up, investigate, verify, compare, or understand a topic, term, tool, claim, or decision, including vague requests such as '查一下 X 是什么'. Produces a depth-matched, source-traceable orientation or evidence-bounded conclusion with explicit uncertainty. Prefer diagnose for unknown local failures, article-writing for drafting from settled material, docs-audit for repository documentation health, and llm-wiki when the user explicitly asks to ground or write results in llm-wiki."
metadata:
  version: "1.0.0"
  source: "Original by Ryuu; research protocol adapted from llm-wiki"
---

# Research

Turn an unfamiliar topic or research request into a source-traceable understanding or an evidence-bounded conclusion. Match the method and output to the user's actual depth; do not force a lightweight lookup through a full research ceremony.

## Route the Request

Choose one primary mode:

| Mode | Use when | Completion boundary |
| --- | --- | --- |
| Orientation | The user asks what something is, requests an overview, or supplies only a topic | Explain the recognized term, context, purpose, important boundaries, current status when relevant, and authoritative starting sources |
| Investigation | The user asks a substantive question, comparison, best practice, ecosystem survey, recommendation, or decision | Build and test the decision-relevant claims, cover required source roles, synthesize conflicts and limits, and issue a sufficiency verdict |
| Claim Review | The user supplies claims, a draft, benchmark, quote, or source pack for verification | Return an evidence-mapped verdict for each material claim |
| Sufficiency | The user asks whether existing research is enough or whether searching can stop | Judge adequacy for the named output and identify only the remaining decision-changing gaps |

If the input is only a vague topic, begin with Orientation rather than asking the user to invent a research question. Surface the most useful follow-up questions after giving the initial orientation. Ask before continuing only when a missing choice would materially change scope, cost, or risk.

## Execute the Research

1. **Frame the target.** Record the topic or question, intended output, time and domain scope, non-goals, and what evidence could change the conclusion. Keep this implicit and brief for Orientation. If the target is missing or time is constrained, ask only for the essential missing input and offer the smallest useful result you can deliver next, such as a bounded orientation with primary starting sources and explicit unknowns; do not stall or relabel that fast path as comprehensive.
2. **Choose the evidence surface.** Search the web for current, unstable, disputed, high-stakes, recommendation, ecosystem, version, policy, price, or compatibility claims. Respect an explicit local-only or closed-source-pack constraint and state the resulting evidence limit.
3. **Separate discovery from evidence.** Use search results, aggregators, and summaries to find candidates; trace material claims to inspectable sources before accepting them. Read [Source Evaluation](references/source-evaluation.md) whenever external sources materially support the answer.
4. **Match coverage to depth.**
   - For Orientation, resolve naming ambiguity, find an authoritative definition or maintainer source, explain where the subject fits, and stop when the user's basic uncertainty is resolved.
   - For Investigation, comparison, best-practice, adoption, or uncertain-terminology work, read [Coverage Planning](references/coverage-planning.md) before broad search.
   - For supplied claims, read [Claim Review](references/claim-review.md).
   - For research adequacy or a high-impact conclusion, read [Quality Evaluation](references/quality-evaluation.md).
5. **Synthesize, do not accumulate.** Distinguish supported facts, reported experience, inference, conflict, and unknowns. A source can be credible yet irrelevant to a required evidence role; source quality and coverage are separate gates.
6. **Stop at the evidence boundary.** Continue only while a realistic new source could change a material claim, fill a required role, reveal a conflict, or narrow an important limit. When evidence is missing, narrow the conclusion instead of filling the gap with plausibility.
7. **Return the result.** Read [Output Contract](references/output-contract.md) and use the mode-specific shape. Follow the user's language unless the target artifact requires another language.

## Core Evidence Rules

- Prefer original documentation, standards, source code, primary research, official data, and direct records for claims they can actually prove.
- Treat vendor material as evidence of that vendor's documented behavior or claims, not independent proof of superiority, effectiveness, or industry adoption.
- Count independent evidence chains, not pages. Multiple articles repeating one underlying source remain one chain. When a source quota or a claim of comprehensiveness is material, make this provenance check visible in the answer: do not merely label links “distinct”; state which sources share or add an independent underlying chain, group derivative sources together, omit pure repetition, and say when independence could not be verified.
- Treat a user-coined or uncertain phrase as a search seed until reliable usage establishes a recognized term.
- Do not use a fixed source quota as a substitute for coverage or sufficiency. Never justify a sufficiency verdict as “based on N sources”; justify it by naming the material claims and evidence roles covered, then state the remaining gaps.
- Never invent a source, citation, version, parameter, price, quotation, or policy. Say that reliable evidence was not found when that is the result.

## Boundaries

- Do not write to a knowledge base, repository document, memory store, or publication unless the user separately authorizes that artifact and the owning workflow applies.
- Defer explicit llm-wiki research, ingestion, capture, or maintenance to `llm-wiki`; this skill does not modify llm-wiki.
- Defer an unknown local bug or regression to `diagnose`, even if diagnosis includes evidence gathering.
- Defer repository documentation health assessment to `docs-audit`.
- Defer drafting or editing a public article from settled material to `article-writing`; use this skill first only when material claims still need research.
- Do not activate merely because another skill-owned task needs a small incidental lookup.

## Reference Routing

- External source fitness, provenance, independence, and conflict: [Source Evaluation](references/source-evaluation.md)
- Multi-role coverage, query families, claim ledger, gaps, and stopping: [Coverage Planning](references/coverage-planning.md)
- Existing-claim verdicts and confidence: [Claim Review](references/claim-review.md)
- Research adequacy for an answer, public writing, or decision: [Quality Evaluation](references/quality-evaluation.md)
- Mode-specific final answer requirements: [Output Contract](references/output-contract.md)

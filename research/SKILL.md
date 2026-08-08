---
name: research
description: "Use when the user's primary intent is to research, look up, investigate, verify, compare, or understand a topic, question, claim, or decision, including vague requests such as '查一下 X 是什么' and requests to judge whether research is sufficient. Produces depth-matched, source-traceable findings with explicit uncertainty and a sufficiency verdict when the stated use requires one. Prefer diagnose for unknown local failures, article-writing for drafting from settled material, docs-audit for repository documentation health, and llm-wiki when the user explicitly asks to ground or write results in llm-wiki."
metadata:
  version: "1.1.0"
  source: "Original by Ryuu; research protocol adapted from llm-wiki"
---

# Research

Turn an unfamiliar topic or research request into source-traceable findings or an evidence-bounded conclusion. Keep the research mode, depth, and evidence surface separate so one choice does not silently determine the others.

## Route the Request

Choose one primary mode:

| Mode | Use when | Completion boundary |
| --- | --- | --- |
| Topic Research | The user supplies a topic, asks what something is, or requests an overview without one bounded question | Establish the recognized term, field map, important boundaries, current status when relevant, and authoritative starting sources |
| Question Research | The user asks a bounded factual or technical question, comparison, best practice, ecosystem survey, recommendation, or decision-support question | Answer the question from tested material claims, conflicts, limits, and applicable evidence roles |
| Claim Review | The user supplies claims, a draft, benchmark, quote, or source pack for verification | Return an evidence-mapped verdict for each material claim |
| Sufficiency Review | The user asks whether existing research is enough, whether searching can stop, or whether findings can be handed to a named downstream use | Judge adequacy for that stated use and identify only the remaining use-changing gaps |

If the input is only a vague topic, begin with Topic Research rather than asking the user to invent a research question. Surface the most useful follow-up questions after giving the initial orientation. Ask before continuing only when a missing choice would materially change scope, cost, or risk.

## Set the Research Controls

Choose depth independently of mode:

| Depth | Choose when |
| --- | --- |
| Quick | A bounded, low-consequence lookup can be resolved from a small number of direct sources, or the user explicitly asks for a fast orientation |
| Standard | Default for ordinary topic research, substantive questions, comparisons, claim review, and sufficiency review |
| Deep | A consequential use, material source conflict, broad or disputed scope, or several required evidence roles makes a Standard pass unable to support a reliable conclusion |

Start at Standard unless Quick clearly fits. Escalate to Deep when a material gap or conflict survives the first pass; do not call research Deep merely because it is long or uses many sources.

Choose one evidence surface and state any consequential limit:

| Evidence | Use when |
| --- | --- |
| Supplied | The user provides a closed source pack or explicitly prohibits outside evidence |
| Local | The answer depends on the current repository, configuration, documents, tests, or runtime evidence, without becoming unknown-cause diagnosis |
| External | Current or authoritative evidence must be found in public documentation, standards, source repositories, official data, research literature, or the web |
| Mixed | The conclusion depends on both local applicability and supplied or external evidence |

## Execute the Research

1. **Frame the work.** Record the topic or question, stated use, time and domain scope, non-goals, and what evidence could change the conclusion. Keep this implicit and brief for Topic Research. If the stated use is missing, infer the narrowest use supported by the request instead of inventing a generic target category. If time is constrained, offer the smallest useful bounded result with explicit unknowns; do not relabel that fast path as comprehensive.
2. **Apply the controls.** Select mode, depth, and evidence surface independently. Search externally for current, unstable, disputed, high-stakes, recommendation, ecosystem, version, policy, price, or compatibility claims. Respect an explicit local-only or closed-source-pack constraint and state the resulting evidence limit.
3. **Separate discovery from evidence.** Use search results, aggregators, and summaries to find candidates; trace material claims to inspectable sources before accepting them. Read [Source Evaluation](references/source-evaluation.md) whenever external sources materially support the answer.
4. **Match coverage to mode and depth.**
   - For Topic Research, resolve naming ambiguity, find an authoritative definition or maintainer source, explain where the subject fits, and stop when the user's basic uncertainty is resolved.
   - For Question Research involving comparison, best practice, adoption, uncertain terminology, recommendation, or decision support, read [Coverage Planning](references/coverage-planning.md) before broad search.
   - For supplied claims, read [Claim Review](references/claim-review.md).
   - For Sufficiency Review, a named downstream handoff, or a high-impact conclusion, read [Quality Evaluation](references/quality-evaluation.md).
5. **Synthesize, do not accumulate.** Distinguish supported facts, reported experience, inference, conflict, and unknowns. A source can be credible yet irrelevant to a required evidence role; source quality and coverage are separate gates.
6. **Stop at the evidence boundary.** Continue only while a realistic new source could change a material claim, fill a required role, reveal a conflict, or narrow an important limit. When evidence is missing, narrow the conclusion instead of filling the gap with plausibility.
7. **Return the result.** Read [Output Contract](references/output-contract.md) and use the mode-specific shape. Follow the user's language unless the requested artifact requires another language.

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
- Research adequacy for the user's stated use or a named downstream handoff: [Quality Evaluation](references/quality-evaluation.md)
- Mode-specific final answer requirements: [Output Contract](references/output-contract.md)

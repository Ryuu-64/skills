---
name: research
description: "Use when the user's primary intent is to research, look up, investigate, verify, compare, or understand a topic, question, claim, or decision, including vague requests such as '查一下 X 是什么' and requests to judge whether research is sufficient. Produces depth-matched, source-traceable findings with explicit uncertainty and a sufficiency verdict when the stated use requires one. Prefer diagnose for unknown local failures, article-writing for drafting from settled material, docs-audit for repository documentation health, and llm-wiki when the user explicitly asks to ground or write results in llm-wiki."
metadata:
  version: "1.1.0"
  source: "Original by Ryuu; research protocol adapted from llm-wiki"
---

# Research

Turn an unfamiliar topic or research request into source-traceable findings or
an evidence-bounded conclusion. Read the applicable references cumulatively.

First choose one mode: Topic Research, Question Research, Claim Review, or
Sufficiency Review. Choose depth (Quick, Standard, or Deep) and evidence surface
(Supplied, Local, External, or Mixed) independently.

| When | Read |
| --- | --- |
| any research request | MUST read [Research Controls](references/research-controls.md) |
| any research response | MUST read [Output Contract](references/output-contract.md) |
| external material materially supports the answer | MUST additionally read [Source Evaluation](references/source-evaluation.md) |
| Question Research involves comparison, best practice, adoption, uncertain terminology, recommendation, or several evidence roles | MUST additionally read [Coverage Planning](references/coverage-planning.md) |
| reviewing supplied claims, a draft, benchmark, quotation, or source pack | MUST additionally read [Claim Review](references/claim-review.md) |
| Sufficiency Review, a named downstream handoff, or a high-impact conclusion | MUST additionally read [Quality Evaluation](references/quality-evaluation.md) |

Do not write to a knowledge base, repository document, memory store, or
publication without separate authorization and the owning workflow. Route
explicit llm-wiki work to `llm-wiki`, an unknown local failure to `diagnose`,
repository documentation health to `docs-audit`, and public drafting from
settled material to `article-writing`.

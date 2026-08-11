---
name: research
description: "Use when the user's primary intent is to research, look up, investigate, verify, compare, or understand a topic, question, claim, or decision, including vague requests such as '查一下 X 是什么' and requests to judge whether research is sufficient. Produces depth-matched, source-traceable findings with explicit uncertainty and a sufficiency verdict when the stated use requires one. Prefer diagnose for unknown local failures, article-writing for drafting from settled material, docs-audit for repository documentation health, and llm-wiki when the user explicitly asks to ground or write results in llm-wiki."
metadata:
  version: "1.1.0"
  source: "Original by Ryuu; research protocol adapted from llm-wiki"
---

# Research

Research unfamiliar topics and questions with traceable sources. When the
evidence is not enough, state the limit instead of overstating the conclusion.

Read the applicable references cumulatively.

| When | Read |
| --- | --- |
| any research request | MUST read [Research Controls](references/research-controls.md) |
| any research response | MUST read [Output Contract](references/output-contract.md) |
| external material materially supports the answer | MUST additionally read [Source Evaluation](references/source-evaluation.md) |
| Question Research involves comparison, best practice, adoption, uncertain terminology, recommendation, or several evidence roles | MUST additionally read [Coverage Planning](references/coverage-planning.md) |
| reviewing supplied claims, a draft, benchmark, quotation, or source pack | MUST additionally read [Claim Review](references/claim-review.md) |
| Sufficiency Review, a named downstream handoff, or a high-impact conclusion | MUST additionally read [Quality Evaluation](references/quality-evaluation.md) |

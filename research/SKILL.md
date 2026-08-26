---
name: research
description: "Use when the user's primary intent is to research, look up, investigate, verify, compare, or understand a topic, question, claim, or decision, including vague requests such as '查一下 X 是什么' and requests to judge whether research is sufficient. Produces source-traceable findings with explicit uncertainty and states whether the evidence is sufficient when the intended use requires that judgment. Prefer diagnose for unknown local failures, article-writing for drafting from settled material, and docs-audit for repository documentation health."
metadata:
  version: "1.1.0"
  source: "Original by Ryuu; research protocol adapted from llm-wiki"
---

# Research

Research unfamiliar topics and questions with traceable sources. When the
evidence is not enough, state the limit instead of overstating the conclusion.

By default, every research request MUST search the web. MUST open source pages
and verify that their content supports the key claims in the response. If web
access is unavailable or fails, state that limitation.

Read the applicable references cumulatively.

| When | Read |
| --- | --- |
| any research request | MUST read [Scope and Research Question](references/research-scope.md) and [Coverage Planning](references/coverage-planning.md) |
| any research response | MUST read [Output Contract](references/output-contract.md) |
| selecting or relying on supplied or external sources | MUST additionally read [Source Evaluation](references/source-evaluation.md) |
| verifying supplied claims, a draft, benchmark, quotation, or source pack | MUST additionally read [Claim Verification](references/claim-verification.md) |
| assessing whether evidence supports a stated use, a named downstream handoff, or a high-impact conclusion | MUST additionally read [Quality Evaluation](references/quality-evaluation.md) |

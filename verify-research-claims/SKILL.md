---
name: verify-research-claims
description: "Use when AI-assisted research, fact-checking, source evaluation, claim verification, llm-wiki ingestion, benchmark/model/tool comparison, or current-info notes need source-first validation. Applies SIFT to stop, investigate sources, find better coverage, and trace research claims before turning them into durable knowledge; prefer this over general writing or docs skills when credibility and provenance are the core risk."
---

# Verify Research Claims

Use this skill to turn AI-assisted research from plausible summary into traceable evidence. It uses SIFT as the method backbone, but the operating unit is a research claim: decide whether each claim deserves to enter the user's context.

## Core Protocol

1. **Stop**: Pause before accepting generated summaries or search snippets. Classify the task, freshness risk, stakes, and whether primary or current sources are required.
2. **Isolate claims**: Split the draft or question into atomic claims. Mark claims that are quantitative, time-sensitive, causal, comparative, quoted, high-stakes, or benchmark-related.
3. **Investigate sources**: For each source, identify origin, author or institution, date, incentives, evidence method, primary/secondary status, and conflicts of interest. Assign a reliability grade.
4. **Find better coverage**: Build a cross-check set from primary sources, original papers or datasets, official docs, independent reputable coverage, and dissenting or corrective sources.
5. **Trace claims**: Connect each claim to its exact source location or evidence basis. Preserve dates, versions, units, benchmark settings, and uncertainty.
6. **Write through**: Only after claims survive cross-checking, place raw source notes in `sources/` when a knowledge base has that convention, then place synthesized conclusions in `wiki/` or the target durable note.

## Default Output

Return research in this shape unless the user requested another format:

- `Research stance`: whether to browse, use primary sources, treat as high risk, or defer.
- `Claim table`: claim, source basis, reliability grade, confidence, unresolved risk.
- `Cross-check set`: the independent sources or source classes used to verify the claim.
- `Conclusion`: accept, revise, reject, or leave unverified.
- `Write-through`: files updated or recommended source/wiki placement.

## Reliability Gate

Use `references/sift-checklist.md` when the task contains current information, benchmarks, public claims, pricing, rules, API behavior, medical/legal/financial stakes, or claims sourced from blogs, social platforms, SEO pages, or AI-generated summaries.

When evidence is thin, say so plainly and preserve the claim as tentative instead of smoothing it into a confident conclusion.

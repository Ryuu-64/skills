---
name: diagnose
description: "Use when a real bug, failure, or performance regression has an unknown or disputed root cause. Produces evidence-calibrated root-cause analysis, confidence, and a repair plan without editing code unless implementation is explicitly authorized. Do not use when the root cause and approved fix are already known and the request is to implement it; use normal implementation, or tdd for test-first work."
compatibility: "Requires codebase access and local execution; the optional HITL loop template requires Bash"
metadata:
  version: "1.0.1"
  source: "Adapted from mattpocock/skills (MIT)"
  tags: "debugging, diagnosis, performance, troubleshooting"
---

# Diagnose

Load references cumulatively. For every diagnosis, read the diagnosis workflow.
When another condition applies, additionally read its reference.

| When | Read |
| --- | --- |
| any diagnosis | Read [Diagnosis workflow](references/diagnosis-workflow.md) |
| selecting or improving a feedback loop | Additionally read [Feedback loop methods](references/feedback-loop-methods.md) |
| diagnosing a nondeterministic bug | Additionally read [Non-deterministic reproduction](references/non-deterministic-reproduction.md) |
| diagnosing a performance regression | Additionally read [Performance regression measurement](references/performance-regression-measurement.md) |
| reproduction requires a person | Additionally read [HITL loop](references/hitl-loop.md) |
| the user explicitly authorizes a repair | Additionally read [Repair and completion](references/repair-and-completion.md) |
| an authorized repair needs a regression test | Additionally read [Regression test seams](references/regression-seams.md) |

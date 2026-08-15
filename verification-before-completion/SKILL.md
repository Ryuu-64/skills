---
name: verification-before-completion
description: "Use before claiming work is complete, fixed, passing, committed, or PR-ready. Audits that imminent claim against fresh evidence bound to the same candidate and scope, then reports the supported status or the exact gap. Prefer verify-changes when evidence still needs to be produced for a concrete change, the normal implementation workflow for implementation, and diagnose for unknown root-cause investigation."
metadata:
  version: "1.1.0"
  source: "Adapted from obra/superpowers (MIT)"
  tags: "verification, quality, discipline, engineering"
---

# Verification Before Completion

Evidence must precede a positive status claim. This skill audits one imminent claim;
it does not produce verification evidence.

## Claim gate

1. State the exact claim and the candidate, output, or task it concerns.
2. Locate evidence bound to that same subject and scope. For a code change, prefer
   the evidence receipt from `verify-changes`; for other work, use its task-native
   evidence.
3. Match the claim to the required evidence in
   [Assertion matrix](references/assertion-matrix.md).
4. Confirm the evidence was read, contains the relevant result, covers the claim,
   and has no unresolved gap that invalidates it.
5. If sufficient, make only the bounded claim the evidence supports. Otherwise,
   report the actual status and the exact missing or failing evidence.

Evidence is fresh while the candidate and relevant inputs, environment, gates, and
target state remain unchanged. It does not become stale merely because another skill
produced it earlier in the same workflow.

## Boundaries

- Do not select checks, run them, or add tests. When change evidence is missing and
  producing it is authorized, use `verify-changes`.
- Do not implement changes, review them, coordinate delivery, or diagnose an unknown
  failure.
- A report from another agent is not evidence unless its candidate and results were
  independently inspected or verified.
